# Atlas 1.0.0-rc.1 — candidato de integração

Base: pacote 0.9.0. Não é uma versão comercial homologada.

## Testes locais (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,enterprise,vector,reranker,hardening]"
.\.venv\Scripts\python.exe -m pytest --cov=atlas --cov-fail-under=80
```

A versão Python do pacote é normalizada por PEP 440 para 1.0.0rc1.

## Identidade

O bootstrap agora usa o mesmo backend PostgreSQL da API quando ATLAS_POSTGRES_DSN está definido. OIDC é opcional e exige ATLAS_OIDC_ISSUER, ATLAS_OIDC_AUDIENCE, ATLAS_OIDC_JWKS_URL e ATLAS_OIDC_BINDINGS_FILE. O arquivo privado de bindings contém um objeto JSON que associa cada subject do emissor a um par [tenant, user] previamente cadastrado. Não publique esse arquivo. A API consulta a conta ativa e suas permissões locais a cada resolução. O logout OIDC deve ocorrer no provedor; a API não promete revogar JWTs externos. Configure certificados confiáveis e conectividade interna ao emissor. Não use tokens reais em testes.

## Infraestrutura

Use `docker compose -f docker-compose.yml -f deploy/090/compose.yml config` para verificar a composição, após definir os segredos exigidos. A configuração anterior foi preservada; não foi executada neste ambiente. A instalação de dependências e imagens precisa ocorrer antes do isolamento da rede. O build atual não é um instalador air-gapped. Não exponha a API diretamente à internet.

## Aceitação

Consulte QUALITY_GATES_RC1.md. O log de testes está em evidence/pytest_rc1.log. Execute a matriz com serviços reais, dados sintéticos, testes de isolamento, restauração e carga antes de qualquer release estável. A reconciliação com main exige revisão da equipe.
