param([string]$Python="python", [string]$Out="dist", [string]$Work="build")
$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $true
Set-Location "$PSScriptRoot/.."
New-Item -ItemType Directory -Path $Out,$Work -Force | Out-Null

# The launcher icon uses the same folded wing coordinates as the web mark.
Add-Type -AssemblyName System.Drawing
$bitmap = [Drawing.Bitmap]::new(256,256)
$paint = [Drawing.Graphics]::FromImage($bitmap)
$paint.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
$paint.Clear([Drawing.ColorTranslator]::FromHtml("#112d53"))
$paint.TranslateTransform(18,23)
$paint.ScaleTransform(3.7,3.7)
function Add-Wing([string]$Color, [int[]]$Coords) {
    $brush = [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($Color))
    $points = for ($i=0; $i -lt $Coords.Length; $i+=2) {
        [Drawing.Point]::new($Coords[$i],$Coords[$i+1])
    }
    $paint.FillPolygon($brush,[Drawing.Point[]]$points)
    $brush.Dispose()
}
Add-Wing "#88ebff" @(1,12,24,18,52,2,30,32)
Add-Wing "#ffffff" @(5,20,24,23,57,13,37,30,17,53,22,32)
Add-Wing "#48a2ff" @(22,32,37,30,17,53)
$icon = [Drawing.Icon]::FromHandle($bitmap.GetHicon())
$stream = [IO.File]::Create((Join-Path (Resolve-Path $Work).Path "tern.ico"))
$icon.Save($stream)
$stream.Dispose()
$icon.Dispose()
$paint.Dispose()
$bitmap.Dispose()

& $Python -m PyInstaller --onefile --noconfirm --console --name Ternvault --log-level WARN --paths "$PWD" --icon "$Work/tern.ico" --add-data "$PWD/ternvault/web;ternvault/web" --add-data "$PWD/ternvault/samples;ternvault/samples" --add-data "$PWD/licenses;licenses" --workpath $Work --specpath $Work --distpath $Out run.py
if ($LASTEXITCODE) {throw "Windows build failed"}
Copy-Item "$Out/Ternvault.exe" "$Out/Ternvault-Demo.exe" -Force
Get-FileHash "$Out/Ternvault.exe"
