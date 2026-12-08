# Atlas 0.7.0 candidate

Base: 0.6.0 candidate corresponding to the published 8153f0c change set. Legacy CLI, Mini, robotics and API module retained. New API uses a separate catalog; reingest old documents explicitly (no automatic migration). Qdrant optional; SQLite is the authoritative ACL/catalog. Do not expose Qdrant directly. The local Qdrant adapter uses 1024-dimensional BGE-M3 vectors. Changing stores/models requires reindexing. Deletion revokes SQLite access before removing vectors; failed vector cleanup requires operator reconciliation. No automatic fallback from Qdrant failure.

PowerShell (Python 3.11+):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,enterprise,vector,reranker]"
.\.venv\Scripts\python.exe -m pytest -q --cov=atlas --cov-fail-under=80
ollama pull bge-m3
ollama pull qwen2.5:3b
$env:ATLAS_ACCOUNTS = (@{([guid]::NewGuid().ToString('N')+[guid]::NewGuid().ToString('N'))=@{user='alice';tenant='demo';domains=@('industrial','legal','real_estate','healthcare','accounting');roles=@('reader','ingest')}} | ConvertTo-Json -Depth 5 -Compress)
$env:ATLAS_ACCOUNTS # local demo token; never commit or share
$env:ATLAS_QDRANT = 'data/qdrant070'
.\.venv\Scripts\python.exe -m uvicorn atlas.interfaces.multidomain_web:create_app --factory --port 8000
```

In a second terminal, enter integrations/atlas-web/frontend, run npm install and npm run dev. Use the generated token. Set ATLAS_RERANKER_PATH to a pre-staged local BGE reranker model directory to enable cross-encoder. Set ATLAS_OCR=1 with Tesseract Portuguese/English installed. The Compose stack is backend-only; frontend runs separately. Build/pull and stage all model weights before disconnecting; offline runtime is not an offline build. Do not use real medical/legal/customer documents before security and domain validation.

13 profiles use authorized keyword routing (ambiguous requests require explicit selection), per-domain chunk sizes and prompt guidance. Citation checks validate reference IDs, not factual entailment. User ACLs optional; roles and tenant enforced server-side. Static bearer accounts are a development mechanism, not production SSO. No claim of production security or clinical validation.
