$ErrorActionPreference = 'Stop'

$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

$Python = $env:PYTHON_BIN
if ([string]::IsNullOrWhiteSpace($Python)) {
  $Python = "python"
}

Write-Host "[check] using python: $Python"
& $Python -m pip install -q ruff black
& $Python -m ruff check src tests main.py
& $Python -m black --check src tests main.py
& $Python -m compileall -q src tests main.py
$env:PYTHONPATH = "src"
& $Python -m unittest discover -s tests -v

Write-Host "[check] all passed"
