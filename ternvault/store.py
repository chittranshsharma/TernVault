"""One immutable object per unique block, one atomic encrypted index per vault."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import tempfile
import threading
import time
from pathlib import Path, PurePosixPath

if hasattr(sys, "getandroidapilevel"):
    from app.ternvault.viewer import BlockCipher

    class AESGCM:
        def __init__(self, key):
            self.backend = BlockCipher(key)

        def encrypt(self, nonce, data, aad):
            return bytes(self.backend.seal(nonce, data, aad))

        def decrypt(self, nonce, data, aad):
            return bytes(self.backend.open(nonce, data, aad))
else:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

BLOCK = 4 * 1024 * 1024
MAGIC = b"TV01"
HEX = re.compile("[0-9a-f]{64}")
RESERVED = re.compile(r"(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", re.IGNORECASE)


def safe(path):
    if not isinstance(path, str) or len(path.encode()) > 1024:
        raise ValueError("Provide a shorter relative path.")
    for part in path.split("/"):
        if (
            not part
            or part.endswith((" ", "."))
            or len(part.encode()) > 240
            or RESERVED.fullmatch(part)
            or re.search(r'[\x00-\x1f\\:*?"<>|]', part)
        ):
            raise ValueError("Use a relative file name without reserved characters or dot segments.")
    return path


def write_atomic(target, content):
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = tempfile.NamedTemporaryFile(dir=target.parent, delete=False, suffix=".part")
    try:
        with temp:
            temp.write(content)
            temp.flush()
            os.fsync(temp.fileno())
        os.replace(temp.name, target)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()


def now():
    return int(time.time() * 1000)


def uid():
    return secrets.token_hex(16)


class Vault:
    def __init__(self, root: Path, password: str, header: bytes):
        if len(header) != 20 or header[:4] != MAGIC:
            raise ValueError("Unrecognized archive format.")
        self.root, self.header = root, header
        self.guard = threading.RLock()
        if hasattr(sys, "getandroidapilevel"):
            keys = hashlib.scrypt(
                password.encode(), salt=header[4:], n=65536, r=8, p=1, dklen=64, maxmem=128 * 1024**2
            )
        else:
            keys = Scrypt(salt=header[4:], length=64, n=2**16, r=8, p=1).derive(password.encode())
        self.cipher = AESGCM(keys[:32])
        self.naming = keys[32:]
        self.catalog = {"records": [], "folders": [], "stars": []}
        self.settings = {"watch": [], "accounts": [], "receipts": {}}

    @classmethod
    def create(cls, root, password):
        if len(password) < 12:
            raise ValueError("Use a passphrase of at least 12 characters.")
        v = cls(root, password, MAGIC + secrets.token_bytes(16))
        root.mkdir(parents=True, exist_ok=False)
        v.commit(v.catalog)
        return v

    @classmethod
    def open(cls, root, password):
        data = (root / "library.tv").read_bytes()
        v = cls(root, password, data[:20])
        v.catalog = v.unpack(data)
        if (root / "device.tv").exists():
            v.settings = json.loads(v.decrypt((root / "device.tv").read_bytes(), b"device"))
        return v

    def encrypt(self, data, label):
        nonce = os.urandom(12)
        return nonce + self.cipher.encrypt(nonce, data, self.header + label)

    def decrypt(self, data, label):
        return self.cipher.decrypt(data[:12], data[12:], self.header + label)

    def unpack(self, raw):
        if raw[:20] != self.header:
            raise ValueError("Snapshot belongs to a different vault.")
        return json.loads(self.decrypt(raw[20:], b"index"))

    def commit(self, catalog):
        raw = self.header + self.encrypt(encode(catalog), b"index")
        write_atomic(self.root / "library.tv", raw)
        self.catalog = catalog

    def configure(self, **updates):
        with self.guard:
            new = self.settings | updates
            write_atomic(self.root / "device.tv", self.encrypt(encode(new), b"device"))
            self.settings = new

    def object_name(self, sha):
        if not HEX.fullmatch(sha):
            raise ValueError("Invalid block identifier.")
        return hmac.digest(self.naming, bytes.fromhex(sha), "sha256").hex()

    def location(self, sha):
        return self.root / "blocks" / self.object_name(sha)

    def stage(self, data, sha):
        if not 0 < len(data) <= BLOCK or digest(data) != sha:
            raise ValueError("Block length or digest mismatch.")
        target = self.location(sha)
        if not target.exists():
            write_atomic(target, self.encrypt(data, bytes.fromhex(sha)))

    def read(self, sha):
        data = self.decrypt(self.location(sha).read_bytes(), bytes.fromhex(sha))
        if digest(data) != sha:
            raise ValueError("Block verification failed.")
        return data

    def pieces(self, r, start=0, stop=None):
        stop = r["size"] if stop is None else min(r["size"], stop)
        for i in range(start // BLOCK, (stop + BLOCK - 1) // BLOCK):
            part = self.read(r["blocks"][i])
            yield part[max(0, start - i * BLOCK) : stop - i * BLOCK]

    def verify(self, r):
        h = hashlib.sha256()
        length = 0
        for part in self.pieces(r):
            h.update(part)
            length += len(part)
        if h.hexdigest() != r["hash"] or length != r["size"]:
            raise ValueError("File verification failed.")
        return True

    def current(self):
        heads = {}
        for r in self.catalog["records"]:
            heads[r["path"]] = r
        return {p: r for p, r in heads.items() if not r.get("deleted")}

    def get(self, ident):
        for r in reversed(self.catalog["records"]):
            if r["id"] == ident and not r.get("deleted"):
                return r
        raise ValueError("File version is unavailable. Refresh the library.")

    def present(self):
        heads = self.current()
        seen = set()
        rows = []
        logical = 0
        unique = 0
        duplicates = 0
        previous = set()
        for r in reversed(self.catalog["records"]):
            if r.get("deleted"):
                continue
            active = heads.get(r["path"]) == r
            duplicated = False
            if active:
                logical += r["size"]
                duplicated = r["hash"] in previous
                duplicates += int(duplicated)
                previous.add(r["hash"])
                for i, sha in enumerate(r["blocks"]):
                    if sha not in seen:
                        seen.add(sha)
                        unique += min(BLOCK, r["size"] - i * BLOCK)
            rows.append(
                {k: v for k, v in r.items() if k != "blocks"}
                | dict(
                    active=active,
                    starred=r["path"] in self.catalog["stars"],
                    duplicate=duplicated,
                    chunks=len(r["blocks"]),
                )
            )
        return dict(
            rows=rows,
            folders=self.catalog["folders"],
            logical=logical,
            unique=unique,
            duplicates=duplicates,
            block=BLOCK,
        )

    def _available(self, path, folder=False):
        safe(path)
        existing = list(self.current()) + self.catalog["folders"]
        for other in existing:
            if other.casefold() == path.casefold() and (
                other != path or folder or other in self.catalog["folders"]
            ):
                raise ValueError("A file or folder already uses this name.")
            if not folder and other.casefold().startswith(path.casefold() + "/"):
                raise ValueError("A folder already uses this name.")
        for parent in PurePosixPath(path).parents:
            if str(parent).casefold() in {p.casefold() for p in self.current()}:
                raise ValueError("A file blocks this folder.")

    def folder(self, path):
        with self.guard:
            self._available(path, True)
            self.commit(self.catalog | {"folders": [*self.catalog["folders"], path]})

    def next_clock(self):
        records = self.catalog["records"]
        return max(len(records), max((r.get("clock", 0) for r in records), default=0)) + 1

    def append(self, row):
        record = row | dict(id=uid(), time=now(), clock=self.next_clock())
        self.commit(self.catalog | {"records": [*self.catalog["records"], record]})
        return record

    def finish(self, path, blocks, size, expected):
        safe(path)
        if size < 0 or len(blocks) != (size + BLOCK - 1) // BLOCK:
            raise ValueError("Incomplete file.")
        h = hashlib.sha256()
        for i, sha in enumerate(blocks):
            part = self.read(sha)
            if len(part) != min(BLOCK, size - i * BLOCK):
                raise ValueError("Incomplete block.")
            h.update(part)
        with self.guard:
            self._available(path)
            old = self.current().get(path)
            if old and old["hash"] == h.hexdigest():
                return old
            if (old and old["id"]) != expected:
                raise ValueError("A newer version exists. Refresh before saving another version.")
            return self.append(dict(path=path, blocks=blocks, size=size, hash=h.hexdigest()))

    def ingest(self, path, stream, size, expected=None):
        hashes = []
        while data := stream.read(BLOCK):
            sha = digest(data)
            self.stage(data, sha)
            hashes.append(sha)
        return self.finish(path, hashes, size, expected)

    def change(self, ident, action):
        with self.guard:
            r = self.get(ident)
            path = r["path"]
            heads = self.current()
            if action == "restore":
                self.verify(r)
                name = PurePosixPath(path)
                i = 0
                while path in heads or path in self.catalog["folders"]:
                    i += 1
                    path = str(name.with_name(f"{name.stem} (restored {i}){name.suffix}"))
                self._available(path)
                return self.append(r | {"path": path})["path"]
            if heads.get(path) != r:
                raise ValueError("Select the latest version.")
            if action == "trash":
                self.append(dict(path=path, deleted=True))
            elif action == "star":
                stars = sorted(set(self.catalog["stars"]) ^ {path})
                events = self.catalog.get("star_events", {})
                counter = events.get(path, [0])[0] + 1
                event = [counter, uid(), path in stars]
                self.commit(self.catalog | {"stars": stars, "star_events": events | {path: event}})
            else:
                raise ValueError("Unknown file action.")
            return path

    def sync(self, source, alias):
        """One-way import. Never follow links or propagate deletion."""
        base = Path(source).resolve(strict=True)
        safe(alias)
        if (
            not base.is_dir()
            or base.is_relative_to(self.root.parent)
            or self.root.parent.is_relative_to(base)
        ):
            raise ValueError("Choose a folder separate from vault storage.")
        count = 0
        sources = self.settings.get("sources", {})
        baseline = sources.get(alias, {})
        observed = {}
        for directory, dirs, files in os.walk(base):
            here = Path(directory)
            dirs[:] = [d for d in dirs if (here / d).resolve() == here / d and not d.startswith(".")]
            for name in files:
                file = here / name
                if name.startswith(".") or file.resolve() != file or not file.is_file():
                    continue
                path = alias + "/" + file.relative_to(base).as_posix()
                old = self.current().get(path)
                before = file.stat()
                blocks = []
                with file.open("rb") as src:
                    while part := src.read(BLOCK):
                        sha = digest(part)
                        self.stage(part, sha)
                        blocks.append(sha)
                after = file.stat()
                if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                    continue
                # Compare to the last local source, not a version edited on the phone.
                observed[path] = digest(encode(blocks))
                if baseline.get(path) != observed[path] and (not old or old["blocks"] != blocks):
                    self.finish(path, blocks, before.st_size, old and old["id"])
                    count += 1
        if baseline != observed:
            self.configure(sources=sources | {alias: observed})
        return count
