$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:PYTHONPATH = "$PSScriptRoot;$PSScriptRoot\\backend"
Set-Location ".\\backend"
uvicorn app.main:app --host 0.0.0.0 --port 8001
