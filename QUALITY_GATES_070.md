# 0.7.0 quality gates — candidate

| Gate | Status |
|---|---|
| 1 Previous gates | Partial; real models, containers and full main integration pending |
| 2 Qdrant | Adapter implemented; actual dependency/service not tested |
| 3 BGE-M3 | Pending real weights/runtime |
| 4 Reranking | Optional local cross encoder retained; real model pending |
| 5 Domain router | Keyword routing and ambiguity tests passed; no learned classifier |
| 6 Chunking | Domain sizes + existing section extraction; semantic structure tuning pending |
| 7 Prompts/validators | 13 prompts, reference validation; factual/domain validation pending |
| 8 OCR | PDF OCR adapter; Tesseract runtime not validated |
| 9 Isolation | Tenant/domain/role/user tests passed; independent security audit pending |
| 10 Auth | Server-side user identities; SSO/token lifecycle pending |
| 11 React | Multi-domain source implemented; build not executed |
| 12 Documents | Ingest/list/delete tested; migration/version history pending |
| 13 Citations | Document ID, checksum, location and reference checks tested |
| 14 Robotics | Existing regression suite passed; hardware not tested |
| 15 Tests | Local regression and API tests passed; real-service integration pending |
| 16 Coverage | 84.08% measured (202 tests) |

No production homologation. See evidence/pytest070.log. No GitHub write performed.
