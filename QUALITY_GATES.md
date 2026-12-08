# Atlas 0.6.0 — candidate, not homologated

| Gate | Status | Evidence / limitation |
|---|---|---|
| 01 startup | PASS | CLI status and automated startup test |
| 02 SQLite | PASS (local) | closing + transaction context; regression suite |
| 03 regression | PASS | original 187 tests; two version assertions updated |
| 04 main tests | PARTIAL | compatible Mosaic checks ported; full main suite not ported |
| 05 coverage | PASS | see evidence/pytest.log |
| 06 embeddings | PENDING | Ollama adapter implemented; actual BGE-M3 weights/runtime unavailable |
| 07 hybrid/reranking | PARTIAL | BM25 + cosine + RRF tested with doubles; optional local cross-encoder not validated |
| 08 isolation | PASS (local tests) | tenant/domain/role scoped retrieval and API tests; not security audit |
| 09 formats | PASS (fixtures) | PDF text, DOCX, XLSX, CSV; no OCR |
| 10 UI integration | PARTIAL | FastAPI test client passes; React source not built; original main UI not supplied |
| 11 industrial | PARTIAL | end-to-end API with test doubles; real LLM evaluation pending |
| 12 offline containers | PENDING | Compose provided; Docker unavailable |
| 13 robotics | PASS (regression) | existing tests; no physical hardware |
| 14 security/integration | PARTIAL | API tests, ACL tests; full security audit and real services pending |

SQLite is the only implemented enterprise store. Qdrant, PostgreSQL, OCR, Agent Harness and observability integration are not included. Citation validation checks references, not factual entailment. No remote branch modified.
