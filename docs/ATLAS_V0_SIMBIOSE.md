# ATLAS.IA - Desenvolvimento em Simbiose

## Objetivo

Consolidar a V0 do ATLAS.IA para a fase de pre-incubacao,
preservando a identidade, a Constituicao e a arquitetura
original do projeto.

## Atlas original

Commit de referencia:
7fcb744fc7a83eb3bcdf263fabac4e15c8b0b9df

Componentes preservados:

- Atlas Core.
- Identidade e personalidade.
- Constituicao e principios.
- Atlas Memory.
- Mosaic.
- PolicyEngine.
- Atlas Azul e Atlas Vermelho.
- Robotica e documentacao institucional.

## Atlas Agent Harness

Contribuicao: Igor / IGOR-SciDATA.
Pull Request original: #3.
Branch original: dev/AtlasHarness.

Commit de referencia:
a5eb2a4cb742ec6419d458cf0cd6fb7dbba8f2d2

Localizacao:
integrations/atlas-harness/

Capacidades:

- Agent Loop.
- Tool Calling.
- Subagentes.
- Streaming.
- Compactacao de contexto.
- Automacao de navegador.
- Permissoes e ferramentas.
- Inferencia local via Ollama.

## Validacao inicial

- 16 testes automatizados aprovados.
- Servidor HTTP iniciado corretamente.
- API Bootstrap funcionando.
- Conversacao local com Gemma confirmada.
- Auditoria NPM sem vulnerabilidades reportadas.

A execucao real de ferramentas, automacao de navegador,
memoria entre sessoes e homologacao offline completa
permanecem como atividades de validacao.

## Estrategia de simbiose

O Atlas original e o Atlas Agent Harness permanecem
como componentes independentes nesta etapa.

A Constituicao representa a referencia ideologica
e institucional do desenvolvimento.

A futura integracao conectara identidade, memoria,
Mosaic, seguranca, governanca e capacidade operacional.

## Execucao do Harness

Requisitos: Node.js 22+, Ollama e modelo local.

    cd integrations/atlas-harness
    npm ci
    npm test
    npm run web

Interface:
http://127.0.0.1:4173

## Diretriz

Evoluir suas capacidades sem perder sua identidade.

ATLAS.IA - Inteligencia ao seu lado.
