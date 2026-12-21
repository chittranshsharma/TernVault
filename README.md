# Ternvault

**An encrypted file library for Android and desktop with automatic two-way Telegram sync.** Create a vault on either device, add files and keep working offline. Each device talks directly to Telegram Saved Messages. Your laptop can be off while you use your phone.

![Ternvault desktop demo showing three original coastal prints, a searchable file list and storage usage](docs/library.png)

[Architecture and failure modes](docs/architecture.md) · [Reproduce the benchmark](docs/benchmark.md) · [Security model](SECURITY.md) · [Android app](android/README.md)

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
5. On Android, tap **Explore a sample vault**. Open Field notes, star or remove a file, then find it in **Starred** or **History**. This uses the desktop encryption format with synthetic data.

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
| Switch profiles | Lock, then choose another vault or create one. The idle timer locks after 15 minutes and interrupts transfers. |

Vault data defaults to `%LOCALAPPDATA%\Ternvault` on Windows and `~/.local/share/Ternvault` elsewhere. Use `--home PATH` for another directory. Closing a browser tab leaves the service running. Launch again to reopen it. **Settings → Quit** stops the service.

## Use the same vault on two devices

1. Get your own API ID and hash through [Telegram API development tools](https://core.telegram.org/api/obtaining_api_id). Enter these credentials locally on each device, followed by your phone number, Telegram login code and two-step password if prompted. Keep credentials and codes private.
2. **Start on desktop** by unlocking a personal vault and choosing **Settings → Telegram sync → Connect**. For an account connected in a previous version, choose **Enable sync**. Alternatively, start on Android with **Sign in with Telegram → Create a synced vault**, or connect a local vault using **Sync**.
3. Wait for the first sync to finish. Find the vault ID in **Settings** on desktop or **Sync** on Android.
4. **On the second device**, use **Sign in with Telegram** on Android or **Open from Telegram** on the desktop lock screen. Sign into the same account, select the matching ID, choose a local name and enter the original vault passphrase. Creating another vault with the same name would give it a different ID.
5. Try adding a small file to either vault. An unlocked app checks for changes about once per minute and after local edits. Keep Android open during sync. Offline changes resume when you reconnect and unlock. Neither device has to be online at the same time as the other.

Sync covers files added to Ternvault, version history, removals, folders and stars. Each device needs space for a complete encrypted copy, including historical blocks. Android reads only files you select. Desktop watched folders can supply files automatically. Local settings, Telegram sessions and device shortcuts stay on their device.

Keep the Ternvault documents in Saved Messages. **Pause sync** stops automatic transfers on that device. One Telegram account per vault can be active for sync. Other desktop accounts remain available for manual backups. Keep an independent backup of important data.

### Restore a specific snapshot

To inspect a historical snapshot in a separate local profile, quit the app and run the following command.

```console
ternvault --restore Recovered
```

Sign into the account that holds the backup, select a snapshot by date and vault identifier, then enter the original vault passphrase. The restore verifies all files before publishing a new profile. Reconnect your accounts and folder watches locally.

## Android

<img src="docs/android.png" width="225" alt="Android vault in light mode"> <img src="docs/android-dark.png" width="225" alt="Android vault in dark mode with enlarged text">

The [Android app](android/README.md) supports 64-bit Android 11 and newer. Search file paths, preview text, open a document in a chosen app, add versions, star files and recover earlier copies. The optional **Offline copy** tool still handles single-file `.tern` packages up to 32 MiB. Synced files use the vault’s block format.

## Development

```console
python -m pytest -q
ruff check ternvault tests scripts android/sample.py
python scripts/benchmark.py
```

The synthetic benchmark stores **64 MiB of logical data in 36 MiB of unique payload** when two files share seven of eight blocks. A forced disconnect after four confirmed blocks leaves five blocks to send. [Method and limits](docs/benchmark.md)

To build both Windows launchers, run `.\scripts\build-windows.ps1 -Python .\.venv\Scripts\python.exe` in PowerShell 7. The two filenames select persistent or demo mode. The launchers are unsigned and use the system browser on localhost.

## Status and boundaries

This is a development build. The Windows workflow, automated tests and Android 14 emulator sample were exercised locally. Automated sign-in, sync, conflict and recovery tests use simulated Telegram storage. Live Telegram transfers, physical biometric enrollment and mounting through an OS driver still need validation. File history is retained indefinitely and full encrypted copies occupy local disk space. Read [SECURITY.md](SECURITY.md) before relying on it.

The application uses [Telethon](https://docs.telethon.dev/), [cryptography](https://cryptography.io/), [aiohttp](https://docs.aiohttp.org/) and [filelock](https://py-filelock.readthedocs.io/). Bundled typography and icons include [Manrope](licenses/Manrope.txt) and [Lucide](licenses/Lucide.txt). Demo artwork and the sample audio are original fixtures. Ternvault is independent of Telegram.
