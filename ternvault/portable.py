"""Passphrase-protected single-document exchange with the Android viewer."""

import hashlib
import os
from pathlib import PurePosixPath

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

LIMIT = 32 * 1024 * 1024


def package(vault, record, password):
    if len(password) < 12:
        raise ValueError("Choose a separate transfer passphrase of at least 12 characters.")
    if record["size"] > LIMIT:
        raise ValueError("Portable files are limited to 32 MiB.")
    vault.verify(record)
    header = b"TERN01" + os.urandom(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode(), header[6:], 600000, 32)
    nonce = os.urandom(12)
    name = PurePosixPath(record["path"]).name.encode()
    data = name + b"\0" + b"".join(vault.pieces(record))
    return header + nonce + AESGCM(key).encrypt(nonce, data, header)
