param([string]$Sdk = $env:ANDROID_HOME, [string]$Python = "python", [string]$Out = "$PSScriptRoot/build")
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
if (!$Sdk) { $Sdk = "$env:LOCALAPPDATA/Android/Sdk" }
$tools = "$Sdk/build-tools/35.0.0"
$platform = "$Sdk/platforms/android-35/android.jar"
Set-Location "$PSScriptRoot/.."
$Out = [System.IO.Path]::GetFullPath($Out)
New-Item -ItemType Directory -Force "$Out/classes","$Out/assets","$Out/dex","$Out/generated" | Out-Null
& $Python android/sample.py "$Out/assets/example.tern"
& "$tools/aapt2.exe" compile --dir android/res -o "$Out/resources.zip"
& "$tools/aapt2.exe" link -I $platform --manifest android/AndroidManifest.xml --java "$Out/generated" -A "$Out/assets" -o "$Out/shell.apk" "$Out/resources.zip"
& javac --release 11 -encoding UTF-8 -classpath $platform -d "$Out/classes" "$Out/generated/app/ternvault/viewer/R.java" android/src/Viewer.java
& jar --create --file "$Out/classes.jar" -C "$Out/classes" .
& "$tools/d8.bat" --min-api 30 --lib $platform --output "$Out/dex" "$Out/classes.jar"
& jar --update --file "$Out/shell.apk" -C "$Out/dex" classes.dex
& "$tools/zipalign.exe" -f 4 "$Out/shell.apk" "$Out/aligned.apk"
if (!(Test-Path "$Out/debug.jks")) {
  & keytool -genkeypair -alias localtest -keyalg RSA -keysize 2048 -keystore "$Out/debug.jks" -storepass android -keypass android -validity 3650 -dname "CN=Ternvault Debug"
}
& "$tools/apksigner.bat" sign --ks "$Out/debug.jks" --ks-pass pass:android --out "$Out/Ternvault-Android.apk" "$Out/aligned.apk"
& "$tools/apksigner.bat" verify --verbose "$Out/Ternvault-Android.apk"
