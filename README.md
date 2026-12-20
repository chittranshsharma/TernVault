# Ternvault

**An encrypted personal file library with resumable Telegram backups and an offline Android viewer.** Browse, stream and recover files locally. Choose when to send an encrypted snapshot to one or more Telegram accounts.

![Ternvault desktop demo showing three original coastal prints, a searchable file list and storage usage](docs/library.png)

[Architecture and failure modes](docs/architecture.md) · [Reproduce the benchmark](docs/benchmark.md) · [Security model](SECURITY.md) · [Android viewer](android/README.md)

## Run the offline demo

Use Python 3.11–3.13. From the repository root on Windows, run the following in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m ternvault.main --demo
```

On Linux or macOS, replace `.venv\Scripts\python.exe` with `.venv/bin/python`. The service opens a local browser window. No cloud account is needed. Use **Quit demo** to discard the temporary directory.

### A two-minute walkthrough

1. Open **Highlands.svg** and select **Verify**. The app authenticates each encrypted block and checks the full file digest.
2. Open **Duplicates**. The copies of Project notes share their data blocks. The sidebar reports logical bytes and bytes reused for current files.
3. In **Recovery**, restore an older draft of Project notes. When the original name is occupied, the new copy gets a separate name.
4. Upload a small disposable video, select it and seek. The media route returns only the requested byte range. The browser determines which codecs play.
5. Select **Send to Android** on a text file. Choose a separate transfer passphrase, move the resulting `.tern` file to the phone and open it in the companion.

## Use a persistent vault

Run `python -m ternvault.main` from the installed environment. The `ternvault` command is equivalent. Choose a profile name and a long, unique passphrase. Keep it in a password manager. There is no reset or recovery service.

| Task | How it works |
| --- | --- |
| Find a file | Search by path with Ctrl+K, star important files or filter by media type. |
| Resume an import | Pause in Transfers. After a restart, reselect the original file. Ternvault checks block hashes and requests only missing blocks. |
| Keep previous versions | Confirm a replacement or move a file to Recovery. Old versions retain their encrypted blocks. |
| Watch a folder | Under Folder sync, provide an absolute source directory and a fresh destination name. Changes flow into the unlocked vault every minute. Local deletions do not propagate. |
| Check integrity | In Settings, run Check vault to read every retained version. Keep an independent copy of irreplaceable files. |
| Use a device credential | Under Settings, choose Set up. Requires a browser and platform authenticator with WebAuthn PRF and user verification. Your device controls whether it offers a PIN or biometrics. |
| Connect a file manager | Enable temporary WebDAV access in Settings, then copy the private loopback URL into a compatible client. Locking revokes it. See [client limits](docs/architecture.md#file-manager-access). |
| Switch profiles | Lock, then choose another vault or create one. The idle timer locks after 15 minutes except during an active backup. |

Vault data defaults to `%LOCALAPPDATA%\Ternvault` on Windows and `~/.local/share/Ternvault` elsewhere. Use `--home PATH` for another directory. Closing a browser tab leaves the service running. Launch again to reopen it. **Settings → Quit** stops the service.

## Optional Telegram backups

Connect your own Telegram account under **Settings → Telegram backups**. Use an API ID and hash from [Telegram's developer portal](https://my.telegram.org), then enter the login code and two-step password if prompted. Each account has an independent session and backup history.

**Back up** sends encrypted blocks and an encrypted snapshot to that account’s Saved Messages. It includes Recovery history. Keep those messages. A failed transfer can resume by selecting Back up again. Local imports and watched folders do not automatically send anything to Telegram.

To restore on a new computer, quit the app and use a terminal in the installed environment.

```console
ternvault --restore Recovered
```

Sign into the account that holds the backup, select a snapshot by date and vault identifier, then enter the original vault passphrase. The restore verifies all files before publishing a new profile. Reconnect your accounts and folder watches locally.

## Android

<img src="docs/android.png" width="225" alt="Android viewer in light mode"> <img src="docs/android-dark.png" width="225" alt="Android viewer in dark mode with enlarged text">

The [native Android companion](android/README.md) opens one encrypted export up to 32 MiB at a time, previews text and common images, and saves a decrypted copy on request. It has no network permission. The built-in sample is produced by the Python exporter.

## Development

```console
python -m pytest -q
ruff check ternvault tests scripts android/sample.py
python scripts/benchmark.py
```

The synthetic benchmark stores **64 MiB of logical data in 36 MiB of unique payload** when two files share seven of eight blocks. A forced disconnect after four confirmed blocks leaves five blocks to send. [Method and limits](docs/benchmark.md)

To build both Windows launchers, run `.\scripts\build-windows.ps1 -Python .\.venv\Scripts\python.exe` in PowerShell 7. The two filenames select persistent or demo mode. The launchers are unsigned and use the system browser on localhost.

## Status and boundaries

This is a development build. The Windows workflow, automated tests and Android 14 emulator sample were exercised locally. The Telegram recovery test uses simulated storage. Live Telegram transfers, physical biometric enrollment and mounting through an OS driver still need validation. File history is retained indefinitely and full encrypted copies occupy local disk space. Read [SECURITY.md](SECURITY.md) before relying on it.

The application uses [Telethon](https://docs.telethon.dev/), [cryptography](https://cryptography.io/), [aiohttp](https://docs.aiohttp.org/) and [filelock](https://py-filelock.readthedocs.io/). Bundled typography and icons include [Manrope](licenses/Manrope.txt) and [Lucide](licenses/Lucide.txt). Demo artwork and the sample audio are original fixtures. Ternvault is independent of Telegram.
