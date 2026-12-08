# Atlas 0.6.0 candidate

Based on dev/fernando archive. Original README and robotics retained. See QUALITY_GATES.md before release.

## Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e '.[enterprise,dev]'
ollama pull qwen2.5:3b
ollama pull bge-m3
$token = [guid]::NewGuid().ToString('N')
$env:ATLAS_ACCOUNTS = @{ $token = @{ tenant='demo'; domains=@('industrial'); roles=@('reader','ingest') } } | ConvertTo-Json -Depth 5 -Compress
python -m atlas status
python -m pytest --cov=atlas --cov-fail-under=80
uvicorn atlas.interfaces.enterprise_web:create_app --factory --host 127.0.0.1 --port 8000
```

In another terminal, from integrations/atlas-web/frontend, run npm install then npm run dev. Open http://localhost:5173 and use the token from the first terminal. Upload a synthetic manual and ask a question. Never expose the development API publicly. Optional reranker: install `.[reranker]` and set ATLAS_RERANKER_PATH to a locally staged cross-encoder model directory.

## Containers

Prepare images and model volume on a connected staging machine before offline deployment. `docker compose build` and `docker compose pull ollama` require access to dependencies. Pre-stage qwen2.5:3b and bge-m3 in ollama-models volume before starting the internal network. Then `docker compose up -d --no-build --pull never`. UI runs separately via Vite; frontend container not provided. Validate disconnected execution on target host. No automatic model download in the API.

## Limitations

Candidate only. See QUALITY_GATES.md. API uses static server-side bearer tokens, no SSO, TLS or production rate limits. Legacy CLI is separate from enterprise scoped RAG. PDF scans require OCR externally. SQLite retrieval is linear in authorized corpus size. No claim of production readiness.
