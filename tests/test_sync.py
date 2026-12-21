"""Run two real controllers against a Telegram double with no network credentials."""

import asyncio
import io
from types import SimpleNamespace

import pytest
from cryptography.exceptions import InvalidTag
from telethon.errors import SessionPasswordNeededError

from ternvault import replica, sync
from ternvault.mobile import Phone
from ternvault.service import Desktop
from ternvault.store import BLOCK, Vault, digest

PASS = "synthetic test passphrase"
CONFIG = dict(api="123", secret="0" * 32, phone="+0000000000")
LOCAL = dict(id="local", user=42, name="Fixture", session="only-on-device")


def put(v, path, payload):
    return v.ingest(path, io.BytesIO(payload), len(payload), v.current().get(path, {}).get("id"))


class Remote:
    def __init__(self):
        self.data = {}
        self.reads = 0

    async def scan(self):
        return set(self.data)

    async def get(self, tag, name):
        self.reads += 1
        return self.data[tag, name]

    async def put(self, tag, name, raw):
        assert (tag, name) not in self.data
        self.data[tag, name] = raw


async def pair(tmp):
    remote = Remote()
    a = Vault.create(tmp / "a", PASS)
    put(a, "first.txt", b"initial")
    a.folder("Trips")
    receipt = await sync.reconcile(a, remote)
    b = await sync.join(tmp / "b", PASS, remote, receipt["tag"], LOCAL)
    await sync.reconcile(b, remote)
    return a, b, remote


def test_two_way_offline_conflict_no_echo(tmp_path):
    async def run():
        a, b, remote = await pair(tmp_path)
        one = put(a, "first.txt", b"one")
        two = put(b, "first.txt", b"two")
        b.change(two["id"], "star")
        await sync.reconcile(b, remote)
        await sync.reconcile(a, remote)
        await sync.reconcile(b, remote)
        assert a.catalog == b.catalog
        for row in (one, two):
            assert a.verify(a.get(row["id"])) and b.verify(b.get(row["id"]))
        assert b.catalog["stars"] == ["first.txt"]
        head = a.current()["first.txt"]["id"]
        a.change(head, "star")
        a.change(head, "trash")
        await sync.reconcile(a, remote)
        await sync.reconcile(b, remote)
        assert not b.current() and not b.catalog["stars"]
        b.change(one["id"], "restore")
        await sync.reconcile(b, remote)
        await sync.reconcile(a, remote)
        assert a.current()["first.txt"]["hash"] == digest(b"one")
        before = (len(remote.data), remote.reads)
        for v in (Vault.open(a.root, PASS), Vault.open(b.root, PASS)):
            await sync.reconcile(v, remote)
        assert (len(remote.data), remote.reads) == before

    asyncio.run(run())


def test_interrupted_join_keeps_verified_blocks(tmp_path):
    async def run():
        a, b, remote = await pair(tmp_path)
        row = put(a, "big", b"y" * BLOCK + b"tail")
        receipt = await sync.reconcile(a, remote)
        tag = receipt["tag"]
        with pytest.raises(InvalidTag):
            await sync.join(tmp_path / "wrong", "wrong", remote, tag, LOCAL)
        assert not (tmp_path / "wrong").exists()
        first, last = sorted(row["blocks"])
        key = (tag, a.object_name(last))
        valid = remote.data[key]
        remote.data[key] = bytes(len(valid))
        with pytest.raises(InvalidTag):
            await sync.reconcile(b, remote)
        assert "big" not in b.current() and b.location(first).exists() and not b.location(last).exists()
        remote.data[key] = valid
        await sync.reconcile(b, remote)
        assert b.verify(b.current()["big"])
        assert b"only-on-device" not in b"".join(remote.data.values())

    asyncio.run(run())


def test_edit_while_pulling(tmp_path):
    async def run():
        a, b, remote = await pair(tmp_path)
        put(a, "report", b"phone")
        await sync.reconcile(a, remote)
        original = remote.get

        async def get(tag, name):
            if not name.startswith("index-"):
                put(b, "during", b"local")
            return await original(tag, name)

        remote.get = get
        await sync.reconcile(b, remote)
        remote.get = original
        await sync.reconcile(a, remote)
        assert set(a.current()) == {"first.txt", "report", "during"}
        assert b.catalog == a.catalog

    asyncio.run(run())


class Client:
    def __init__(self, messages):
        self.messages = messages
        self.session = SimpleNamespace(save=lambda: "only-on-device")

    async def connect(self):
        pass

    async def disconnect(self):
        pass

    async def is_user_authorized(self):
        return True

    async def send_code_request(self, phone):
        assert phone == CONFIG["phone"]

    async def sign_in(self, *args, **kwargs):
        if not kwargs.get("password"):
            raise SessionPasswordNeededError(request=None)
        return SimpleNamespace(first_name="Test", id=42)

    async def iter_messages(self, peer, search):
        assert peer == "me" and search == replica.PREFIX
        for message in reversed(self.messages):
            yield message

    async def send_file(self, peer, stream, **kwargs):
        assert peer == "me" and kwargs["force_document"]
        raw = stream.read()
        self.messages.append(
            SimpleNamespace(
                raw_text=kwargs["caption"], data=raw, document=SimpleNamespace(size=len(raw))
            )
        )

    async def download_media(self, message, file):
        return message.data


def test_phone_first_login_and_desktop_discovery(tmp_path, monkeypatch):
    messages = []
    monkeypatch.setattr(replica, "session", lambda config: Client(messages))

    async def run():
        mobile = Phone(tmp_path / "phone")
        desktop = Desktop(tmp_path / "desktop")
        await desktop.start()
        try:
            await mobile.command("begin", CONFIG)
            assert (await mobile.command("confirm", {"code": "00000"}))["twoFactor"]
            assert not (await mobile.command("confirm", {"password": "second"}))["tags"]
            result = await mobile.command("create", dict(name="Test", password=PASS, link=True))
            await mobile.task
            source = tmp_path / "input"
            source.write_bytes(b"phone file")
            with source.open("rb") as stream:
                await mobile.command("add", dict(fd=stream.fileno(), path="file"))
                await mobile.task
            assert result["syncing"] and messages
            await desktop.command("connect", CONFIG)
            assert (await desktop.command("confirm", {"code": "00000"}))["twoFactor"]
            assert (await desktop.command("confirm", {"password": "second"}))["tags"] == [result["tag"]]
            await desktop.command("join", dict(name="Laptop", password=PASS, tag=result["tag"]))
            async with asyncio.timeout(10):
                while "file" not in desktop.v.current():
                    await asyncio.sleep(0.1)
            assert desktop.v.verify(desktop.v.current()["file"])
            assert "only-on-device" not in str(desktop.state())
            assert desktop.v.header == mobile.v.header
            put(desktop.v, "laptop", b"other way")
            async with asyncio.timeout(10):
                while desktop.synced_catalog is not desktop.v.catalog:
                    await asyncio.sleep(0.1)
            await desktop.transfer
            await mobile.command("lock", {})
            await mobile.command("open", dict(name="Test", password=PASS))
            await mobile.task
            assert mobile.v.verify(mobile.v.current()["laptop"])
            await mobile.command("toggle", {})
            assert not sync.active(mobile.v)
        finally:
            await mobile.lock()
            await desktop.close()

    asyncio.run(run())


def test_prior_snapshot_and_tamper(tmp_path):
    async def run():
        a = Vault.create(tmp_path / "old", PASS)
        put(a, "a", b"old")
        put(a, "a", b"new")
        for row in a.catalog["records"]:
            row.pop("clock")
        a.commit(a.catalog)
        remote = Remote()
        old = await replica.replicate(a, remote, lambda *_: None)
        b = await sync.join(tmp_path / "new", PASS, remote, old["tag"], LOCAL)
        await sync.reconcile(b, remote)
        assert b.current()["a"]["hash"] == digest(b"new")
        remote.data[old["tag"], "index-" + "0" * 64] = b"corrupted"
        with pytest.raises(ValueError, match="Unexpected"):
            await sync.reconcile(b, remote)
        assert b.verify(b.current()["a"])

    asyncio.run(run())


def test_watched_folder_does_not_undo_remote_changes(tmp_path):
    async def run():
        a, b, remote = await pair(tmp_path / "vaults")
        source = tmp_path / "source"
        source.mkdir()
        path = source / "note"
        path.write_bytes(b"one")
        assert a.sync(source, "Notes") == 1
        await sync.reconcile(a, remote)
        await sync.reconcile(b, remote)
        phone = put(b, "Notes/note", b"phone")
        await sync.reconcile(b, remote)
        await sync.reconcile(a, remote)
        assert a.sync(source, "Notes") == 0
        assert a.current()["Notes/note"] == phone
        b.change(phone["id"], "trash")
        await sync.reconcile(b, remote)
        await sync.reconcile(a, remote)
        assert a.sync(source, "Notes") == 0
        assert "Notes/note" not in a.current()
        path.write_bytes(b"new laptop edit")
        assert a.sync(source, "Notes") == 1

    asyncio.run(run())


def test_desktop_first_phone_join(tmp_path, monkeypatch):
    messages = []
    monkeypatch.setattr(replica, "session", lambda config: Client(messages))

    async def run():
        original = Vault.create(tmp_path / "desktop", PASS)
        row = put(original, "Reports/today.txt", b"Desk")
        await sync.exchange(original, LOCAL, lambda *_: None)
        phone = Phone(tmp_path / "phone")
        try:
            await phone.command("begin", CONFIG)
            assert (await phone.command("confirm", {"code": "00000"}))["twoFactor"]
            tags = (await phone.command("confirm", {"password": "second"}))["tags"]
            await phone.command("join", dict(tag=tags[0], password=PASS, name="Mobile"))
            await phone.task
            assert phone.v.verify(phone.v.get(row["id"]))
            await phone.command("star", {"id": row["id"]})
            await phone.task
            await sync.exchange(original, LOCAL, lambda *_: None)
            assert original.catalog["stars"] == ["Reports/today.txt"]
            await phone.command("disconnect", {})
            assert not phone.v.settings["accounts"]
        finally:
            await phone.lock()

    asyncio.run(run())
