$ErrorActionPreference = 'Stop'
$Project = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $Project '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $VenvPython)) {
    & python -m venv (Join-Path $Project '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'Python environment creation failed.' }
}
$ApiReady = & $VenvPython -c "import importlib.util; print(all(importlib.util.find_spec(n) for n in ('fastapi','sqlalchemy','openpyxl','tzdata')))"
if ($ApiReady -ne 'True') {
    & $VenvPython -m pip install --timeout 30 -r (Join-Path $Project 'apps/api/requirements.lock.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed.' }
}
$Web = Join-Path $Project 'apps/web'
if (-not (Test-Path -LiteralPath (Join-Path $Web 'node_modules/next/package.json'))) {
    Push-Location $Web
    try {
        & npm.cmd ci --no-fund --no-audit
        if ($LASTEXITCODE -ne 0) { throw 'Web dependency installation failed.' }
    } finally { Pop-Location }
}
& $VenvPython (Join-Path $Project 'scripts/serve.py')
exit $LASTEXITCODE
