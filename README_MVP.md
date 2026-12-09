# Atlas IA — MVP local

Preserva a RC1 consolidada. Interface web de demonstração sem build Node, servida pela API existente. Usa SQLite, BGE-M3 e Qwen 2.5 3B via Ollama local. Não é a edição Enterprise homologada.

## Windows
Instale Python 3.11 e Ollama; inicie Ollama. Na raiz do projeto execute `powershell -ExecutionPolicy Bypass -File .\scripts\start-mvp.ps1`. Na primeira execução são instaladas dependências e baixados os modelos (internet necessária). Crie a senha de admin com pelo menos 12 caracteres. Abra http://127.0.0.1:8000, empresa demo, usuário admin. Escolha industrial, envie demo/manual-ficticio.txt e pergunte qual o intervalo de substituição do filtro (500 horas). Confira as fontes. Para parar, Ctrl+C. Após provisionamento, inicie diretamente com o Python da venv, mantendo as variáveis do script; não é necessário reinstalar pacotes. O script aceita -Offline para evitar instalação e downloads.

Dados locais em data/mvp. Use apenas documentos fictícios. Não exponha a porta à rede. Sem Qdrant, reranker, SSO ou TLS neste perfil. Não há garantia de respostas corretas; verifique as fontes. A execução com modelos reais deve ser validada no computador de demonstração.

## Grounding V4.1

Grounding V4.1: 294 testes aprovados, 83,78% de cobertura global, 98% no grounding, 10,08 s e dois avisos. Inferência real industrial em Linux: 7 aprovados, 3 parciais (Q05, Q08, Q09), nenhum completamente reprovado; Q10 bloqueou a manipulação testada. Tempo total 398,44 s. Não é certificação de segurança nem release estável.

Consulte [homologação multidomínio](docs/homologacao/README.md) para execução Linux e automação.
