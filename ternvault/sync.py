"""Two-way sync over immutable encrypted snapshots in Saved Messages."""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path

from telethon.errors import SessionPasswordNeededError

from . import replica
from .store import BLOCK, Vault, digest, now, safe, uid, write_atomic


def merge(*catalogs):
    """Union immutable revisions. Logical clocks survive offline edits and clock skew."""
    records, events = {}, {}
    folders, stars = set(), set()
    for catalog in catalogs:
        folders.update(map(safe, catalog["folders"]))
        stars.update(map(safe, catalog["stars"]))
        for path, event in catalog.get("star_events", {}).items():
            events[safe(path)] = max(events.get(path, []), event)
        for index, row in enumerate(catalog["records"], 1):
            safe(row["path"])
            if "clock" not in row:  # Preserve order of pre-sync archives.
                row = dict(row, clock=index)
            if records.setdefault(row["id"], row) != row:
                raise ValueError("Conflicting data for an immutable file version.")
    for path, (_, _, active) in events.items():
        (stars.add if active else stars.discard)(path)
    result = dict(
        records=sorted(records.values(), key=lambda r: (r["clock"], r["id"])),
        folders=sorted(folders),
        stars=sorted(stars),
    )
    if events:
        result["star_events"] = events
    return result


def fingerprint(catalog):
    return digest(json.dumps(catalog, sort_keys=True, separators=(",", ":")).encode())


def snapshots(known):
    return sorted((t, n) for t, n in known if re.fullmatch("index-[a-f0-9]{64}", n))


async def fetch(remote, tag, name):
    raw = await remote.get(tag, name)
    if not raw or name != "index-" + digest(raw) or digest(raw[:20])[:16] != tag:
        raise ValueError("Unexpected snapshot. Check Saved Messages.")
    return raw


async def join(root: Path, password, remote, tag, account):
    """Authenticate the key before creating a resumable, empty local replica."""
    if root.exists():
        raise ValueError("Choose a new local vault name.")
    names = [n for t, n in snapshots(await remote.scan()) if t == tag]
    if not names:
        raise ValueError("No matching vault in Saved Messages.")
    raw = await fetch(remote, tag, names[-1])
    v = await asyncio.to_thread(Vault, root, password, raw[:20])
    v.unpack(raw)
    root.mkdir(parents=True, exist_ok=False)
    v.configure(accounts=[account], sync=account["id"], joining=True)
    v.commit(v.catalog)
    return v


def install(v, sha, raw):
    data = v.decrypt(raw, bytes.fromhex(sha))
    if digest(data) != sha or not 0 < len(data) <= BLOCK:
        raise ValueError("Invalid remote file block.")
    write_atomic(v.location(sha), raw)


async def reconcile(v, remote, progress=lambda done, total: None):
    """Pull and authenticate first. Never expose a version with missing blocks."""
    tag = digest(v.header)[:16]
    known = await remote.scan()
    names = {n for t, n in snapshots(known) if t == tag}
    if v.settings.get("joining") and not names:
        raise ValueError("Waiting for the source vault.")
    seen = set(v.settings.get("seen", []))
    # Retain a single merged history even on a phone joining years of snapshots.
    equivalents = {}
    before = v.catalog
    merged = merge(before)
    for name in sorted(names - seen):
        raw = await fetch(remote, tag, name)
        incoming = merge(v.unpack(raw))
        equivalents[fingerprint(incoming)] = name
        merged = merge(merged, incoming)

    downloaded = uploaded = 0
    missing = [sha for sha in replica.inventory(merged) if not v.location(sha).exists()]
    for sha in missing:
        block = await remote.get(tag, v.object_name(sha))
        await asyncio.to_thread(install, v, sha, block)
        downloaded += 1
        progress(downloaded, len(missing))
    previous = {r["id"] for r in before["records"]}
    for row in merged["records"]:
        if row["id"] not in previous and not row.get("deleted"):
            await asyncio.to_thread(v.verify, row)

    # A local import can commit while a download is in progress.
    with v.guard:
        if before is not v.catalog:
            merged = merge(v.catalog, merged)
        if merged != v.catalog:
            v.commit(merged)
        raw = (v.root / "library.tv").read_bytes()

    blocks = replica.inventory(merged)
    for i, sha in enumerate(blocks, 1):
        name = v.object_name(sha)
        if (tag, name) not in known:
            await asyncio.to_thread(v.read, sha)
            await remote.put(tag, name, v.location(sha).read_bytes())
            uploaded += 1
        progress(i, len(blocks))

    # The same catalog can have many ciphertexts. Remember the exact remote
    # equivalent so an idle device never publishes another random nonce.
    local = digest(raw)
    match = "index-" + local
    checkpoint = v.settings.get("matched", {})
    if checkpoint.get("local") == local and checkpoint.get("remote") in names:
        match = checkpoint["remote"]
    if equivalents:
        match = equivalents.get(fingerprint(merged), match)
    if match not in names:
        await remote.put(tag, match, raw)
        names.add(match)
    v.configure(seen=sorted(names), matched=dict(local=local, remote=match), joining=False)
    return dict(
        time=now(),
        tag=tag,
        blocks=len(blocks),
        uploaded=uploaded,
        downloaded=downloaded,
        snapshot=match,
        local=local,
    )


class Login:
    """An in-memory sign-in attempt. Never persist OTPs or two-step passwords."""

    def __init__(self):
        self.client = self.account = None

    async def clear(self):
        self.phone = None
        client, self.client, self.account = self.client, None, None
        if client:
            await client.disconnect()

    async def begin(self, data):
        await self.clear()
        if not re.fullmatch(r"[1-9][0-9]{0,9}", str(data["api"]).strip()) or not re.fullmatch(
            r"[0-9a-fA-F]{32}", data["secret"].strip()
        ):
            raise ValueError("Check the API ID and 32-character API hash from my.telegram.org.")
        self.account = dict(api=int(data["api"]), secret=data["secret"].strip(), id=uid())
        self.phone = data["phone"].strip()
        self.client = replica.session(self.account)
        await self.client.connect()
        await self.client.send_code_request(self.phone)

    async def confirm(self, data):
        if not self.client:
            raise ValueError("Request a login code first.")
        try:
            if data.get("password"):
                me = await self.client.sign_in(password=data["password"])
            else:
                me = await self.client.sign_in(self.phone, data["code"].strip())
        except SessionPasswordNeededError:
            return {"twoFactor": True}
        self.account.update(
            name=me.first_name or "Telegram", user=me.id, session=self.client.session.save()
        )
        self.phone = None
        return {}

    async def discover(self):
        known = await replica.SavedMessages(self.client).scan()
        return sorted({tag for tag, _ in snapshots(known)})

    async def attach(self, v, enable=True):
        a = self.account
        others = [old for old in v.settings["accounts"] if old["user"] != a["user"]]
        v.configure(accounts=others + [a], sync=a["id"] if enable else v.settings.get("sync"))
        await self.clear()

    async def join(self, root, data):
        if not self.client or not self.account.get("session"):
            raise ValueError("Sign in to Telegram first.")
        v = await join(
            root, data["password"], replica.SavedMessages(self.client), data["tag"], self.account
        )
        await self.clear()
        return v


def active(v):
    return next((a for a in v.settings["accounts"] if a["id"] == v.settings.get("sync")), None)


async def exchange(v, account, progress, automatic=True):
    client = replica.session(account)
    try:
        await client.connect()
        if not await client.is_user_authorized():
            raise ValueError("Reconnect Telegram to sync this vault.")
        transfer = reconcile if automatic else replica.replicate
        receipt = await transfer(v, replica.SavedMessages(client), progress)
        v.configure(receipts=v.settings["receipts"] | {account["id"]: receipt})
        return receipt
    finally:
        await client.disconnect()
