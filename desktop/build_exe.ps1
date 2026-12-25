$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Host "Building frontend (web/dist)..."
Set-Location "$root\web"
npm run build
Set-Location $root

Write-Host "Building Windows desktop bundle with PyInstaller..."
& "$root\.venv\Scripts\pyinstaller.exe" --noconfirm --clean "$root\desktop\mediacompress.spec"

Write-Host "Done! Output available at: $root\dist\MediaCompress\MediaCompress.exe"
