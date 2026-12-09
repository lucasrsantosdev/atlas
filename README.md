# Atlas IA — 1.0.0-rc.1 | MVP Local

**Inteligência artificial modular, persistente e offline-first, com recuperação de conhecimento empresarial (RAG), identidade, memória e robótica.**

> **Estado:** candidato de demonstração, não release comercial. Grounding V4.1: 294 testes aprovados, 83,78% de cobertura global, 98% no grounding, 10,08 s e dois avisos. Inferência real industrial em Linux: 7 aprovados, 3 parciais (Q05, Q08, Q09), nenhum completamente reprovado; Q10 bloqueou a manipulação testada. Tempo total 398,44 s. Não é certificação de segurança nem release estável. A inferência real exige Ollama e modelos provisionados. Os testes com modelos simulados não certificam a qualidade da IA real.

## Sumário

- [Visão e proposta](#1-visão-e-proposta)
- [Funcionalidades e maturidade](#2-funcionalidades-e-maturidade)
- [Arquitetura](#3-arquitetura)
- [Domínios RAG](#4-domínios-rag)
- [Instalação e execução](#5-instalação-e-execução)
- [Demonstração](#6-demonstração)
- [API](#7-api)
- [Segurança e dados](#8-segurança-e-dados)
- [Infraestrutura](#9-infraestrutura)
- [Testes e evidências](#10-testes-e-evidências)
- [Estrutura e evolução](#11-estrutura-e-evolução)
- [Roadmap e critérios de aceite](#12-roadmap-e-critérios-de-aceite)
- [Solução de problemas](#13-solução-de-problemas)

## 1. Visão e proposta

O Atlas busca preservar identidade, memória e conhecimento independentemente do fornecedor do modelo, integrando educação, assistência pessoal, ferramentas e interação com dispositivos físicos. A evolução empresarial acrescenta uma plataforma compartilhada de consulta documental, com separação por empresa, domínio e permissões. Não são treze modelos treinados separadamente: são treze perfis de recuperação e orientação sobre um motor comum.

A proposta comercial é permitir que organizações consultem manuais, contratos, procedimentos, relatórios e outros documentos em infraestrutura sob seu controle. A redução de tempo de busca, a rastreabilidade das fontes e a privacidade são objetivos a medir em pilotos, não resultados comerciais já comprovados. A visão original está preservada em [README_ORIGINAL.md](README_ORIGINAL.md).

## 2. Funcionalidades e maturidade

| Recurso | Implementação / evidência |
|---|---|
| Interface HTML integrada | Página servida pelo FastAPI, login, seleção de domínio, upload, listagem, pergunta, resposta, fontes e logout. Teste HTTP aprovado; login, ingestão e consulta observados no navegador Linux; logout completo e Windows pendentes. |
| API REST | FastAPI, validação de entradas e endpoints protegidos. Testes locais. |
| Contas e sessões | SQLite, scrypt com salt, token opaco armazenado por hash, expiração de 1 hora, revogação e desativação. Testes locais. |
| RBAC e ACL | Papéis reader, ingest, admin; tenant, domínio e ACL por usuário/papel. Testes de isolamento com embeddings simulados. |
| Ingestão | TXT, MD, PDF, DOCX, XLSX e CSV; OCR opcional para PDF. Suporte em código; não implica homologação de todos os layouts. |
| Catálogo documental | Listagem, identificação, checksum, metadados e exclusão via API; UI MVP não oferece botão de exclusão. |
| Recuperação híbrida | Busca lexical BM25, similaridade vetorial e fusão RRF; SQLite no MVP. |
| Embeddings | Adaptador HTTP Ollama BGE-M3; modelo real validado no cenário industrial Linux. |
| Geração | Qwen2.5:3b via Model Router/Ollama; resposta fundamentada e referências numeradas. Inferência real avaliada no domínio industrial; demais domínios pendentes. |
| Reranking | Cross-encoder opcional com modelo local; não habilitado no MVP padrão. |
| Domínios | 13 perfis, roteamento por palavras-chave ou escolha explícita; não há validação semântica completa por setor. |
| Auditoria | Eventos persistentes; cadeia HMAC opcional com chave privada. Teste local de adulteração; não equivale a armazenamento imutável. |
| Observabilidade | Endpoint Prometheus e overlay Grafana experimental. |
| Resiliência | Retry/circuit breaker nos embeddings; primitivas adicionais de cache e concorrência, sem cobertura operacional integral. |
| PostgreSQL e OIDC | Adaptadores opcionais de contas e identidade; integração real pendente. |
| Qdrant | Adaptador opcional com filtro de IDs autorizados; serviço real não homologado. |
| React/TypeScript | Cliente separado preservado; MVP usa HTML sem build Node. |
| Núcleo original | Identidade, memória, Mosaic, agentes, ferramentas, políticas, hardware e robótica preservados; não significa homologação física. |
| Docker | Dockerfile e Compose disponíveis; execução real do stack não homologada. |

## 3. Arquitetura

```mermaid
flowchart TD
    U[Usuário] --> UI[Interface HTML MVP]
    UI --> API[FastAPI / Platform Web]
    API --> AUTH[Autenticação e RBAC]
    AUTH --> ACC[(SQLite contas e sessões)]
    AUTH --> RAG[MultiDomainKnowledge]
    RAG --> ACL[Filtro tenant domínio e ACL]
    ACL --> CAT[(SQLite catálogo e chunks)]
    RAG --> EMB[Ollama BGE-M3]
    RAG --> RET[BM25 + vetores + RRF]
    CAT --> RET
    RET --> CTX[Contexto autorizado e fontes]
    CTX --> MR[Model Router]
    MR --> LLM[Ollama Qwen2.5:3b]
    LLM --> RESP[Resposta e referências]
    RESP --> UI
    API --> AUD[Auditoria e métricas]
    RET -. opcional .-> Q[(Qdrant)]
    RET -. opcional .-> RR[Cross-encoder]
```

O diagrama representa o fluxo empresarial, não todas as dependências do núcleo. O agente cognitivo, Mosaic, memória e robótica continuam no repositório, mas a consulta RAG web usa diretamente o motor de conhecimento e o Model Router; não se deve inferir que cada pergunta executa o ciclo autônomo completo.

### Fluxo de ingestão e consulta

1. Autenticar e resolver as permissões no servidor.
2. Receber arquivo de até 10 MiB, extrair texto e dividir em chunks segundo o perfil.
3. Gerar embeddings, registrar catálogo, localização, checksum e ACL.
4. Selecionar domínio autorizado e recuperar apenas conteúdo acessível.
5. Combinar ranking lexical e vetorial; aplicar reranking se configurado.
6. Enviar contexto ao modelo e devolver resposta com referências e trechos recuperados.
7. Registrar eventos e métricas. Referências numeradas não garantem que toda afirmação seja sustentada; conferir os trechos.

### Stack

Python >=3.11; FastAPI/Uvicorn; SQLite; PyYAML; PyMuPDF, python-docx, openpyxl; Ollama (BGE-M3 e Qwen2.5:3b); HTML/CSS/JavaScript; React/TypeScript/Vite opcional; Qdrant, sentence-transformers, PostgreSQL, Keycloak, Prometheus, Grafana e Docker como extensões.

## 4. Domínios RAG

| ID | Aplicação proposta | Chunk alvo (caracteres) | Orientação do perfil |
|---|---|---:|---|
| industrial | Metalurgia, CNC, manutenção, procedimentos | 900 | Unidades, limites e segurança |
| legal | Jurídico, contratos, cláusulas | 1600 | Identificar cláusulas; não inventar legislação |
| real_estate | Imobiliárias, locação, matrículas | 1200 | Identificação e datas |
| healthcare | Laboratórios, exames, referências | 700 | Unidades e referências; não diagnosticar |
| accounting | Contabilidade, fiscal, balanços | 1000 | Período, moeda e valores |
| automotive | Automotivo, peças e montagem | 900 | Especificações e tolerâncias |
| engineering | Engenharia, projetos e cálculos | 1200 | Hipóteses e unidades |
| energy | Energia, petróleo e gás | 1000 | Limites operacionais |
| logistics | Transporte, frete e entregas | 900 | Prazos e quantidades |
| retail | Varejo, produtos e estoque | 900 | Preços e datas |
| finance | Crédito, juros e documentos financeiros | 1000 | Moeda e período; não recomendar investimentos |
| compliance | Auditoria, políticas e controles | 1200 | Evidências e controles |
| corporate | Conhecimento corporativo e procedimentos | 1000 | Evidência documental |

Fonte: `src/atlas/knowledge/multidomain.py`. Os exemplos de aplicação são propostas de uso, não certificações setoriais. O MVP inclui um documento fictício industrial; os demais setores ainda precisam de corpora e avaliações próprias. Não usar para diagnóstico, decisão jurídica, financeira ou operação de máquinas sem revisão profissional.

## 5. Instalação e execução

### Pré-requisitos Windows

- Python 3.11 instalado e acessível por `py -3.11`.
- Ollama instalado e em execução em `127.0.0.1:11434`.
- Espaço para ambiente Python e pesos de BGE-M3 e Qwen2.5:3b (vários GB; tamanho depende da distribuição).
- Internet na preparação inicial. Docker e Node não são necessários para a interface MVP.

Extraia o ZIP em uma pasta independente, por exemplo:

```powershell
Set-Location C:\Users\G2Y7\Projetos\atlas\atlas-mvp
py -3.11 --version
ollama --version
ollama list
Invoke-RestMethod http://127.0.0.1:11434/api/tags
powershell -ExecutionPolicy Bypass -File .\scripts\start-mvp.ps1
```

O script cria `.venv-mvp`, instala dependências enterprise, verifica/baixa modelos ausentes, configura os bancos em `data/mvp`, cria o administrador inicial quando o banco não existe e inicia Uvicorn no loopback. Informe senha de pelo menos 12 caracteres e confirme. Não compartilhe a senha.

Abra **http://127.0.0.1:8000**. Empresa `demo`, usuário `admin`, senha criada na inicialização. Para parar, Ctrl+C.

### Reiniciar sem downloads

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-mvp.ps1 -Offline
```

Esse modo pressupõe dependências e modelos já instalados. Não bloqueia conexões externas por si só; a homologação air-gap ainda é necessária.

### Sem espaço para Ollama

Este pacote **não possui modo CLOUD nem DEMO independente do Ollama**. A página e os testes com componentes simulados não substituem inferência real. Para executar o MVP completo, provisionar os modelos em uma máquina adequada ou desenvolver um adaptador remoto em uma próxima revisão. Não baixar modelos se não houver espaço. A documentação não altera essa dependência.

### Configuração principal

| Variável | Uso |
|---|---|
| `OLLAMA_URL` | URL do runtime; script fixa loopback 11434 |
| `ATLAS_ACCOUNT_DB` | `data/mvp/accounts.db` no script |
| `ATLAS_KNOWLEDGE_DB` | `data/mvp/knowledge.db` no script |
| `ATLAS_QDRANT` | Caminho local ou URL opcional |
| `ATLAS_RERANKER_PATH` | Diretório local do cross-encoder |
| `ATLAS_OCR` | `1` habilita OCR; requer Tesseract por+eng |
| `ATLAS_POSTGRES_DSN` | DSN opcional de contas PostgreSQL |
| `ATLAS_AUDIT_KEY_FILE` | Arquivo privado de chave HMAC (>=32 bytes) |
| `ATLAS_OIDC_ISSUER`, `ATLAS_OIDC_AUDIENCE`, `ATLAS_OIDC_JWKS_URL`, `ATLAS_OIDC_BINDINGS_FILE` | Identidade externa opcional |

O script MVP remove configurações de Qdrant, reranker, PostgreSQL e issuer OIDC para manter o perfil local. Configuração de modelo em `config/models.yaml`. Não versionar segredos.

## 6. Demonstração

1. Entrar na interface com a conta criada.
2. Escolher `industrial`.
3. Enviar `demo/manual-ficticio.txt` e aguardar indexação.
4. Conferir o documento listado.
5. Fazer as perguntas abaixo, abrir os trechos das fontes e comparar com o arquivo.
6. Sair e verificar que consultas protegidas exigem nova autenticação.

| Pergunta | Resultado esperado a partir do documento fictício |
|---|---|
| Qual o intervalo de inspeção visual? | 40 horas de operação |
| Quando substituir o filtro? | 500 horas |
| Qual formulário de manutenção? | FM-01 |
| Qual a potência do equipamento? | Evidência documental insuficiente |

As quatro respostas foram observadas na simulação histórica e confirmadas com Qwen/BGE-M3 reais na V4.1. O documento não contém instruções reais de manutenção. Se a resposta real divergir, registrar a falha, não alterar a expectativa para fazê-la passar.

## 7. API

Base `http://127.0.0.1:8000`; Swagger `/docs`; OpenAPI `/openapi.json`. Enviar `Authorization: Bearer <token>` nas rotas protegidas.

| Método | Rota | Finalidade |
|---|---|---|
| GET | `/` | Interface MVP |
| GET | `/health` | Liveness, não prontidão do modelo |
| POST | `/api/auth/login` | Login tenant/user/password |
| POST | `/api/auth/logout` | Revogar sessão local |
| GET | `/api/domains` | Domínios autorizados |
| GET | `/api/documents/{domain}` | Listar documentos acessíveis |
| DELETE | `/api/documents/{domain}/{doc}` | Excluir documento autorizado |
| POST | `/api/knowledge/ingest` | Multipart: domain, roles, users opcional, file |
| POST | `/api/chat` | JSON domain/question; resposta e citações |
| GET/POST | `/api/admin/users` | Listar/criar contas do tenant |
| DELETE | `/api/admin/users/{user}` | Desativar conta |
| GET | `/api/admin/audit` | Eventos do tenant |
| GET | `/metrics` | Métricas agregadas |

Exemplo PowerShell após iniciar o serviço:

```powershell
$base = 'http://127.0.0.1:8000'
$cred = Get-Credential -UserName admin -Message 'Senha local Atlas'
$body = @{tenant='demo'; user=$cred.UserName; password=$cred.GetNetworkCredential().Password} | ConvertTo-Json
$session = Invoke-RestMethod "$base/api/auth/login" -Method Post -ContentType 'application/json' -Body $body
Remove-Variable body,cred
$headers = @{Authorization="Bearer $($session.access_token)"}
Invoke-RestMethod "$base/api/domains" -Headers $headers
# Após indexar o manual pela interface:
Invoke-RestMethod "$base/api/chat" -Method Post -Headers $headers -ContentType 'application/json' -Body (@{domain='industrial';question='Quando substituir o filtro?'} | ConvertTo-Json)
Invoke-RestMethod "$base/api/auth/logout" -Method Post -Headers $headers
Remove-Variable session,headers
```

## 8. Segurança e dados

O servidor resolve tenant e papéis da conta, não de parâmetros arbitrários do cliente. ACL restringe domínio, papel e usuário quando configurado. O login tem limite local de dez tentativas por IP por minuto; não é proteção distribuída. Sessões locais expiram em uma hora. Auditoria HMAC é opcional e requer chave protegida e âncora externa para detectar truncamento. A interface mantém token em memória JavaScript.

Limitações: HTTP loopback, sem TLS da API, criptografia em repouso não garantida, sem SSO/MFA homologados, sem validação abrangente de prompt injection, sem pentest ou teste de carga concluído. Não expor publicamente. Usar dados fictícios. Não confundir isolamento testado com garantia absoluta contra vazamento.

Persistência: contas/sessões/auditoria em `data/mvp/accounts.db`, catálogo/chunks em `data/mvp/knowledge.db`. Outros módulos do núcleo podem manter dados próprios. Para cópia local, parar a aplicação e copiar o diretório de dados completo e configurações necessárias para destino protegido. Testar restauração em ambiente separado; não apagar bancos para solucionar falhas sem backup. Não há migração automática de catálogos antigos.

## 9. Infraestrutura

| Perfil | Componentes | Estado |
|---|---|---|
| MVP Local | FastAPI, HTML, SQLite, Ollama | Fluxo real industrial avaliado; demais domínios pendentes |
| Standard proposto | Docker Compose, Qdrant, Ollama, Prometheus, React | Componentes presentes; integração real pendente |
| Enterprise proposto | PostgreSQL contas, Keycloak/OIDC, Grafana, TLS, backup | Overlay experimental; homologação pendente |
| Mini/robótica | Núcleo original e módulos de hardware | Código preservado; hardware não homologado |

Arquivos: `Dockerfile`, `docker-compose.yml`, `deploy/090/compose.yml`, `deploy/090/backup.sh`, `deploy/090/restore.sh`, `config/prometheus080.yml`. O Compose serve API de plataforma, não necessariamente a página HTML MVP. O frontend React é executado separadamente. O overlay exige configuração de credenciais e certificados; PostgreSQL não substitui todo o catálogo SQLite. Backup fornecido cobre PostgreSQL, não recuperação integral.

Validação inicial de configuração (não equivale a executar serviços):

```powershell
docker compose config
docker compose -f docker-compose.yml -f deploy/090/compose.yml config
```

Para ambiente desconectado, preparar imagens, dependências e pesos em ambiente conectado, transferir com verificação de integridade e testar rede bloqueada. Offline-first não significa build offline nem proteção automática contra engenharia reversa. vLLM, alta disponibilidade, SSO/LDAP/MFA completos e proteção de distribuição são propostas, não entregas do MVP.

## 10. Testes e evidências

Grounding V4.1: 294 testes aprovados, 83,78% de cobertura global, 98% no grounding, 10,08 s e dois avisos. Inferência real industrial em Linux: 7 aprovados, 3 parciais (Q05, Q08, Q09), nenhum completamente reprovado; Q10 bloqueou a manipulação testada. Tempo total 398,44 s. Não é certificação de segurança nem release estável.

[Kit de homologação](docs/homologacao/README.md) · [Grounding](docs/GROUNDING.md) · [Débitos técnicos](docs/TECHNICAL_DEBT.md) · [Validação](docs/VALIDATION.md) · [Roadmap](docs/ROADMAP.md).

Execução histórica do MVP original: **223 aprovados, 0 falhas reportadas, 2,87 s; 3.301 instruções, 552 não cobertas, 2.749 cobertas (83,28%)**. O relatório arredonda para 83%. Taxa de aprovação de 100% da suíte não é cobertura de 100% nem certificação de segurança.

| Evidência | Resultado |
|---|---|
| `evidence/pytest_mvp.log` e `evidence/mvp-reteste.log` | Suíte local |
| `tests/test_mvp_web.py` | TestClient, SQLite real, embeddings e resposta simulados |
| `tests/test_consolidation.py` | Isolamento dos 13 perfis com embeddings simulados e cadeia de auditoria |
| `evidence/mvp-simulacao.log` e `evidence/mvp-simulacao.py` | Fluxo industrial determinístico, três respostas e uma ausência de evidência |
| `evidence/mvp-browser.log` | Tentativa de navegador bloqueada pelo ambiente |

Reproduzir testes em ambiente de desenvolvimento:

```powershell
py -3.11 -m venv .venv-test
.\.venv-test\Scripts\python.exe -m pip install -e '.[dev,enterprise,vector,reranker,hardening]'
.\.venv-test\Scripts\python.exe -m pytest -q --cov=atlas --cov-report=term-missing --cov-fail-under=80
```

Instalação exige acesso aos pacotes ou cache local. O limiar de 80% é o gate histórico, não a meta futura de 100%. Para medir branches adicionalmente, usar `--cov-branch`; não há resultado de branches homologado. `scripts/homologation.ps1` executa regressão e smoke check de Compose, não todos os gates. Os logs são evidências históricas, não nova execução desta revisão documental.

## 11. Estrutura e evolução

```text
atlas/
├── README.md                  # Este guia consolidado
├── README_ORIGINAL.md         # Visão original preservada
├── README_MVP.md              # Guia original do MVP
├── CHANGELOG.md
├── config/                    # Identidade, runtime e configuração
├── src/atlas/
│   ├── agent/ core/ mosaic/   # Núcleo cognitivo
│   ├── identity/ memory/      # Identidade e memória
│   ├── models/                # Model Router e runtime
│   ├── knowledge/             # Ingestão, índice e RAG
│   ├── domains/               # Registro de domínios
│   ├── interfaces/            # APIs e interface MVP
│   ├── security/              # Contas, políticas, OIDC e auditoria
│   └── robotics/ hardware/    # Integração física
├── integrations/atlas-web/frontend/
├── robotics/                  # Atlas Mini
├── deploy/090/                # Infraestrutura experimental
├── demo/                      # Manual fictício
├── scripts/                   # Inicialização e smoke checks
├── tests/                     # Regressão e integração local
├── evidence/                  # Logs e evidências
└── docs/                      # Arquitetura, constituição e roadmap
```

| Versão | Evolução |
|---|---|
| 0.6.0 | Correções runtime/SQLite, RAG híbrido, parsers, API e React |
| 0.7.0 | 13 domínios, catálogo, ACL, Qdrant e OCR opcionais |
| 0.8.0 | Contas, sessões, administração, auditoria e métricas |
| 0.9.0 | PostgreSQL, OIDC, resiliência e overlay de infraestrutura |
| 1.0.0-rc.1 | Configuração OIDC, bootstrap coerente, regressão |
| RC1 consolidada | Auditoria HMAC opcional, resiliência de embeddings, isolamento parametrizado |
| MVP Local | HTML integrado, script Windows e teste do fluxo demonstrativo |

Versão interna `1.0.0-rc.1` (normalizada em Python para `1.0.0rc1`). O Grounding V4.1 foi incorporado sem alteração da versão interna; este pacote acrescenta documentação e ferramentas de avaliação. A reconciliação com a branch main não foi realizada.

Documentação complementar: [0.6](README_060.md), [0.7](README_070.md), [0.8](README_080.md), [0.9](README_090.md), [RC1](README_RC1.md), [MVP](README_MVP.md), [gates consolidados](QUALITY_GATES_CONSOLIDATION.md), [constituição](docs/constitution/), [arquitetura](docs/architecture/), [roadmap original](docs/roadmap/).

## 12. Roadmap e critérios de aceite

Prioridade imediata: ampliar a homologação real para os 13 domínios, sem exigir infraestrutura Enterprise. Para máquinas sem espaço, propor modo CLOUD com provedor configurável e dados sintéticos, e modo DEMO explicitamente identificado como simulação. Manter modo LOCAL como opção privada. Nenhum desses novos modos foi implementado nesta revisão.

| Gate futuro | Critério verificável | Estado |
|---|---|---|
| HTTP Ollama | Contrato real simulado, erros e timeout | Matriz completa pendente |
| BGE-M3 / Qwen | Modelos reais e respostas verificadas | Industrial avaliado; demais pendentes |
| 13 domínios | 10 perguntas por domínio, 130 cenários, fontes e ausência de evidência | Pendente; não confundir com 13 testes de isolamento |
| Segurança | Cross-tenant, ACL, prompt injection, testes negativos | Parcial |
| Navegador/Windows | Login, upload, consulta e logout reais | Pendente |
| Offline | Bloqueio explícito de rede e operação após provisionamento | Pendente |
| Persistência | Reinicialização e restauração verificadas | Parcial |
| Cobertura | Meta de 100% de linhas e avaliação de branches | 83,78% de linhas registrada |
| Enterprise | PostgreSQL, Qdrant, SSO, TLS, backup, carga e observabilidade | Parcial/pendente |
| Release | Revisão de equipe, reconciliação main, evidências e aceite | Pendente |

Proposta de piloto: começar por indústria com documentos sintéticos, medir qualidade de resposta, referências corretas, latência e isolamento; ampliar aos demais setores após validação. Metas e SLAs comerciais devem ser acordados com clientes. Não publicar como versão estável antes dos critérios de aceite.

## 13. Solução de problemas

| Sintoma | Verificação |
|---|---|
| `py -3.11` não encontrado | Instalar Python 3.11 ou ajustar o ambiente conforme política local |
| Ollama indisponível / HTTP 503 | Conferir serviço, `/api/tags`, modelos e espaço |
| Falha em `-Offline` | Verificar dependências e modelos previamente instalados |
| HTTP 401 | Credenciais, expiração ou sessão revogada |
| HTTP 403 | Domínio/papel/ACL não autorizado |
| HTTP 413 | Arquivo excede 10 MiB |
| HTTP 422 | Formato, domínio, documento ou parâmetros inválidos |
| HTTP 429 | Limite local de login; aguardar janela de um minuto |
| PDF sem texto | OCR opcional e Tesseract; verificar qualidade da extração |
| Resposta incorreta | Conferir fontes, domínio e documento; registrar falha de avaliação |
| Porta 8000 ocupada | Identificar processo e ajustar porta conscientemente |
| Banco existente sem acesso | Preservar dados; revisar conta e procedimento de recuperação |

---

**Atlas IA — candidato de demonstração.** A documentação distingue implementação, simulação, homologação e proposta. O objetivo é evoluir uma base comum sem prometer capacidades ainda não demonstradas.
