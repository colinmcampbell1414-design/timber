# Build TIMBER.exe into dist\TIMBER\  (run from the project folder in PowerShell):
#
#   .\build_exe.ps1             build the app (surveys are NOT copied)
#   .\build_exe.ps1 -WithData   also copy every survey folder from data\ next to the exe
#
# The result is a PORTABLE folder. On this computer TIMBER.exe uses the project's data\,
# results\ and config\ (portable.txt names the project folder), the same files as
# python timber.py. Copied to a USB stick or another computer, it uses its own
# dist\TIMBER\data\<survey name>\ and dist\TIMBER\cache\ instead. An installed copy uses
# Documents\TIMBER (see build_installer.ps1). A rebuild never deletes dist\TIMBER's
# data, results, config or cache.

param([switch]$WithData)
$ErrorActionPreference = "Stop"
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

& $python -m pip install --quiet -r (Join-Path $PSScriptRoot "requirements-build.txt")
# PyInstaller empties its output folder, so build into build\out and then copy ONLY the program
# (TIMBER.exe and _internal) into dist\TIMBER. Surveys, results, config and cache already in
# dist\TIMBER are never touched by a rebuild.
Push-Location $PSScriptRoot
try {
    & $python -m PyInstaller --noconfirm --clean --distpath (Join-Path $PSScriptRoot "build\out") `
        --workpath (Join-Path $PSScriptRoot "build\work") (Join-Path $PSScriptRoot "TIMBER.spec")
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }
} finally {
    Pop-Location
}
$dist = Join-Path $PSScriptRoot "dist\TIMBER"
if (Get-Process TIMBER -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$dist*" }) {
    throw "TIMBER.exe in dist\TIMBER is running. Close it and run this script again."
}
New-Item -ItemType Directory -Force $dist | Out-Null
Remove-Item (Join-Path $dist "_internal") -Recurse -Force -ErrorAction SilentlyContinue
Copy-Item (Join-Path $PSScriptRoot "build\out\TIMBER\*") $dist -Recurse -Force

# build\ is only PyInstaller's scratch space. Its TIMBER.exe cannot run on its own, so remove it:
# the only TIMBER.exe left is the working one in dist\TIMBER.
Remove-Item (Join-Path $PSScriptRoot "build") -Recurse -Force -ErrorAction SilentlyContinue

Set-Content -Path (Join-Path $dist "portable.txt") -Encoding utf8 -Value @(
    "This file makes TIMBER portable. With the 'project folder' line below, TIMBER.exe uses that",
    "project's surveys (data\), results and config, the same files as python timber.py.",
    "Remove the line (or copy TIMBER to a computer without that folder) to keep surveys (data\),",
    "results and the cache in this folder instead. Delete this file to use Documents\TIMBER\data",
    "like an installed copy.",
    "project folder: $PSScriptRoot"
)
$target = Join-Path $dist "data"
New-Item -ItemType Directory -Force $target | Out-Null
if ($WithData) {
    Get-ChildItem (Join-Path $PSScriptRoot "data") -Directory | ForEach-Object {
        Write-Host "Copying survey $($_.Name)..."
        Copy-Item $_.FullName $target -Recurse -Force
    }
}
Write-Host "Done: $(Join-Path $dist 'TIMBER.exe')"
