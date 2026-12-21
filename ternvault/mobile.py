"""Android controller. All network I/O runs on one long-lived asyncio loop."""

from __future__ import annotations

import asyncio
import base64
import io
import json
import os
import threading
import time
from pathlib import Path

from telethon.errors import FloodWaitError

from . import sync
from .store import BLOCK, Vault, digest, safe, uid, write_atomic


def import_file(v, data):
    path = safe(data["path"])
    size, hashes = 0, []
    with os.fdopen(os.dup(data["fd"]), "rb") as source:
        while chunk := source.read(BLOCK):
            sha = digest(chunk)
            v.stage(chunk, sha)
            hashes.append(sha)
            size += len(chunk)
    if data.get("size", -1) >= 0 and data["size"] != size:
        raise ValueError("The file changed during import. Select it again.")
    v.finish(path, hashes, size, data.get("expected"))


def save_file(v, data):
    record = v.get(data["id"])
    v.verify(record)
    with os.fdopen(os.dup(data["fd"]), "wb") as output:
        for part in v.pieces(record):
            output.write(part)


class Phone:
    def __init__(self, home):
        self.home = Path(home)
        self.home.mkdir(exist_ok=True, parents=True)
        self.login = sync.Login()
        self.v = self.task = None
        self.status = ""
        self.next = 0
        self.sample = False
        self.token = ""

    async def pause(self):
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
        self.task = None
        self.status = ""
        self.next = 0

    async def lock(self):
        self.token = ""
        await self.pause()
        self.v = None
        self.sample = False
        await self.login.clear()

    async def transfer(self):
        def progress(done, total):
            self.status = f"Syncing · {done} of {total} blocks"

        v = self.v
        before = v.catalog
        try:
            self.status = "Checking Saved Messages…"
            await sync.exchange(v, sync.active(v), progress)
            self.status = "Synced at " + time.strftime("%H:%M")
            self.next = time.monotonic() + (60 if v.catalog is before else 3)
        except Exception as exc:
            wait = max(60, exc.seconds if isinstance(exc, FloodWaitError) else 0)
            self.status = f"Sync delayed ({type(exc).__name__}). Retrying in {wait}s."
            self.next = time.monotonic() + wait

    def state(self):
        v = self.v
        if v is None:
            return dict(
                profiles=sorted(
                    p.name
                    for p in self.home.iterdir()
                    if not p.name.startswith(".") and (p / "library.tv").is_file()
                )
            )
        if sync.active(v) and (not self.task or self.task.done()) and time.monotonic() >= self.next:
            self.status = "Checking Saved Messages…"
            self.task = asyncio.create_task(self.transfer())
        account = v.settings["accounts"]
        return dict(
            v.present(),
            tag=digest(v.header)[:16],
            name=v.root.name,
            status=self.status or ("Offline sample" if self.sample else "On this device"),
            linked=bool(account),
            syncing=bool(sync.active(v)),
            account=account[-1]["name"] if account else "",
            sample=self.sample,
            token=self.token,
        )

    async def command(self, op, d):
        v = self.v
        if op == "lock":
            await self.lock()
        elif op == "begin":
            await self.login.begin(d)
            return {}
        elif op == "confirm":
            result = await self.login.confirm(d)
            if result:
                return result
            if v:
                await self.pause()
                await self.login.attach(v)
            else:
                return {"tags": await self.login.discover()}
        elif op == "cancel":
            await self.login.clear()
        elif op in ("join", "create", "open", "sample"):
            if v:
                raise ValueError("Lock the current vault first.")
            if op == "sample":
                root = self.home / ".sample"
                root.mkdir(exist_ok=True)
                write_atomic(root / "library.tv", base64.b64decode(d["index"]))
                sample = await asyncio.to_thread(Vault.open, root, "demo-only-profile")
                row = next(iter(sample.current().values()))
                write_atomic(sample.location(row["blocks"][0]), base64.b64decode(d["block"]))
                sample.verify(row)
                for path, payload in [
                    ("Travel plan.csv", b"Time,Port\n08:45,Pier 9"),
                    ("Design/Palette.txt", b"Harbour blue, chalk white, signal orange."),
                    ("Tide chart.md", b"# North pier\nHigh water at 09:32."),
                ]:
                    sample.ingest(path, io.BytesIO(payload), len(payload))
                sample.change(row["id"], "star")
                self.v = sample
                self.sample = True
            else:
                name = safe(d["name"].strip())
                if "/" in name or name.startswith(".") or len(name) > 40:
                    raise ValueError("Use a short local name without slashes or a leading dot.")
                root = self.home / name
                if op == "join":
                    self.v = await self.login.join(root, d)
                else:
                    if not d.get("link"):
                        await self.login.clear()
                    if op == "create" and root.exists():
                        raise ValueError("Choose a new local vault name.")
                    self.v = await asyncio.to_thread(
                        Vault.open if op == "open" else Vault.create, root, d["password"]
                    )
            if op == "create" and d.get("link"):
                await self.login.attach(self.v)
            self.token = uid()
        elif not v:
            if op != "state":
                raise ValueError("Unlock a vault first.")
        elif op == "disconnect":
            await self.pause()
            v.configure(sync=None, accounts=[])
        elif op == "toggle":
            await self.pause()
            v.configure(sync=None if sync.active(v) else v.settings["accounts"][-1]["id"])
        elif op == "retry":
            self.next = 0
        elif op == "save":
            await asyncio.to_thread(save_file, v, d)
        elif op == "preview":
            row = v.get(d["id"])
            raw = b"".join(v.pieces(row, stop=16384))
            return dict(text=raw.decode("utf-8", errors="replace"), truncated=row["size"] > len(raw))
        elif op != "state":
            if op == "add":
                await asyncio.to_thread(import_file, v, d)
            elif op in ("star", "trash", "restore"):
                await asyncio.to_thread(v.change, d["id"], op)
            else:
                raise ValueError("Unknown operation.")
            self.next = 0
        return self.state()


def describe(exc):
    if type(exc) is ValueError:
        return str(exc)
    if isinstance(exc, FloodWaitError):
        return f"Telegram asked you to wait {exc.seconds} seconds. Try again later."
    return {
        "AEADBadTagException": "Check the vault passphrase and try again. The data may be damaged.",
        "InvalidTag": "Check the vault passphrase and try again.",
        "PhoneCodeInvalidError": "Check your Telegram login code and try again.",
        "PhoneCodeExpiredError": "This code expired. Request a new one.",
        "PasswordHashInvalidError": "Check your Telegram two-step password.",
        "ApiIdInvalidError": "Check your Telegram API ID and hash.",
        "PhoneNumberInvalidError": "Include your country code in the phone number.",
    }.get(
        type(exc).__name__,
        f"Could not finish ({type(exc).__name__}). Check storage or connection and retry.",
    )


class Bridge:
    def __init__(self, home):
        self.phone = Phone(home)
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True, name="VaultIO").start()

    def request(self, operation, payload):
        try:
            cmd = self.phone.command(operation, json.loads(payload))
            result = asyncio.run_coroutine_threadsafe(cmd, self.loop).result()
            return json.dumps(result)
        except Exception as exc:
            return json.dumps(dict(error=describe(exc)))

    def read(self, token, ident, offset, length):
        v = self.phone.v
        if not token or self.phone.token != token or not v:
            raise PermissionError
        return b"".join(v.pieces(v.get(ident), offset, offset + length))
