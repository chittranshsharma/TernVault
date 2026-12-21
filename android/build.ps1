param([string]$Sdk = $env:ANDROID_HOME, [string]$Python = "python", [string]$Out = "$PSScriptRoot/build")
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
if (!$Sdk) { $Sdk = "$env:LOCALAPPDATA/Android/Sdk" }
$env:ANDROID_HOME = $Sdk
$Out = [System.IO.Path]::GetFullPath($Out)
$Python = (Get-Command $Python).Source
$gradle = (Get-Command gradle.bat -ErrorAction SilentlyContinue).Source
if (!$gradle) {
  $gradle = (Get-ChildItem "$env:USERPROFILE/.gradle/wrapper/dists/gradle-8.11.1-*/*/*/bin/gradle.bat" | Select-Object -First 1).FullName
}
if (!$gradle) { throw 'Install Gradle 8.11.1 on PATH.' }
New-Item -ItemType Directory -Force "$Out/assets" | Out-Null
& $Python "$PSScriptRoot/sample.py" "$Out/assets/example.tern"
if (!(Test-Path "$Out/debug.jks")) {
  & keytool -genkeypair -alias localtest -keyalg RSA -keysize 2048 -keystore "$Out/debug.jks" -storepass android -keypass android -validity 3650 -dname "CN=Ternvault Debug"
}
& $Python -m pip wheel --no-deps --wheel-dir "$Out/wheels" pyaes==1.6.1
& $gradle -p "$PSScriptRoot" "-PoutputRoot=$Out" "-PpythonBin=$Python" --max-workers=3 assembleRelease
if ($LASTEXITCODE -ne 0) { throw 'Gradle build failed.' }
$apk = Get-ChildItem "$Out/gradle/outputs/apk/release/*.apk" | Select-Object -First 1
Copy-Item $apk.FullName "$Out/Ternvault-Android.apk" -Force
& "$Sdk/build-tools/35.0.0/apksigner.bat" verify --verbose "$Out/Ternvault-Android.apk"
