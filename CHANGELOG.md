# 0.6.0 candidate
- Correct Ollama runtime constructor and SQLite connection lifecycle.
- Add scoped enterprise knowledge, Ollama embeddings, BM25/RRF, optional cross-encoder, document parsers and authenticated API.
- Add minimal React client, Compose draft and regression/integration tests.
- Preserve original core and robotics. Update version metadata and corresponding assertions.
- Release blocked by pending quality gates.

## 0.7.0 candidate

- Scoped document catalog, optional Qdrant, domain routing and profiles, PDF OCR adapter, multi-domain API/UI. See QUALITY_GATES_070.md.

## 0.8.0 Candidate
- Contas locais persistentes, sessões revogáveis, administração por tenant, auditoria e métricas.
- Preserva API e motor anteriores; homologação externa pendente.

## 0.9.0 Candidate
- Adaptador PostgreSQL de contas, resolver OIDC, primitivas de resiliência e auditoria, overlay de infraestrutura e testes. Homologação pendente.

## 1.0.0-rc.1
- Configuração OIDC opcional com associação explícita a contas locais ativas.
- Bootstrap de contas alinhado ao backend PostgreSQL configurado.
- Logout OIDC encaminhado ao provedor, sem falsa revogação local.
- Documentação de homologação e testes de regressão.

## Grounding V4.1 — 2026-12-09

- Grounding V4.1: 294 testes aprovados, 83,78% de cobertura global, 98% no grounding, 10,08 s e dois avisos. Inferência real industrial em Linux: 7 aprovados, 3 parciais (Q05, Q08, Q09), nenhum completamente reprovado; Q10 bloqueou a manipulação testada. Tempo total 398,44 s. Não é certificação de segurança nem release estável.
- Validação de citações, números e identificadores; fallback extrativo e interceptação de padrões de manipulação.
- Kit documental de 13 domínios e 130 cenários propostos; execução multidomínio pendente.
