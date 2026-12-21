# Ternvault on Android

Use the phone independently, including when the laptop is turned off. The app needs Android 11 or newer on arm64-v8a or x86_64. It uses the Android system picker and needs no broad storage permission.

## Try it

- **Explore a sample vault** opens desktop-generated encrypted test data. Search, star, move to history, restore and preview files without signing in.
- **Create a vault** creates a local encrypted profile. Choose **Sync → Connect Telegram** to enable sync later.
- **Sign in with Telegram** discovers existing vault IDs or starts a synced vault. Use the same Telegram account on both devices and the original vault passphrase. [Setup guide](../README.md#use-the-same-vault-on-two-devices)
- **Add file** imports a file into the vault. Set a path such as `Trips/Tickets.pdf`. Reuse the path to add a version. **Open with another app** gives a viewer read access. **Save a copy** writes plaintext to a destination you choose.
- **Open a .tern file** keeps access to older portable packages and the biometric shortcut for those files. This separate mode has a 32 MiB file limit and a transfer passphrase.

Keep the app open and unlocked for automatic sync. Allow enough space for all encrypted blocks, including previous versions. The app locks when it goes into the background, with a five-minute allowance for switching to Telegram during sign-in, the system picker or an external viewer. After uninstalling, unsynced local data may be lost.

## Build on Windows

Use PowerShell 7, Python 3.13, JDK 21, Gradle 8.11.1, Android SDK platform 35 and build tools 35.0.0. Set `ANDROID_HOME` and `JAVA_HOME` and put Gradle on PATH. Run from the repository root.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\android\build.ps1 -Python .\.venv\Scripts\python.exe
```

The script generates offline fixtures, builds the pure Python pyaes wheel, runs Gradle and verifies the APK signature. The default output is `android/build/Ternvault-Android.apk`. Preserve the local development key in the output directory for upgrades. Use a separate private release signing process before public distribution. Development keys and credentials stay out of Git.

## Implementation

Java handles navigation, file selection and read-only grants. [Chaquopy](https://chaquo.com/chaquopy/doc/current/android.html) embeds Python 3.13. The shared Python engine uses Telethon for account login and Saved Messages. Android uses the platform AES-GCM provider and Python's scrypt implementation to read the desktop vault format.

The sample and tests use synthetic data. Verify Telegram login and recovery with disposable files before entrusting the app with important data.
