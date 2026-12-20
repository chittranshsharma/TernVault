"""Deterministic, synthetic block-reuse and interrupted-backup benchmark."""

import asyncio
import io
import json
import tempfile
from pathlib import Path
from time import perf_counter

from ternvault.replica import recover, replicate
from ternvault.store import BLOCK, Vault


class SimulatedNetwork:
    def __init__(self):
        self.files = {}
        self.offline_after = 4

    async def put(self, tag, name, raw):
        if len(self.files) == self.offline_after:
            raise ConnectionError("deliberate interruption")
        if (tag, name) in self.files:
            raise AssertionError("retried a confirmed block")
        self.files[tag, name] = raw

    async def scan(self):
        return set(self.files)

    async def get(self, tag, name):
        return self.files[tag, name]


async def benchmark(root):
    password = "synthetic test fixture"
    vault = Vault.create(root / "local", password)
    first = b"".join(bytes([i]) * BLOCK for i in range(8))
    changed = b"X" * BLOCK + first[BLOCK:]
    start = perf_counter()
    vault.ingest("original.bin", io.BytesIO(first), len(first))
    vault.ingest("edited.bin", io.BytesIO(changed), len(changed))
    imported = perf_counter()
    summary = vault.present()
    remote = SimulatedNetwork()

    def progress(_done, _total):
        pass

    try:
        await replicate(vault, remote, progress)
    except ConnectionError:
        pass
    confirmed = len(remote.files)
    remote.offline_after = -1
    receipt = await replicate(vault, remote, progress)
    start_restore = perf_counter()
    await recover(root / "fresh", password, remote, receipt["tag"], receipt["snapshot"])
    restored = Vault.open(root / "fresh", password)
    end = perf_counter()
    assert restored.current() == vault.current()
    assert confirmed == 4 and receipt["uploaded"] == 5
    assert summary["logical"] == 16 * BLOCK and summary["unique"] == 9 * BLOCK
    print(
        json.dumps(
            {
                "workload": "two 32 MiB synthetic files, one differing 4 MiB block",
                "logical_bytes": summary["logical"],
                "unique_plaintext_bytes": summary["unique"],
                "payload_reduction_percent": 100 * (1 - summary["unique"] / summary["logical"]),
                "confirmed_before_interruption": confirmed,
                "additional_blocks_on_resume": receipt["uploaded"],
                "confirmed_blocks_resent": 0,
                "restored_files_verified": len(restored.current()),
                "local_import_seconds": round(imported - start, 3),
                "in_memory_remote_restore_and_open_seconds": round(end - start_restore, 3),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        asyncio.run(benchmark(Path(folder)))
