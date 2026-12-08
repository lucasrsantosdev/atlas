# Atlas 0.8.0 Candidate — Enterprise Platform

Base: pacote 0.7.0 Candidate. Nenhuma alteração remota realizada.

## Local

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,enterprise,vector,reranker]"
.\.venv\Scripts\python.exe -m atlas.security.bootstrap080 empresa admin
.\.venv\Scripts\python.exe -m uvicorn atlas.interfaces.platform_web:create_app --factory --host 127.0.0.1 --port 8000
```

Em outro terminal, na pasta integrations/atlas-web/frontend: `npm install`, `npm run dev`. Entre com empresa, usuário e senha; depois clique Conectar. A API 0.8 utiliza sessões opacas com expiração de uma hora, revogação e senhas scrypt. Tokens estáticos antigos não são aceitos pela API 0.8. Os módulos anteriores permanecem disponíveis para compatibilidade, não devem ser expostos em produção.

## Containers

Após provisionar imagens, dependências e modelos em ambiente conectado, execute `docker compose build`, `docker compose run --rm --no-deps api python -m atlas.security.bootstrap080 empresa admin`, `docker compose up -d`. O volume atlas-data mantém contas e catálogo. Modelos Ollama e reranker precisam ser provisionados separadamente antes do isolamento de rede. Prometheus em localhost:9090. Frontend via Vite separado; não é servido pelo compose.

## Segurança e limitações

API local HTTP apenas para desenvolvimento; TLS e gateway necessários em produção. SQLite mantém contas, sessões e auditoria; não há PostgreSQL, SSO, MFA, HA, criptografia em repouso ou auditoria imutável. Limite de login por IP é local ao processo. Administradores não podem criar contas em outro tenant nem conceder papéis/domínios que não possuam. Auditoria registra rota/status, não conteúdo ou tokens; não cobre todos os eventos (por exemplo falhas de login). Métricas agregadas sem dados de documentos; restringir acesso em produção. Catálogo 070 preservado, não há migração automática do catálogo 060. Revogação não cancela requisições já em andamento. Testes com embeddings e modelo simulados não comprovam qualidade semântica ou segurança de produção.

## Testes

`python -m pytest -q --cov=atlas --cov-report=term-missing --cov-fail-under=80`
