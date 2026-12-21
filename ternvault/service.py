"""Loopback API. Each process gets a new capability URL and its own idle timer."""

from __future__ import annotations

import asyncio
import io
import re
import secrets
import time
from pathlib import Path, PurePosixPath
from urllib.parse import quote

from aiohttp import web
from cryptography.exceptions import InvalidTag
from telethon.errors import FloodWaitError, RPCError

from . import disk, portable, sync
from .store import BLOCK, Vault, digest, safe, uid, write_atomic

HERE = Path(__file__).parent
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' blob:; "
    "media-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
)
HEADERS = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": CSP,
    "Referrer-Policy": "no-referrer",
}
MEDIA = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
    "gif": "image/gif",
    "svg": "image/svg+xml",
    "mp4": "video/mp4",
    "webm": "video/webm",
    "mp3": "audio/mpeg",
    "wav": "audio/wav",
    "ogg": "audio/ogg",
    "m4a": "audio/mp4",
    "txt": "text/plain",
    "md": "text/plain",
    "csv": "text/plain",
}


def profile(name):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9 _-]{0,39}", name):
        raise ValueError("Use 1–40 letters, numbers, spaces or hyphens.")
    return safe(name)


def byte_range(header, size):
    if not header:
        return 0, size
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header)
    if not match:
        raise ValueError
    a, b = match.groups()
    if not a and not b:
        raise ValueError
    start = int(a) if a else max(0, size - int(b))
    stop = min(size, int(b) + 1) if a and b else size
    if start >= stop:
        raise ValueError
    return start, stop


def demo_data(root):
    password = secrets.token_urlsafe(24)
    v = Vault.create(root, password)
    items = [
        ("Documents/Project notes.md", b"Earlier draft\n"),
        ("Notebook.txt", b"Draft sketches"),
        ("Audio/Session notes.txt", b"Location recording notes, 48 kHz. Check wind before recording."),
        ("Documents/Travel plan.csv", b"Day,Location\nMonday,West pier\nTuesday,Observatory\n"),
        ("Design/Palette.txt", b"Harbour blue, chalk white, signal orange."),
        (
            "Documents/Project notes.md",
            b"# Field study\n\nSunday morning, first light. Review the tide tables and record the dawn chorus.",
        ),
        (
            "Archive/Project notes.md",
            b"# Field study\n\nSunday morning, first light. Review the tide tables and record the dawn chorus.",
        ),
    ]
    for name, raw in items:
        r = v.ingest(name, io.BytesIO(raw), len(raw), v.current().get(name, {}).get("id"))
        if name == "Notebook.txt":
            v.change(r["id"], "trash")
    for name in ["Dawn.wav", "Coastline.svg", "Night ferry.svg", "Highlands.svg"]:
        raw = (HERE / "samples" / name).read_bytes()
        r = v.ingest(("Audio/" if name.endswith("wav") else "Design/") + name, io.BytesIO(raw), len(raw))
    v.change(r["id"], "star")
    return v


class Desktop:
    def __init__(self, home, demo=False):
        self.home = home.resolve()
        self.home.mkdir(parents=True, exist_ok=True)
        self.demo = demo
        self.v = None
        self.token = secrets.token_urlsafe(32)
        self.prefix = "/" + self.token + "/"
        self.stop = asyncio.Event()
        self.gate = asyncio.Lock()
        self.login = sync.Login()
        self.next_sync = 0
        self.synced_catalog = None
        self.transfer = None
        self.drive = None
        self.job = {}
        self.tasks = set()
        self.last = time.monotonic()
        self.note = ""
        self.generation = uid()

    def task(self, coro):
        task = asyncio.create_task(coro)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return task

    async def start(self):
        if self.demo:
            self.v = await asyncio.to_thread(demo_data, self.home / "Fieldwork")

        @web.middleware
        async def local(req, handler):
            if (
                req.host != self.host
                or req.headers.get("Origin", "http://" + self.host) != "http://" + self.host
            ):
                raise web.HTTPForbidden()
            if req.method == "POST" and req.headers.get("X-Tern") != "1":
                raise web.HTTPForbidden()
            try:
                return await handler(req)
            except (InvalidTag, FileNotFoundError):
                return web.json_response(
                    {
                        "error": "Could not authenticate the data. Check your passphrase or restore a backup."
                    },
                    status=409,
                    headers=HEADERS,
                )
            except (ValueError, KeyError, TypeError, OSError, RPCError) as exc:
                msg = (
                    str(exc)
                    if type(exc) is ValueError
                    else "Operation failed ("
                    + type(exc).__name__
                    + "). Check the file or account and retry."
                )
                return web.json_response({"error": msg}, status=400, headers=HEADERS)

        app = web.Application(middlewares=[local], client_max_size=BLOCK + 4096)
        app.router.add_get(self.prefix, self.page)
        app.router.add_get(
            self.prefix + "{asset:app[.]js|style[.]css|tern[.]svg|icons[.]svg|manrope[.]woff2|key[.]js}",
            self.page,
        )
        app.router.add_post(self.prefix + "do/{op}", self.action)
        app.router.add_get(self.prefix + "file/{id}", self.stream)
        app.router.add_route("*", "/drive/{key}/{path:.*}", self.drive_request)
        self.runner = web.AppRunner(app, access_log=None)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        self.host = "localhost:" + str(self.runner.addresses[0][1])
        self.task(self.maintenance())
        return "http://" + self.host + self.prefix

    async def page(self, req):
        return web.FileResponse(
            HERE / "web" / req.match_info.get("asset", "index.html"), headers=HEADERS
        )

    def state(self):
        names = [
            p.name
            for p in self.home.iterdir()
            if not p.name.startswith(".") and (p / "library.tv").exists()
        ]
        out = dict(
            profiles=sorted(names),
            demo=self.demo,
            open=bool(self.v),
            generation=self.generation,
            shortcuts={
                name: (self.home / name / "passkey").read_text()
                for name in names
                if (self.home / name / "passkey").exists()
            },
        )
        if self.v:
            s = self.v.settings
            out.update(self.v.present())
            out.update(
                drive=("http://" + self.host + "/drive/" + self.drive + "/" if self.drive else ""),
                name=self.v.root.name,
                watch=s["watch"],
                tag=digest(self.v.header)[:16],
                job=self.job,
                note=self.note,
                accounts=[
                    {
                        "id": a["id"],
                        "name": a["name"],
                        "receipt": s["receipts"].get(a["id"]),
                        "sync": a == sync.active(self.v),
                    }
                    for a in s["accounts"]
                ],
            )
        return out

    async def drive_request(self, req):
        return await disk.handle(self, req)

    async def lock(self):
        self.drive = None
        self.generation = uid()
        self.v = None
        self.job = {}
        self.note = ""
        self.next_sync = 0
        self.synced_catalog = None
        if self.transfer and not self.transfer.done():
            self.transfer.cancel()
            await asyncio.gather(self.transfer, return_exceptions=True)
        await self.login.clear()

    async def close(self):
        for task in list(self.tasks):
            task.cancel()
        await asyncio.gather(*list(self.tasks), return_exceptions=True)
        await self.lock()
        await self.runner.cleanup()

    async def maintenance(self):
        next_scan = 0
        while True:
            await asyncio.sleep(3)
            async with self.gate:
                if self.login.client and time.monotonic() - self.last > 300:
                    await self.login.clear()
                if not self.v:
                    continue
                if not self.demo and time.monotonic() - self.last > 900:
                    await self.lock()
                elif self.v and time.monotonic() >= next_scan:
                    next_scan = time.monotonic() + 60
                    if self.v.settings["watch"]:
                        try:
                            await self.scan()
                        except Exception as e:
                            self.note = f"Folder import stopped ({type(e).__name__}). Check your folder and retry."

                if (
                    self.v
                    and not self.demo
                    and sync.active(self.v)
                    and not self.login.client
                    and self.job.get("state") != "running"
                ):
                    if time.monotonic() >= self.next_sync or (
                        self.job.get("state") != "failed" and self.synced_catalog is not self.v.catalog
                    ):
                        self.schedule(sync.active(self.v), True)

    async def scan(self):
        count = 0
        for item in self.v.settings["watch"]:
            count += await asyncio.to_thread(self.v.sync, item["path"], item["alias"])
        self.note = f"{count} changes imported at {time.strftime('%H:%M:%S')}."

    def schedule(self, account, automatic):
        self.job = dict(state="running", account=account["name"], done=0, total=0, sync=automatic)
        self.transfer = self.task(self.backup(self.v, account, self.job, automatic))

    async def backup(self, v, account, job, automatic):
        def progress(done, total):
            job.update(done=done, total=total)

        self.synced_catalog = v.catalog
        try:
            receipt = await sync.exchange(v, account, progress, automatic)
            self.next_sync = time.monotonic() + 60
            job.update(state="complete", **receipt)
        except Exception as e:
            delay = max(60, e.seconds if isinstance(e, FloodWaitError) else 0)
            self.next_sync = time.monotonic() + delay
            retry = f"Retrying in {delay}s." if automatic else "Reconnect and retry."
            job.update(state="failed", error=f"{type(e).__name__}. {retry}")

    async def action(self, req):
        op = req.match_info["op"]
        async with self.gate:
            if op == "state":
                return web.json_response(self.state(), headers=HEADERS)
            if op == "quit":
                asyncio.get_running_loop().call_later(0.3, self.stop.set)
                return web.json_response({}, headers=HEADERS)
            if op not in ("open", "create") and (
                (not self.v and op not in ("connect", "confirm", "join", "cancel"))
                or req.headers.get("X-Generation") != self.generation
            ):
                raise ValueError("Vault locked or switched. Refresh this window.")
            self.last = time.monotonic()
            if op == "block":
                await asyncio.to_thread(self.v.stage, await req.read(), req.query["sha"])
                result = {}
            else:
                data = await req.json()
                result = await self.command(op, data)
            if isinstance(result, bytes):
                return web.Response(
                    body=result, content_type="application/octet-stream", headers=HEADERS
                )
            return web.json_response(result or {}, headers=HEADERS)

    async def command(self, op, d):
        v = self.v
        if op in ("connect", "confirm", "join", "cancel"):
            if self.demo:
                raise ValueError("Create a personal vault to use this feature.")
            if op != "cancel" and self.job.get("state") == "running":
                raise ValueError("Wait for the current transfer to finish.")
            if op == "cancel":
                return await self.login.clear()
            if op == "connect":
                return await self.login.begin(d)
            if op == "join":
                if v:
                    raise ValueError("Lock the current vault first.")
                self.v = await self.login.join(self.home / profile(d["name"]), d)
                self.generation = uid()
                return self.state()
            result = await self.login.confirm(d)
            if result:
                return result
            if v:
                await self.login.attach(v)
                self.next_sync = 0
                return {}
            return {"tags": await self.login.discover()}
        if op in ("create", "open"):
            if v or self.demo:
                raise ValueError("Lock this vault first.")
            await self.login.clear()
            root = self.home / profile(d["name"])
            if op == "create" and root.exists():
                raise ValueError("That vault name is in use.")
            self.v = await asyncio.to_thread(
                Vault.create if op == "create" else Vault.open, root, d["password"]
            )
            self.generation = uid()
            return self.state()
        if op == "lock":
            if self.demo:
                raise ValueError("Exit the demo to discard the sample vault.")
            await self.lock()
        elif op == "plan":
            return dict(missing=[h for h in dict.fromkeys(d["hashes"]) if not v.location(h).exists()])
        elif op == "finish":
            r = await asyncio.to_thread(v.finish, d["path"], d["hashes"], d["size"], d.get("expected"))
            return {"id": r["id"]}
        elif op == "folder":
            v.folder(d["path"])
        elif op in ("star", "trash", "restore"):
            return {"path": await asyncio.to_thread(v.change, d["id"], op)}
        elif op == "verify":
            await asyncio.to_thread(v.verify, v.get(d["id"]))
        elif op == "portable":
            return await asyncio.to_thread(portable.package, v, v.get(d["id"]), d["password"])
        elif op == "audit":
            checked = 0
            for row in v.catalog["records"]:
                if not row.get("deleted"):
                    await asyncio.to_thread(v.verify, row)
                    checked += 1
            return dict(checked=checked)
        elif op == "touch":
            pass
        elif self.demo:
            raise ValueError("Create a personal vault to use this feature.")
        elif op == "drive":
            self.drive = secrets.token_urlsafe(32) if d["enable"] else None
        elif op == "watch":
            alias = safe(d["alias"])
            if not Path(d["path"]).is_absolute():
                raise ValueError("Enter an absolute folder path.")
            folder = str(Path(d["path"]).resolve(strict=True))
            if "/" in alias or any(w["alias"] == alias for w in v.settings["watch"]):
                raise ValueError("Use a unique, single folder name.")
            if any(p == alias or p.startswith(alias + "/") for p in v.current()):
                raise ValueError("Choose a new destination to avoid overwriting existing files.")
            count = await asyncio.to_thread(v.sync, folder, alias)
            v.configure(watch=[*v.settings["watch"], {"alias": alias, "path": folder}])
            self.note = f"{count} files imported."
        elif op == "unwatch":
            v.configure(
                watch=[w for w in v.settings["watch"] if w["alias"] != d["alias"]],
                sources={k: x for k, x in v.settings.get("sources", {}).items() if k != d["alias"]},
            )
        elif op == "scan":
            await self.scan()
        elif op == "passkey":
            if not d.get("wrapped"):
                (v.root / "passkey").unlink(missing_ok=True)
            else:
                await asyncio.to_thread(Vault.open, v.root, d["password"])
                write_atomic(v.root / "passkey", d["wrapped"].encode())
        elif op in ("backup", "disconnect", "autosync"):
            if self.job.get("state") == "running":
                raise ValueError("One backup is already running.")
            account = next((a for a in v.settings["accounts"] if a["id"] == d["id"]), None)
            if not account:
                raise ValueError("Select a connected account.")
            if op == "disconnect":
                v.configure(
                    accounts=[a for a in v.settings["accounts"] if a != account],
                    sync=None if account == sync.active(v) else v.settings.get("sync"),
                )
            elif op == "autosync":
                v.configure(sync=account["id"] if d["enable"] else None)
                self.next_sync = 0
                self.job = {}
            else:
                self.schedule(account, account == sync.active(v))
        else:
            raise ValueError("Unknown request.")

    async def stream(self, req, record=None):
        v = self.v
        if not v or (record is None and req.query.get("g") != self.generation):
            raise web.HTTPForbidden()
        self.last = time.monotonic()
        row = record or v.get(req.match_info["id"])
        size = row["size"]
        try:
            start, stop = byte_range(req.headers.get("Range"), size)
        except ValueError:
            return web.Response(status=416, headers={"Content-Range": f"bytes */{size}"})
        name = PurePosixPath(row["path"]).name
        mime = MEDIA.get(name.rsplit(".", 1)[-1].lower(), "application/octet-stream")
        partial = "Range" in req.headers
        headers = HEADERS | {
            "Accept-Ranges": "bytes",
            "Content-Length": str(stop - start),
            "Content-Type": mime,
            "Content-Security-Policy": "default-src 'none'; sandbox",
        }
        if "download" in req.query or mime == "application/octet-stream":
            headers["Content-Disposition"] = "attachment; filename*=UTF-8''" + quote(name)
        if partial:
            headers["Content-Range"] = f"bytes {start}-{stop - 1}/{size}"
        out = web.StreamResponse(status=206 if partial else 200, headers=headers)
        await out.prepare(req)
        if req.method != "HEAD":
            pieces = v.pieces(row, start, stop)
            while self.v is v:
                part = await asyncio.to_thread(next, pieces, None)
                if part is None:
                    break
                await out.write(part)
        await out.write_eof()
        return out
