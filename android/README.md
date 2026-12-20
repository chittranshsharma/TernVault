# Ternvault for Android

The companion reads a selected .tern package without connecting to a server. It supports Android 11 and newer. Its manifest requests biometric access and no network or broad storage permission.

## Try it

1. Tap **Try the offline sample**, then **Unlock**. The fixture passphrase is shown on screen and prefilled. The desktop exporter generated this file at build time.
2. To try your own file, open it on the desktop and select **Send to Android**. Choose a transfer passphrase separate from your vault passphrase. Move the resulting .tern file to the phone through a channel you trust.
3. Tap **Choose a .tern file** and unlock it. Text and image previews have size limits. **Save decrypted copy** uses the system document picker and writes plaintext outside the app.
4. On a compatible enrolled device, choose **Enable biometrics for this file**. This replaces any prior shortcut. Reopen the same file and choose **Use biometrics**. Keep the passphrase in case the device key becomes unavailable.

## Build a test APK

Use PowerShell 7 with JDK 21 on PATH, Android SDK Platform 35 and Build Tools 35.0.0. Set ANDROID_HOME if the SDK is outside the standard Windows location. From the project root, after installing the Python package, run the following.

```powershell
.\android\build.ps1 -Python .\.venv\Scripts\python.exe
```

The script compiles Android resources and Java, runs D8, aligns the APK, signs it with a local debug key and verifies the signature. The output is `android/build/Ternvault-Android.apk`. Never publish the debug key or reuse it to sign production releases.

The Python-to-Java fixture was opened on an Android 14 emulator in light and dark mode. Strong biometric enrollment and physical-device testing are still pending.
