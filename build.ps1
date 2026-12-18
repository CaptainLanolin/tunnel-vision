# Builds dist\TunnelVision\TunnelVision.exe in an isolated virtual environment.
# Usage: powershell -ExecutionPolicy Bypass -File build.ps1 [-Python C:\Python314\python.exe]
param([string]$Python = "C:\Python314\python.exe")
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path .venv-build)) { & $Python -m venv .venv-build }
$py = Join-Path $PSScriptRoot ".venv-build\Scripts\python.exe"
& $py -m pip install --upgrade pip --quiet
& $py -m pip install -r requirements.txt --quiet
& $py -m pip install pyinstaller==6.21.0 --quiet
if ($LASTEXITCODE) { throw "pip install failed" }

& $py -B -m unittest test_focus
if ($LASTEXITCODE) { throw "unit tests failed" }

& $py -m PyInstaller TunnelVision.spec --noconfirm --clean
if ($LASTEXITCODE) { throw "PyInstaller failed" }
& $py tools\third_party_notices.py
Write-Host "Built dist\TunnelVision\TunnelVision.exe"
