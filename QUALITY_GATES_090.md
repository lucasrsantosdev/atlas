# Atlas 0.9.0 — status verificável

| Gate | Evidência / lacuna |
|---|---|
| 1 | Suite anterior executada; 206 testes totais. Não prova todas as funcionalidades. |
| 2 | Adaptador PostgreSQL para contas; catálogo e memória continuam SQLite; integração real pendente. |
| 3 | Resolver OIDC RS256 e serviço Keycloak; mapeamento de identidade precisa ser configurado e injetado. |
| 4 | SSO/LDAP/MFA não validados. |
| 5 | Configuração TLS do IdP; TLS da API e criptografia em repouso pendentes. |
| 6 | Primitivas HMAC testadas; integração com auditoria persistente e checkpoint externo pendentes. |
| 7 | Scripts pg_dump/pg_restore; teste real e backup coordenado SQLite/Qdrant pendentes. |
| 8 | Primitiva de resiliência testada; integração nos clientes pendente. |
| 9 | Cache limitado e segregado e semáforo; integração nos clientes pendente. |
| 10 | Grafana provisionado com datasource Prometheus; execução pendente. |
| 11 | Qdrant real não validado. |
| 12 | BGE-M3/reranking real não validado. |
| 13 | Testes API locais; build e integração browser pendentes. |
| 14 | Testes locais de isolamento e primitivas; carga e auditoria de segurança pendentes. |
| 15 | Docker indisponível neste ambiente; offline não homologado. |
| 16 | 83,59% cobertura global; 206 testes aprovados. |
| 17 | Main não reconciliada; requer revisão de equipe. |
| 18 | Pendências anteriores continuam abertas. |
