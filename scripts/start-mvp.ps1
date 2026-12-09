param([switch]$Offline)
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
function Check { if ($LASTEXITCODE -ne 0) { throw "Comando falhou: $LASTEXITCODE" } }
if (!(Test-Path '.venv-mvp\Scripts\python.exe')) { py -3.11 -m venv .venv-mvp; Check }
$python = '.\.venv-mvp\Scripts\python.exe'
if (!$Offline) { & $python -m pip install '.[enterprise]'; Check }
$env:OLLAMA_URL = 'http://127.0.0.1:11434'
Remove-Item Env:ATLAS_QDRANT,Env:ATLAS_RERANKER_PATH,Env:ATLAS_POSTGRES_DSN,Env:ATLAS_OIDC_ISSUER -ErrorAction SilentlyContinue
$env:ATLAS_ACCOUNT_DB = 'data/mvp/accounts.db'
$env:ATLAS_KNOWLEDGE_DB = 'data/mvp/knowledge.db'
$models = Invoke-RestMethod "$env:OLLAMA_URL/api/tags"
foreach ($model in @('bge-m3','qwen2.5:3b')) { if ($models.models.name -notcontains $model -and $models.models.name -notcontains "${model}:latest") { if ($Offline) { throw "Modelo ausente: $model" }; ollama pull $model; Check } }
if (!(Test-Path 'data/mvp/accounts.db')) { & $python -m atlas.security.bootstrap080 demo admin; Check }
& $python -m uvicorn atlas.interfaces.mvp_web:create_app --factory --host 127.0.0.1 --port 8000
Check
