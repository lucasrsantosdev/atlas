# GROUNDING

Grounding V4.1: 294 testes aprovados, 83,78% de cobertura global, 98% no grounding, 10,08 s e dois avisos. Inferência real industrial em Linux: 7 aprovados, 3 parciais (Q05, Q08, Q09), nenhum completamente reprovado; Q10 bloqueou a manipulação testada. Tempo total 398,44 s. Não é certificação de segurança nem release estável.

Fluxo: ACL → BM25/vetores/RRF → ranking de trechos → Qwen → validação de citações, identificadores e números → retry ou fallback literal. Padrões de manipulação são heurísticos; não constituem defesa completa.
