<h1 align="center"><img src="docs/masthead.svg" width="100%" alt="Ternvault"></h1>

<p align="center"><strong>One encrypted file library on your laptop and Android phone.</strong><br>
Work offline. Sync through Telegram Saved Messages. Recover earlier versions.</p>

<p align="center">
  <a href="https://github.com/chittranshsharma/TernVault/actions/workflows/checks.yml"><img src="https://github.com/chittranshsharma/TernVault/actions/workflows/checks.yml/badge.svg?branch=main" alt="Build and test status"></a>
  <img src="https://img.shields.io/badge/Python-3.11%20to%203.13-2057cf?style=flat" alt="Python 3.11 to 3.13">
  <img src="https://img.shields.io/badge/Android-11%2B-167667?style=flat" alt="Android 11 and newer">
  <img src="https://img.shields.io/badge/v0.2.0-preview-112d53?style=flat" alt="Preview version 0.2.0">
</p>

<p align="center">
  <a href="https://github.com/chittranshsharma/TernVault/releases/download/v0.2.0/Ternvault.exe"><img alt="Download Windows EXE" src="https://img.shields.io/badge/Download%20Windows-EXE-2057cf?style=for-the-badge&amp;labelColor=112d53"></a>
  <a href="https://github.com/chittranshsharma/TernVault/releases/download/v0.2.0/Ternvault-Android.apk"><img alt="Download Android APK" src="https://img.shields.io/badge/Download%20Android-APK-167667?style=for-the-badge&amp;labelColor=112d53"></a>
  <a href="https://github.com/chittranshsharma/TernVault/releases/download/v0.2.0/Ternvault-Demo.exe"><img alt="Try the offline Windows demo EXE" src="https://img.shields.io/badge/Windows%20demo-EXE-496682?style=for-the-badge&amp;labelColor=112d53"></a>
</p>

<p align="center">
  <a href="https://github.com/chittranshsharma/TernVault/releases/tag/v0.2.0">Preview release notes</a> ·
  <a href="https://github.com/chittranshsharma/TernVault/releases/download/v0.2.0/SHA256SUMS.txt">SHA-256 checksums</a><br>
  <sub>Windows EXEs are unsigned. The APK uses a development certificate and requires 64-bit Android 11 or newer.</sub>
</p>

<p align="center">
  <a href="#try-the-demo">Try the demo</a> ·
  <a href="#use-the-same-vault-on-two-devices">Connect devices</a> ·
  <a href="docs/architecture.md">Architecture</a> ·
  <a href="docs/benchmark.md">Benchmark</a> ·
  <a href="SECURITY.md">Security</a>
</p>

![Desktop demo with coastal artwork, a searchable file list and storage usage](docs/library.png)

Add a file on your phone while your laptop is off. When you next unlock the desktop vault, Ternvault fetches the encrypted blocks, verifies them and adds the file to your library. If you edited the same path on both devices while offline, you can recover either version.

Each device keeps a complete encrypted copy. You can use Ternvault locally or connect your own Telegram account for sync. There’s no Ternvault server to deploy.

> [!IMPORTANT]
> **Development build.** The automated suite uses simulated Telegram storage. Live account sync still needs validation. Start with disposable files and keep independent backups.

## Try the demo

**Windows** · Download **Windows demo** above and open `Ternvault-Demo.exe`. Keep the filename intact because it selects demo mode. The regular Windows download creates a persistent vault.

**Android** · Install the APK and tap **Explore a sample vault**. You can try both demos without Python or Telegram.

### Run from source

Clone the repository with Python 3.11–3.13 installed. Once dependencies are installed, the sample vault runs offline without an account.

```sh
git clone https://github.com/chittranshsharma/TernVault.git
cd TernVault
```

**Windows · PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m ternvault.main --demo
```

<details>
<summary><strong>Linux and macOS</strong></summary>

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m ternvault.main --demo
```

</details>

### Three things to try in two minutes

| Open | Try | What to look for |
| --- | --- | --- |
| **Duplicates** | Compare the two copies of Project notes. | The files share blocks. The sidebar shows how much space they reuse. |
| **Recovery** | Restore the earlier draft of Project notes. | The current draft stays in place and the older one gets a new name. |
| **My files** | Open `Highlands.svg` and select **Verify**. | Ternvault authenticates each block and checks the whole file’s digest. |

**Quit demo** discards the temporary vault. To keep your files, run the same launch command without `--demo`.

## Android

<p align="center">
  <img src="docs/android.png" width="32%" alt="Android sample vault with search, starred files and history">
  &nbsp;&nbsp;&nbsp;
  <img src="docs/android-dark.png" width="32%" alt="Field notes preview in dark mode with enlarged text">
</p>

The [standalone Android app](android/README.md) runs on 64-bit Android 11 and newer. Choose **Explore a sample vault** to open a desktop-encrypted fixture on the phone. Try starring a file, moving it to **History** and restoring it.

For personal files, use the system picker to import a document. Open a version in another app with a read-only grant, or save a plaintext copy to a destination you choose. Normal sync needs no manual exports.

## Inside the vault

| Design decision | Why it matters |
| --- | --- |
| [4 MiB content-addressed blocks](ternvault/store.py) | Two versions can share unchanged blocks. A retry can skip blocks the remote already has. |
| [Authenticated encryption](SECURITY.md) | The vault passphrase feeds scrypt. AES-256-GCM protects file blocks, filenames, history and local settings. |
| [Immutable version history](ternvault/sync.py) | Logical clocks and a deterministic tie-breaker give both devices the same current version while retaining competing edits. |
| [Publish the catalog last](ternvault/replica.py) | An interrupted upload can leave reusable blocks without advertising an incomplete snapshot. |
| [HTTP range reads](ternvault/service.py) | Seeking in a video decrypts just the blocks covering the requested byte range. |
| [Shared Android engine](ternvault/mobile.py) | A native Java interface calls the same Python storage and sync code as the desktop app through Chaquopy. |

### What happens when a backup breaks halfway through?

The [reproducible benchmark](docs/benchmark.md) creates two 32 MiB files that share seven of eight blocks. It interrupts the transfer after the remote acknowledges four blocks, then retries and verifies the restored files.

| Logical data | Unique payload | Previously confirmed blocks resent | Restore result |
| ---: | ---: | ---: | ---: |
| 64 MiB | 36 MiB | 0 | 2 of 2 files verified |

That’s **43.75% less payload** for this specific workload. The measurement excludes metadata, encryption overhead and network traffic. Files with no shared blocks get no deduplication savings.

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

<details>
<summary><strong>Desktop controls, storage locations and file manager access</strong></summary>

### Desktop controls and storage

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

</details>

## Build and verify

From the activated development environment, run the same checks used for the storage and sync engine.

```console
python -m pytest -q
ruff check ternvault tests scripts android/sample.py
python scripts/benchmark.py
```

To build both Windows launchers, run `.\scripts\build-windows.ps1 -Python .\.venv\Scripts\python.exe` in PowerShell 7. The two filenames select persistent or demo mode. The launchers are unsigned and use the system browser on localhost.

For Android, follow the [APK build instructions](android/README.md#build-on-windows). The [sync tests](tests/test_sync.py) cover both device setup orders, concurrent edits, interrupted downloads, corrupted blocks and watched-folder changes.

## Limits worth knowing

- Android sync runs while the app is open and unlocked. Both devices need space for all retained versions.
- Telegram can observe document sizes, timing and message counts. Deleting the documents in Saved Messages can break recovery.
- The project has not had an independent security audit. Physical biometric enrollment and OS-level drive mounting still need validation. See the [security model](SECURITY.md) and [engineering tradeoffs](docs/architecture.md#tradeoffs).

## Credits

The application uses [Telethon](https://docs.telethon.dev/), [cryptography](https://cryptography.io/), [aiohttp](https://docs.aiohttp.org/) and [filelock](https://py-filelock.readthedocs.io/). Bundled typography and icons include [Manrope](licenses/Manrope.txt) and [Lucide](licenses/Lucide.txt). Demo artwork and the sample audio are original fixtures. Ternvault is independent of Telegram.
