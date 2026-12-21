"""Snapshots in Telegram Saved Messages. Device settings never leave the device."""

from __future__ import annotations

import asyncio
import io
import re
import shutil
import sys
import tempfile
from pathlib import Path

from telethon import TelegramClient
from telethon.sessions import StringSession

from .store import Vault, digest, now, write_atomic

PREFIX = "Ternvault_v1"


def session(config):
    return TelegramClient(
        StringSession(config.get("session", "")),
        int(config["api"]),
        config["secret"],
        device_model="Ternvault Android" if hasattr(sys, "getandroidapilevel") else "Ternvault Desktop",
        app_version="0.2.0",
        receive_updates=False,
        connection_retries=2,
        flood_sleep_threshold=0,
    )


class SavedMessages:
    def __init__(self, client):
        self.client = client
        self.messages = {}

    async def scan(self):
        self.messages = {}
        async for message in self.client.iter_messages("me", search=PREFIX):
            parts = (message.raw_text or "").split()
            if (
                len(parts) == 3
                and parts[0] == PREFIX
                and message.document
                and re.fullmatch("[0-9a-f]{16}", parts[1])
            ):
                self.messages.setdefault((parts[1], parts[2]), message)
        return set(self.messages)

    async def put(self, tag, name, raw):
        stream = io.BytesIO(raw)
        stream.name = "payload.bin"
        await self.client.send_file(
            "me", stream, force_document=True, caption=f"{PREFIX} {tag} {name}", parse_mode=None
        )

    async def get(self, tag, name):
        if (tag, name) not in self.messages:
            raise ValueError("Snapshot is missing a required object.")
        message = self.messages[tag, name]
        limit = 64 * 1024**2 if name.startswith("index-") else 4 * 1024**2 + 28
        if message.document.size > limit:
            raise ValueError("Unexpected Telegram document size.")
        return await self.client.download_media(message, file=bytes)


def inventory(catalog):
    return sorted({sha for record in catalog["records"] for sha in record.get("blocks", [])})


async def replicate(vault, remote, progress):
    with vault.guard:
        raw = (vault.root / "library.tv").read_bytes()
        catalog = vault.unpack(raw)
    tag = digest(vault.header)[:16]
    pending = inventory(catalog)
    known = await remote.scan()
    uploaded = 0
    for i, sha in enumerate(pending):
        name = vault.object_name(sha)
        if (tag, name) not in known:
            await asyncio.to_thread(vault.read, sha)
            await remote.put(tag, name, vault.location(sha).read_bytes())
            uploaded += 1
        progress(i + 1, len(pending))
    snapshot = "index-" + digest(raw)
    if (tag, snapshot) not in known:
        await remote.put(tag, snapshot, raw)
    return dict(time=now(), tag=tag, blocks=len(pending), uploaded=uploaded, snapshot=snapshot)


async def recover(root: Path, password, remote, tag, snapshot):
    """Stage a complete restore beside the target. A failed restore never replaces a vault."""
    if root.exists():
        raise ValueError("Restore into a new profile.")
    raw = await remote.get(tag, snapshot)
    if snapshot != "index-" + digest(raw) or digest(raw[:20])[:16] != tag:
        raise ValueError("Unexpected snapshot.")
    root.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=root.parent, prefix=".restore-"))
    try:
        vault = Vault(work, password, raw[:20])
        catalog = vault.unpack(raw)
        for sha in inventory(catalog):
            block = await remote.get(tag, vault.object_name(sha))
            write_atomic(vault.location(sha), block)
            vault.read(sha)
        for row in catalog["records"]:
            if not row.get("deleted"):
                vault.verify(row)
        write_atomic(work / "library.tv", raw)
        work.rename(root)
    finally:
        if work.exists():
            shutil.rmtree(work)
