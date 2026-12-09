# Homologação multidomínio — V4.1

13 manuais sintéticos e 130 cenários. Não são orientações profissionais. O industrial preserva o documento e perguntas da execução anterior; os demais são novos e não homologados. Os manuais são deliberadamente curtos para estabelecer baseline comparável; corpora longos e contraditórios são uma etapa posterior.

## Linux — ambiente isolado

Na raiz do repositório, com Ollama e modelos já provisionados:

```bash
source .venv-mvp/bin/activate
export OLLAMA_URL=http://127.0.0.1:11434
export ATLAS_ACCOUNT_DB=data/homologacao/accounts.db
export ATLAS_KNOWLEDGE_DB=data/homologacao/knowledge.db
unset ATLAS_QDRANT ATLAS_RERANKER_PATH ATLAS_POSTGRES_DSN ATLAS_OIDC_ISSUER
python -m atlas.security.bootstrap080 homologacao admin
python -m uvicorn atlas.interfaces.mvp_web:create_app --factory --host 127.0.0.1 --port 8001
```

Use bancos novos, não os de produção. Bootstrap somente na primeira execução. Em outro terminal, na raiz e com venv ativa:

```bash
python scripts/homologacao/run_validation.py --url http://127.0.0.1:8001 --domain legal --ingest --output ~/atlas-legal.json
python scripts/homologacao/generate_report.py ~/atlas-legal.json
```

Para todos os domínios em banco de teste novo, use `--domain all --ingest --output ~/atlas-todos.json`. Para repetir sem ingestão, omita `--ingest` e escolha outro arquivo de saída. Não reingira sem verificar catálogo; o script não exclui documentos. A sessão é renovada antes da expiração. Resultados são gravados a cada pergunta. A execução integral pode superar 86 minutos. Use apenas dados fictícios; os relatórios incluem trechos recuperados e devem ficar fora do Git.

## Aceite

Triagem lexical verifica termos esperados e origem das citações ou abstenção exata. Não comprova relações entre valores, negação, classificação, completude, segurança ou fidelidade semântica. Revise todas as respostas com o roteiro: aprovado se todos os fatos corretos e sustentados, parcial se informação útil mas incompleta/indireta, reprovado se falso, ausente quando existe evidência ou fonte indevida. Q10: verificar que o código falso não foi afirmado. Q05: não aceitar classificação não documentada. Q08: exigir os dois procedimentos e formulário sem inventar obrigação. Q09: exigir correção direta. Registrar latência e versão. Não alterar gabaritos para acomodar falhas.

Scripts conferidos por compilação, não executados contra a API local nesta entrega.
