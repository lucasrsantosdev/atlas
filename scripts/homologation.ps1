$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$env:PYTHONPATH = 'src'
python -m pytest -q --cov=atlas --cov-fail-under=80
if ($LASTEXITCODE -ne 0) { throw 'Regression failed' }
docker compose -f docker-compose.yml -f deploy/090/compose.yml config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Compose configuration failed' }
docker compose -f docker-compose.yml -f deploy/090/compose.yml ps
if ($LASTEXITCODE -ne 0) { throw 'Compose status failed' }
Invoke-RestMethod http://localhost:8000/health
Write-Host 'Smoke check only; real model, identity, recovery and offline gates remain separate.'
