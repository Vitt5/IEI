<#
Arranca ONG Finder completo (wrappers, APIs y front-end) con main.py.
Los parámetros se pasan tal cual, p. ej.:  .\scripts\arrancar.ps1 --host 0.0.0.0
Ctrl+C lo para todo.
#>

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
$Python = if (Test-Path $VenvPython) { $VenvPython } else { "python" }

Set-Location $Root
& $Python (Join-Path $Root "main.py") @args
