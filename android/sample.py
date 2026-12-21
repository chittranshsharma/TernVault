"""Produce the portable interoperability fixture with the desktop writer."""

import io
import sys
import tempfile
from pathlib import Path

from ternvault.portable import package
from ternvault.store import Vault

with tempfile.TemporaryDirectory() as work:
    v = Vault.create(Path(work) / "sample", "demo-only-profile")
    text = b"Field notes\n\nWest pier, 06:15. The tide turned just before sunrise. Three terns flew low over the inlet.\n\nThis sample was encrypted by the desktop app and verified on your phone."
    r = v.ingest("Field notes.txt", io.BytesIO(text), len(text))
    Path(sys.argv[1]).write_bytes(package(v, r, "coastal-demo-2026"))
    assets = Path(sys.argv[1]).parent
    (assets / "example.index").write_bytes((v.root / "library.tv").read_bytes())
    (assets / "example.block").write_bytes(v.location(r["blocks"][0]).read_bytes())
