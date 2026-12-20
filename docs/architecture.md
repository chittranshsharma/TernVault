# How Ternvault works

A local vault is the primary copy. A backup is a point-in-time replica. An Android export is a third, smaller artifact with a different passphrase. The desktop app can operate without a network connection until the user requests a backup.

```mermaid
flowchart LR
  B[Browser] -->|Plan and upload missing blocks| A[Loopback service]
  W[Watched directory] -->|One-way import| V
  D[WebDAV client] -->|Optional temporary URL| A
  A --> V[Vault]
  V --> I[Encrypted file history]
  V --> O[Encrypted block store]
  V -->|Explicit backup| T[Telegram Saved Messages]
  T -->|Verify before publish| R[New profile]
  V -->|One selected file| P[Portable .tern file]
  P --> M[Android viewer]
```

## Write path

1. The browser hashes 4 MiB slices and asks which are missing. The server derives an opaque object name for each digest, scoped to this vault. A repeated slice, even in a different file, only needs to be stored once.
2. Each newly received block is checked, encrypted with a fresh nonce and written through a temporary file in the destination directory. The writer flushes and syncs the temporary file before replacing the destination.
3. The commit step opens each referenced block in order, verifies its length and digest, and computes the full file hash. The previous head must match the client's expected version. An unchanged file returns its existing record.
4. A complete encrypted catalog replaces the previous catalog. Readers see the previous version until that replacement succeeds. A crash can leave unreferenced blocks, which can be reused by future imports. This version has no automatic pruning.

A rename through WebDAV writes a removal record and the new file entry in the same catalog replacement. Restoring a historical row verifies its contents and creates a new head. A conflicting file receives a numbered suffix. Folder watches skip dot-prefixed entries and resolved links. They check the file size and modification time around each read. A changed source is retried on the next scan.

## Read path

HTTP byte ranges map to block indices. Only intersecting blocks are decrypted. A block must authenticate before its bytes are yielded. A whole-file verification is a separate operation because seeking may touch only one block. The local service serializes mutations. A single-writer lock prevents two app processes from opening the same home for writing.

## Replication and recovery

A snapshot captures the current encrypted catalog. Each connected account has a separate login stored in the encrypted device settings. The adapter scans that account's Saved Messages for matching object labels, uploads absent objects, then publishes the encrypted snapshot last. The next attempt repeats the inventory before sending any blocks. The receipt records what the adapter confirmed. A remote listing alone does not prove remote content integrity.

Restore downloads into a fresh temporary directory beside the destination. It authenticates the snapshot, checks every referenced block and verifies the reconstructed files before renaming that directory. A failure leaves any existing vault untouched. Device settings and sessions are excluded.

## File manager access

In Settings, enable File manager access and copy the private URL. Point a WebDAV client at that exact address. It becomes invalid when disabled or locked. The service implements OPTIONS, PROPFIND, file GET and HEAD, PUT with a known length, MKCOL, file DELETE into Recovery and non-overwriting file MOVE. Directory moves, locking, recursive deletion and writes with no content length are unsupported.

For an optional Windows drive with rclone and WinFsp already installed, paste the temporary address when prompted. Keep the PowerShell window open and use Ctrl+C to unmount.

```powershell
$env:RCLONE_WEBDAV_URL = Read-Host "Temporary WebDAV address"
try {
  rclone mount :webdav: T: --webdav-vendor other --vfs-cache-mode off --dir-cache-time 10s
} finally {
  Remove-Item Env:RCLONE_WEBDAV_URL
}
```

Use an unused drive letter. The address grants read and write access to the unlocked vault. Avoid sharing it or putting it in scripts. The endpoint is covered by HTTP tests. OS mounting and compatibility with individual clients require separate testing.

## Tradeoffs

- The full catalog is loaded in memory and rewritten at commit time. The cost grows with retained versions. A paged encrypted index is a future scalability improvement.
- The desktop keeps all local blocks. Backups do not free local disk space. A full local verify and a separate restore drill are both useful.
- Fixed block boundaries are simple to resume and seek. Inserting a byte near the start can change every subsequent block.
- Folder sync scans contents every minute. A large tree can delay interactive requests. Deleting a still-watched file from the vault can cause it to reappear on the next scan.
- Replication is manual and one-way. Separate computers can diverge. Restore to a new profile to inspect a backup safely.
- Android exports are single-file packages capped at 32 MiB. Authenticated decryption requires memory proportional to the exported file.
