# Security model and limitations

Ternvault is an experimental personal archive. It has not received an independent security audit. Keep separate backups and use disposable files when evaluating it.

## Protected data

- A vault has a random 16-byte salt. Both devices use scrypt with N = 65,536, r = 8 and p = 1 to derive two 32-byte keys from the passphrase. AES-256-GCM protects file blocks, the complete catalog and device settings. Encryption uses fresh random 12-byte nonces. The header and a purpose label or content digest bind the encrypted object to its use.
- Block identifiers are HMAC-SHA-256 values over plaintext digests. Equal blocks share a stored object inside one vault. Equality and approximate sizes within a vault can be inferred. Names, version records and whole-file hashes live inside the encrypted catalog.
- Telegram credentials and session strings are stored in the encrypted device settings. Snapshots exclude those settings. Telegram can observe account identifiers, timings, object labels, sizes and message counts. The user must trust Telegram to keep messages available. Removing an account locally does not revoke a Telegram login. Revoke unwanted sessions through Telegram Devices.
- The desktop device shortcut uses a platform WebAuthn credential with user verification and PRF support. The browser wraps the vault passphrase with AES-GCM using the PRF output. The encrypted shortcut, credential identifier and PRF input live in the profile directory. Disabling the shortcut deletes that local wrapper. Manage the corresponding passkey separately in your device settings.
- A linked vault automatically uploads its encrypted content and history, including imported files from watched folders. Telegram sign-in authorizes an account session with broader access than a single vault. Keep each local vault private and use a unique passphrase. Ternvault uses Saved Messages for storage. The vault key comes from your passphrase, so account access alone cannot unlock an archive.
- Android stores full vaults under private app storage and uses the platform AES-GCM provider. The file picker selects individual inputs. Opening a version in another app gives that app read access to its plaintext. A recipient may keep a copy. Saving a copy also creates plaintext outside the vault. The vault locks when the app stops, with a five-minute grace period for the file picker, external viewer or sign-in.
- Optional offline exports start with the six ASCII bytes TERN01, a 16-byte salt and a 12-byte nonce. PBKDF2-HMAC-SHA-256 uses 600,000 iterations to derive a 32-byte key. AES-GCM authenticates the version and salt and encrypts a UTF-8 basename, a zero separator and the file bytes. The optional shortcut uses an Android Keystore key that requires strong biometric authentication for each use.

## Trust boundaries

- Use a trusted device and browser. An unlocked session can read or export files. Malicious local programs, browser extensions, an administrator, memory inspection and compromised OS credentials are outside the threat model.
- The HTTP service listens on loopback. The private launch address and any temporary WebDAV address are bearer capabilities. Keep URLs, logs, clipboard contents and the runtime directory private. Browser history and downloaded files may survive locking.
- The launcher stores the active URL in the application home so reopening the launcher can find a running instance. Store that home on a private local filesystem. Profile names, block counts, encrypted sizes, filesystem timestamps and the existence of a shortcut are visible locally.
- Encryption does not prevent rollback, deliberate deletion, loss of a passphrase, interruption of service or disclosure through exported plaintext. Backups retain historical versions. There is no automatic purge or secure erasure guarantee.
- A corrupted block should fail authentication on read. Run **Check vault** before important backups and periodically test restoring into a fresh profile. Do not modify the storage directory or Telegram backup messages manually.

## Reporting

Keep reports private if they involve sensitive data. Never attach vault contents, account credentials, session strings, private URLs, signing keys or passphrases. Provide a minimal reproduction made with synthetic files.
