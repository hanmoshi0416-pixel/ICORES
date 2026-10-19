[CmdletBinding()]
param(
    [int]$SeedCount = 10
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    throw "Virtual environment missing. First run: .\scripts\setup_local.ps1 -PythonExe <python.exe>"
}
Set-Location $ProjectRoot
& $VenvPython -m mf_hflp.cli prepare --seed-count $SeedCount --scenarios baseline,infection_control
& $VenvPython -m unittest discover -s tests -v
Write-Host "Phase 1 complete. Inputs are under outputs\inputs\."

