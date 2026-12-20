"""Storage contract, including crash/retry paths and a second-device restore."""

import asyncio
import hashlib
import io

import pytest
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from ternvault import replica
from ternvault.portable import package
from ternvault.store import BLOCK, Vault, digest, safe

PASS = "archive sample 1234"


@pytest.fixture
def v(tmp_path):
    return Vault.create(tmp_path / "vaults" / "one", PASS)


def put(v, path, raw):
    return v.ingest(path, io.BytesIO(raw), len(raw), v.current().get(path, {}).get("id"))


@pytest.mark.parametrize(
    "name",
    ["../x", "a/../x", "/a", "C:/b", "nul.txt", "aux", "x.", "x ", "", "test\\z", "x//z", "a\0b", "F:"],
)
def test_portable_paths(name):
    with pytest.raises(ValueError):
        safe(name)


@pytest.mark.parametrize("size", [0, 1, BLOCK - 1, BLOCK, BLOCK + 37])
def test_roundtrip(v, size):
    raw = bytes(size)
    r = put(v, "报告/file 📷.bin", raw)
    other = Vault.open(v.root, PASS)
    assert b"".join(other.pieces(other.get(r["id"]))) == raw
    assert other.verify(r)
    assert b"".join(other.pieces(r, 32, 72)) == raw[32:72]


def test_resume_without_catalog_entry(v):
    raw = b"abc"
    sha = digest(raw)
    v.stage(raw, sha)
    first = v.location(sha).read_bytes()
    reloaded = Vault.open(v.root, PASS)
    assert not reloaded.current()
    assert reloaded.location(sha).exists()
    r = reloaded.finish("a", [sha], 3, None)
    assert reloaded.verify(r)
    put(reloaded, "b", raw)
    assert v.location(sha).read_bytes() == first
    assert reloaded.present()["unique"] == 3
    assert reloaded.present()["logical"] == 6
    assert reloaded.present()["duplicates"] == 1


def test_versions_and_collision(v):
    a = put(v, "test.txt", b"old")
    b = put(v, "test.txt", b"new")
    assert v.change(a["id"], "restore") == "test (restored 1).txt"
    with pytest.raises(ValueError):
        v.change(a["id"], "trash")
    assert v.current()["test.txt"] == b
    v.change(b["id"], "trash")
    assert "test.txt" not in v.current()
    assert v.change(a["id"], "restore") == "test.txt"
    assert len(v.present()["rows"]) == 4


def test_conflict_and_incomplete_blocks(v):
    r = put(v, "test", b"current")
    v.stage(b"stale", digest(b"stale"))
    with pytest.raises(ValueError, match="newer"):
        v.finish("test", [digest(b"stale")], 5, None)
    with pytest.raises(ValueError):
        v.finish("test", [], 4, r["id"])
    assert v.current()["test"] == r
    with pytest.raises(ValueError):
        v.stage(b"wrong", digest(b"test"))
    with pytest.raises(ValueError):
        put(v, "test/nested", b"")


def test_no_plaintext_in_storage(v):
    v.configure(accounts=[{"secret": "example-secret-value", "session": "dummy-session"}])
    put(v, "super-private-note.txt", b"content not in plaintext")
    for file in v.root.rglob("*"):
        if file.is_file():
            for value in (
                b"example-secret-value",
                b"dummy-session",
                b"super-private-note",
                b"content not in plaintext",
            ):
                assert value not in file.read_bytes()
    with pytest.raises(InvalidTag):
        Vault.open(v.root, "this is the wrong passphrase")
    assert Vault.open(v.root, PASS).settings["accounts"] == v.settings["accounts"]


def test_corrupt_content_detected(v):
    r = put(v, "a", b"hello")
    f = v.location(r["blocks"][0])
    data = bytearray(f.read_bytes())
    data[-1] ^= 1
    f.write_bytes(data)
    with pytest.raises(InvalidTag):
        v.verify(r)


def test_automatic_folder_import(v, tmp_path):
    src = tmp_path / "input"
    src.mkdir()
    doc = src / "meeting.txt"
    doc.write_text("one")
    assert v.sync(src, "Meetings") == 1
    assert v.sync(src, "Meetings") == 0
    doc.write_text("two")
    assert v.sync(src, "Meetings") == 1
    doc.unlink()
    assert v.sync(src, "Meetings") == 0
    assert len(v.present()["rows"]) == 2
    assert b"".join(v.pieces(v.current()["Meetings/meeting.txt"])) == b"two"
    with pytest.raises(ValueError):
        v.sync(tmp_path, "Bad")


def test_portable_format(v):
    password = "transfer only 456"
    raw = package(v, put(v, "a/note.md", b"portable data"), password)
    assert raw[:6] == b"TERN01"
    key = hashlib.pbkdf2_hmac("sha256", password.encode(), raw[6:22], 600000, 32)
    assert AESGCM(key).decrypt(raw[22:34], raw[34:], raw[:22]) == b"note.md\0portable data"


class Remote:
    def __init__(self):
        self.content = {}
        self.limit = 1

    async def put(self, tag, name, raw):
        if len(self.content) >= self.limit:
            raise ConnectionError
        assert (tag, name) not in self.content
        self.content[tag, name] = raw

    async def get(self, tag, name):
        return self.content[tag, name]

    async def scan(self):
        return set(self.content)


def test_failed_backup_resumes_and_restores(v, tmp_path):
    async def flow():
        one, two = Remote(), Remote()
        v.configure(accounts=[{"session": "should remain local"}])
        put(v, "big", b"a" * BLOCK + b"tail")
        put(v, "copy", b"tail")

        def progress(done, total):
            assert done <= total

        with pytest.raises(ConnectionError):
            await replica.replicate(v, one, progress)
        assert len(one.content) == 1 and not any("index" in k[1] for k in one.content)
        one.limit = two.limit = 10
        receipt = await replica.replicate(v, one, progress)
        assert receipt["uploaded"] == 1 and receipt["blocks"] == 2
        assert (await replica.replicate(v, one, progress))["uploaded"] == 0
        assert (await replica.replicate(v, two, progress))["uploaded"] == 2
        args = (PASS, one, receipt["tag"], receipt["snapshot"])
        await replica.recover(tmp_path / "new", *args)
        other = Vault.open(tmp_path / "new", PASS)
        assert other.present() == v.present()
        assert not other.settings["accounts"]
        damaged = next(iter(one.content))
        one.content[damaged] = bytes(len(one.content[damaged]))
        with pytest.raises(InvalidTag):
            await replica.recover(tmp_path / "bad", *args)
        assert not (tmp_path / "bad").exists()

    asyncio.run(flow())
