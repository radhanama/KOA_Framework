$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
# framework hosts the ``app`` package; project hosts ``project`` + ``main``.
$env:PYTHONPATH = "$PSScriptRoot\\framework;$PSScriptRoot"
uvicorn project.main:app --host 0.0.0.0 --port 8001
