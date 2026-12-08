# Atlas 0.9.0 Candidate — Enterprise Hardening

Base: ZIP 0.8.0 Candidate. Não é release comercial. Consulte QUALITY_GATES_090.md.

## Testes

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,enterprise,vector,reranker,hardening]"
.\.venv\Scripts\python.exe -m pytest -q --cov=atlas --cov-fail-under=80
```

## Infraestrutura experimental

O compose original permanece disponível. O overlay `deploy/090/compose.yml` adiciona PostgreSQL, Keycloak e Grafana. Configure as variáveis obrigatórias indicadas no YAML, certificados próprios em `deploy/090/tls` e DSN para PostgreSQL. Não versione segredos ou certificados privados. Execute `docker compose -f docker-compose.yml -f deploy/090/compose.yml config` antes de iniciar. O overlay não foi executado neste ambiente. Prepare imagens e modelos em ambiente conectado antes de operar offline. Configure realm, client, audience, LDAP/MFA e mapeamento explícito de issuer/sub para tenant e papéis; o resolver OIDC requer injeção no factory, não é habilitado automaticamente. Não exponha a API HTTP fora do loopback. Use proxy TLS e volumes criptografados antes de produção. O bootstrap080 continua SQLite; para PostgreSQL provisione contas com PostgresAccounts.create em ambiente administrativo protegido. Não há migração automática de contas.

Os scripts de backup cobrem apenas PostgreSQL. Para recuperação completa, planeje snapshots consistentes de SQLite, Qdrant, modelos e configurações, com a aplicação parada. Teste restauração em ambiente isolado. O cache e o circuito são primitivas ainda não conectadas à inferência; a cadeia HMAC ainda não substitui a auditoria existente.
