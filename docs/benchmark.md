# Block reuse and interrupted backup

Run `python scripts/benchmark.py` after installing the project. The script builds temporary vaults, uses a deterministic in-memory remote and removes the test data on exit. The payloads are synthetic. No Telegram traffic, compression or wall-clock performance target is involved.

## Workload

Create two 32 MiB files. Each consists of eight 4 MiB blocks. Seven blocks are identical at the same offsets. Introduce a connection failure immediately after four unique objects have been committed remotely. Retry, reconstruct the snapshot in a separate profile and verify the result.

| Measurement | Local run on Windows, Python 3.13 |
| --- | ---: |
| Logical payload | 64 MiB |
| Distinct plaintext blocks | 9 |
| Unique payload | 36 MiB |
| Payload reduction | 43.75% |
| Blocks acknowledged before interruption | 4 |
| Additional blocks sent on retry | 5 |
| Previously confirmed blocks sent again | 0 |
| Verified restored files | 2 |

The reduction is calculated as `(64 − 36) / 64`. It excludes authentication tags, nonces, metadata, filesystem allocation and protocol overhead. Files with no shared blocks will see no deduplication savings. The retry result assumes confirmed messages appear in the remote inventory.

The test raises an exception if any acknowledged block is uploaded a second time. It also checks exact byte counts, the expected number of retries and catalog equality. Import and restore timings are printed for local profiling. They should not be interpreted as network throughput.

See [the test suite](../tests/test_storage.py) for additional checks including a deliberately corrupted backup that must never appear as a restored profile.
