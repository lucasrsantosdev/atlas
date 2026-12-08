# Quality Gates 0.8.0 Candidate

| Gate | Evidência / estado |
|---|---|
| Regressão e cobertura >=80% | pytest local, evidence/pytest080.log |
| Contas persistentes e sessões revogáveis | teste API local |
| Administração por tenant e RBAC | teste API local |
| Isolamento documental | testes locais com embeddings simulados |
| Auditoria operacional | teste local; não imutável |
| Métricas Prometheus | endpoint testado; scrape real pendente |
| Frontend login e administração | código; build e E2E pendentes |
| Docker offline | pendente |
| Qdrant, BGE-M3, reranker, OCR reais | pendentes |
| SSO, MFA, TLS, PostgreSQL, HA, backups | não implementados |
| Homologação de 13 domínios e segurança independente | pendente |
