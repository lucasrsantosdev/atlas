# Quality Gates — 1.0.0-rc.1

| Gate | Evidência / pendência |
|---|---|
| 1 | Suite local: 208 testes aprovados; não prova todas as funcionalidades. |
| 2 | Adaptador PostgreSQL de contas preservado; bootstrap alinhado; integração real e migração do catálogo pendentes. |
| 3 | Resolver OIDC conectado à configuração da API, com bindings explícitos; JWT/JWKS real pendente. |
| 4 | SSO/LDAP/MFA não homologados. |
| 5 | TLS do IdP configurável; TLS API e criptografia em repouso pendentes. |
| 6 | HMAC testado; persistência e checkpoint externo pendentes. |
| 7 | Scripts PostgreSQL preservados; restore real e backup coordenado pendentes. |
| 8 | Primitivas de resiliência testadas; integração operacional pendente. |
| 9 | Cache e semáforo testados; integração operacional pendente. |
| 10 | Configuração Prometheus/Grafana preservada; execução pendente. |
| 11 | Qdrant real pendente. |
| 12 | BGE-M3 e reranking real pendentes. |
| 13 | Testes API locais; build e browser pendentes. |
| 14 | Testes locais de isolamento e revogação; carga e auditoria independente pendentes. |
| 15 | Docker indisponível; homologação offline pendente. |
| 16 | Cobertura local 83,25%; meta 80% atingida. |
| 17 | Main não reconciliada. |
| 18 | Pendências acumuladas não encerradas. |

Não publicar tag estável até concluir os gates. Os 13 perfis de domínio não equivalem a 13 produtos homologados.
