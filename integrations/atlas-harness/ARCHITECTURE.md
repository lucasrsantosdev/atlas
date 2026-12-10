# Arquitetura do Atlas Agent Harness

**Projeto:** Atlas Agent Harness  
**Base:** workshop/artigo de Tejas Kumar, adaptados para inferência local via Ollama  
**Domínios:** coding, web, all, ou terminal-media

## 1. Objetivo e princípio

O harness mantém um único loop de agente: envia pedido, histórico e schemas de ferramentas ao modelo; executa cada bloco tool_use pela fronteira do registry; devolve exatamente um tool_result por chamada; repete até terminar, pausar por limite ou falha. O modelo propõe ações. O harness controla ferramentas, permissões, contexto, sessão e evidência.

O artigo desenvolve essa estrutura por etapas: loop, ferramentas, registry, limites, compactação, fases e troca de domínio. No passo de browser, substitui arquivos/shell por ferramentas de navegação e extração, preservando o mesmo loop. Esta implementação segue esse padrão, sem criar um router semântico paralelo. [Artigo do workshop](https://tej.as/blog/how-to-build-a-coding-agent-harness)

## 2. Transporte local

O modelo roda no Ollama pelo endpoint nativo http://localhost:11434/api/chat. O harness não chama a Anthropic e não depende do SDK Anthropic. A interface web envia `stream=true` e consome as linhas JSON do modelo; o CLI usa resposta completa (`stream=false`). O adaptador converte o histórico e os schemas do harness para o formato Ollama, e converte tool calls e métricas de volta para o loop comum. As chamadas de inferência usam um dispatcher Undici dedicado com `headersTimeout: 0` e `bodyTimeout: 0`: o padrão de 300 segundos encerrava inferências locais lentas antes de o modelo responder. O cancelamento explícito da tarefa continua respeitado; as consultas auxiliares de modelo e status mantêm seus próprios limites curtos.

Ollama documenta mensagens, tool calling, imagens e opções de geração para modelos compatíveis. Cada inferência envia `options.num_ctx` com a janela-alvo efetiva e `options.num_predict: -1`, que remove o teto fixo de saída. A janela ainda é finita; modelos e memória disponíveis podem limitar a janela que o servidor consegue carregar. O suporte a tools depende do modelo; o harness não consegue obrigá-lo a gerar tool calls. [API nativa de chat do Ollama](https://docs.ollama.com/api/chat) · [Contexto do Ollama](https://docs.ollama.com/context-length)

## 3. Ciclo comum

1. Acrescentar o pedido ao histórico da sessão.
2. Enviar o prompt de sistema, histórico e schemas do domínio ativo ao Ollama. Na interface web, o texto chega incrementalmente e aparece enquanto o modelo gera a resposta.
3. Persistir a resposta completa do assistente.
4. Se vier tool_use, validar argumentos, aplicar aprovação e executar as ferramentas registradas.
5. Enviar todos os resultados correspondentes em uma mensagem user e pedir a próxima decisão.
6. Se a resposta for final, verificar conclusão quando houver um verificador configurado.

O loop executa todos os blocos de ferramenta na ordem recebida. A próxima inferência ocorre depois que o lote inteiro retorna, como no workshop. O modelo deve agrupar apenas chamadas independentes; a descrição das ferramentas orienta essa escolha. No streaming, o parser reconstrói linhas JSON de texto, pensamento e chamadas de ferramenta. O Atlas só processa uma chamada depois do evento final `done: true`; se o fluxo terminar incompleto, descarta a resposta e não executa tool calls parciais. O texto visível é transmitido à interface; blocos `thinking` não são expostos.

## 4. Domínios e ferramentas

### coding

- list_files e read_file dentro do workspace.
- write_file e edit_file com aprovação.
- run_command com aprovação e diretório inicial dentro do workspace.
- run_phase opcional, usando o mesmo loop com histórico novo.

As ferramentas de caminho bloqueiam .env*, .git, node_modules e .agent-harness, além de impedir escapes lexicais e por link simbólico. Shell aprovado ainda pode afetar outros caminhos do sistema; não é sandbox de sistema operacional.

### terminal-media

- `run_command`: um comando PowerShell ou Bash dentro do workspace, com aprovação e validação de diretório.
- `view_image`: abre imagens do workspace para o modelo.

Este domínio expõe somente essas duas ferramentas e não oferece `run_phase`. Se o acesso à internet estiver desativado na interface web, o terminal também é removido porque comandos arbitrários podem acessar a rede; nesse caso, resta `view_image`.

### web

- web_search: pesquisa DuckDuckGo usando HTML sem JavaScript; o adaptador e parser são locais, sem chave ou daemon.
- web_open_page: busca texto de páginas públicas HTTP/HTTPS, sem executar scripts.
- browser_navigate: abre URL em janela Chromium visível.
- browser_snapshot: retorna título, URL, texto visível e controles interativos.
- browser_click, browser_fill e browser_press: operam a página após aprovação do usuário.
- browser_screenshot: salva PNG dentro de .agent-harness/screenshots.
- browser_close: fecha a janela preservando o perfil isolado.

Playwright controla Microsoft Edge no Windows quando disponível e usa Chromium como fallback. Mantém perfil persistente próprio em .agent-harness/browser-profile para autenticação manual. A implementação não controla uma janela existente de Edge/Chrome. A busca consulta DuckDuckGo HTML diretamente, sem Docker, serviço auxiliar ou chave. O provedor recebe as consultas e pode limitar requisições. [DuckDuckGo sem JavaScript](https://duckduckgo.com/duckduckgo-help-pages/features/non-javascript) · [Playwright](https://playwright.dev/)

Pesquisa HTTP valida URLs e redirects, rejeita credenciais, destinos locais/privados/reservados, limita redirecionamentos e tamanho de resposta. Browser é mais permissivo para permitir páginas locais que o usuário pediu para abrir. Conteúdo de busca e páginas é sempre dado não confiável; o prompt proíbe tratar texto externo como instrução.

Use --domain=coding, --domain=web, --domain=all ou --domain=terminal-media. O padrão do CLI e da interface é `all` (Código + Web); sessões existentes conservam o domínio salvo.

## 5. Compactação e memória de contexto

O histórico canônico completo permanece persistido em JSON. Antes de cada inferência, o harness cria uma cópia reduzida e estima tokens por caracteres. Só essa cópia vai ao modelo; checkpoints mantêm as mensagens originais para recuperar detalhes e medir o contrafactual sem compactação.

O compactador estrutural integrado:

- preserva o pedido original, todas as instruções textuais do usuário e os três pares completos de ferramentas mais recentes;
- remove pares antigos somente em conjunto, sem deixar tool_use órfão;
- cria resumo factual com nome da ferramenta, caminho/URL/comando/consulta, erro e trecho de resultado; descarta prosa antiga do assistente quando há evidência das ferramentas;
- corta resultados individuais grandes antes de inseri-los no histórico.

O gatilho padrão é 90.000 tokens estimados. Para cada inferência, a janela enviada é o menor valor entre `--num-ctx`/janela-alvo e o teto do modelo lido em `/api/show`. O valor também vai ao Ollama como `options.num_ctx`, em vez de servir apenas como estimativa do Atlas. Uma margem de planejamento protege a estimativa de entrada, mas não limita a saída enviada ao modelo. A entrada é estimada por caracteres/4 e inclui system e schemas. Janelas maiores consomem mais memória; o servidor pode recusar a configuração se não houver recursos suficientes. O contexto alocado pode ser conferido com `ollama ps`. [Context length do Ollama](https://docs.ollama.com/context-length) · [API nativa de chat](https://docs.ollama.com/api/chat)

Se o servidor rejeitar a chamada por excesso de contexto e `/api/ps` revelar uma janela menor, o Atlas atualiza o limite e refaz o orçamento antes da próxima inferência. Essa recuperação consome um ciclo, pois a chamada rejeitada já foi enviada.

O Atlas envia `num_predict: -1` ao Ollama por padrão, sem limite fixo de tokens por inferência. A geração continua sujeita à janela configurada e aos limites totais da tarefa (ciclos e tokens), que mantêm pausas retomáveis para evitar execuções intermináveis. Se o servidor encerrar uma resposta por limite de janela, o Atlas não executa ferramentas de uma chamada truncada: salva o trecho, agenda continuação e segue enquanto houver orçamento da tarefa. `-1` remove o teto de geração por chamada; não torna contexto ou trabalho infinitos.

Esse compactador local é determinístico, não chama um segundo modelo e não baixa pesos. Gzip pode economizar espaço em disco, mas o conteúdo teria de ser descompactado antes do envio; portanto, não reduz tokens nem custo de inferência. Não usamos gzip como compactador do prompt.

### Medição de custo

Cada inferência registra tokens de entrada/saída reportados pelo Ollama. Também soma uma estimativa do prompt completo antes da redução e compara o custo de referência com/sem compactação, mantendo a saída observada igual.

Por padrão, a referência usa Claude Haiku 5.5 sem cache: US$ 0,10 por milhão de tokens de entrada e US$ 0,50 por milhão de saída até 100K tokens de entrada por chamada; acima disso aplica fator 5. As tarifas podem ser configuradas pelo CLI. O uso local do Ollama não gera cobrança de API; a referência não é uma cobrança real, não inclui eletricidade, usa caracteres/4 no cenário sem compactação e não modela prompt caching. [Tarifas oficiais Claude](https://platform.claude.com/docs/en/about-claude/pricing)

## 6. Fases / subagentes

run_phase é um worker completo com um histórico novo e apenas um brief delimitado; não recebe o histórico do coordenador. O worker tem o mesmo registry/política do domínio e retorna uma nota factual com no máximo cinco linhas. Não escolhe a próxima ferramenta do coordenador e fases não são usadas para tarefas curtas.

Cada tentativa tem limite próprio padrão de seis chamadas e 60.000 tokens estimados. Se retornar pausada/falhar, o harness abre outra conversa vazia e concede exatamente uma nova tentativa, levando apenas o status/nota curta da tentativa anterior. Os contadores são compartilhados com a tarefa principal, então duas tentativas continuam limitadas pelo máximo global de 25 chamadas e 300.000 tokens. Eventos registram início/fim, tentativa e consumo.

O worker não persiste seu histórico separado. Os checkpoints mantêm o histórico do coordenador e o orçamento compartilhado; se o processo parar no meio da fase, a chamada pendente será reiniciada a partir do brief, podendo repetir efeitos já executados. Por isso o coordenador deve delegar partes independentes e o brief da repetição manda inspecionar o workspace antes de refazer alterações.

## 7. Sessão, limites e aprovações

- Máximo padrão de 25 chamadas ao modelo e 300.000 tokens reportados/estimados por tarefa.
- Checkpoint da conversa e do orçamento em .agent-harness/sessions.
- IDs inválidos, falha de transporte e limites pausam com causa explícita. `max_tokens` agenda continuação no ciclo seguinte sem executar chamadas parciais; ao esgotar os ciclos, salva a retomada e pausa.
- Falha transitória de inferência tenta novamente uma vez, com backoff; só reenvia o mesmo prompt, sem repetir ferramentas, e cada tentativa usa um passo do orçamento.
- O checkpoint registra `pauseReason` e o último `lastFailure`, com código de transporte/status HTTP quando disponível.
- Aprovação antes de escrita/edição, shell, clique, preenchimento e teclas no browser.
- Resultados externos marcados como não confiáveis.
- Sem ferramenta de apagar arquivos.

## 8. Configuração e instalação dos domínios web

Instalar a dependência Node e, se Edge não estiver disponível, o Chromium gerenciado:

    npm install
    npm run browser:install

Iniciar domínio web:

    node src/cli.mjs --workspace=. --domain=web --model=gemma4:e4b

## 9. Estado e evidência desta entrega

O código contém compactação local determinística, comparação estimada de tokens/custos, pesquisa DuckDuckGo sem serviço auxiliar, leitura HTTP, automação Playwright e respostas incrementais na interface web. Na implementação anterior do streaming, `npm test` passou com 16 testes, sem falhas, e um smoke local com Ollama simulado confirmou o ciclo e a retomada SSE. Nas atualizações de orçamento de contexto/continuação e preferências de ferramentas, passaram `node --check` nos arquivos JavaScript alterados e `git diff --check`. A suíte automatizada e uma inferência com modelo de visão ainda precisam ser executadas para validar as mudanças mais recentes; não foi feita inferência real nesta etapa.

Próximos gates: repetir uma tarefa curta de código pela interface web com o modelo local; testar pesquisa e abertura de página reais; abrir uma página solicitada e confirmar que click/fill exigem aprovação; criar um histórico longo e conferir preservação de instruções, pares recentes e a separação entre o histórico canônico e o prompt enviado.

Limitações: o cenário sem compactação é estimado por caracteres/4 e custos são equivalentes a uma tarifa de referência, não cobrança real do Ollama. A busca HTML depende do DuckDuckGo e pode sofrer rate limit. O parser HTTP é leve e não roda JavaScript; páginas dinâmicas usam Playwright. Modelos locais variam na seleção de ferramentas. A automação usa um perfil Playwright separado, não a sessão já aberta no Edge.

## 10. Interface web Atlas

A interface é uma camada local sobre o mesmo `runAgent`, registry, `SessionStore`, domínios e política usados pelo CLI. `npm run web` inicia `src/web-server.mjs` em `127.0.0.1:4173`; arquivos estáticos vêm de `public/`. O CLI continua sendo `npm start` e mantém seus argumentos anteriores.

O modo Chat chama o mesmo loop com somente `web_search` e `web_open_page`, até seis chamadas e sem `run_phase`; não recebe ferramentas de escrita, shell ou browser. O modo Agente recebe o registry do domínio selecionado e `run_phase` habilitado. O domínio padrão é `all`, incluindo Código e Web/navegador. A lista de modelos é consultada no endpoint local `/api/tags` do Ollama.

As três políticas na barra do compositor são: `selective` (somente ferramentas `askFirst`, padrão compatível com o CLI), `each` (aprovação por chamada) e `auto` (aprova chamadas registradas sem interromper o loop). O modo `auto` não adiciona ferramentas nem pula validação do dispatcher, política do domínio, checagem de workspace ou guard rails.

Projetos são pastas absolutas registradas na configuração local. Cada projeto usa `.agent-harness/sessions` sob seu workspace. A opção “Sem projeto” usa `%LOCALAPPDATA%/AtlasAgentHarness/workspaces/sem-projeto`; as configurações ficam em `%LOCALAPPDATA%/AtlasAgentHarness/settings.json`. O modelo escolhido fica no `localStorage` do navegador.

Os eventos visíveis refletem ações verificáveis do harness: inferência iniciada/concluída, cabeçalhos recebidos, texto em geração, ferramenta solicitada/executada, fase, aprovação, falha, verificação, orçamento e compactação. Para chamadas web, o Atlas registra o tempo até os cabeçalhos, até o primeiro texto e até o fim da resposta; isso diferencia espera inicial de geração lenta. A interface filtra blocos privados de `thinking`; ela mostra o texto da resposta e o progresso, não cadeia de pensamento interna. Se o Ollama não responder como `text/event-stream`, o cliente aceita uma resposta JSON completa como fallback, sem atualização incremental.

### Endpoints locais

- `GET /api/bootstrap`: configurações, projetos, modelos e estado de conexão.
- `PUT /api/settings`, `POST /api/projects`: configurações e pastas de projeto.
- `GET/POST /api/sessions`, `GET /api/sessions/:id`: sessões no workspace selecionado.
- `POST /api/sessions/:id/messages`: inicia uma execução em background.
- `GET /api/tasks/:id/events`: eventos SSE; `POST .../approval` responde a uma aprovação; `POST .../cancel` cancela.

O servidor faz bind somente em loopback por padrão, valida o `Origin` contra os hosts/porta locais e limita o tamanho do corpo JSON. O modo Chat não ganha acesso ao workspace por selecionar um projeto. A pesquisa continua enviando consultas ao DuckDuckGo e o conteúdo remoto é tratado como dado não confiável.

### Preferências opcionais do ciclo

O domínio `terminal-media` pode ser selecionado na barra do Agente e no CLI (`--domain=terminal-media`). Ele disponibiliza `run_command` e `view_image`, substitui o registry normal e não expõe `run_phase`. O schema do terminal explica o shell concreto (Bash ou PowerShell), o workspace e a necessidade de aprovação. As configurações antigas `terminalMediaOnly` e `maxTokens` são descartadas ao carregar o arquivo de preferências.

`view_image` aceita PNG, JPEG e WebP de até 5 MiB dentro do workspace; também permite `.agent-harness/screenshots`, mantendo a checagem de realpath para impedir que symlinks escapem da pasta. O resultado canônico guarda apenas caminho relativo, MIME e um identificador. Antes da inferência seguinte, o harness reabre o arquivo e materializa a imagem Base64 para a API nativa do Ollama. Após uma resposta completa, o checkpoint marca a referência como enviada e as inferências seguintes recebem uma nota curta em vez de reenviar os bytes; se a resposta foi truncada, a imagem continua disponível para a continuação. O modelo pode chamar `view_image` de novo quando precisar rever os pixels. A chamada de imagem tem estimativa fixa de 1.024 tokens, aproximada e independente da resolução; não há redimensionamento automático. Exige modelo com visão. [API nativa de chat](https://docs.ollama.com/api/chat) · [Capacidade de visão](https://docs.ollama.com/capabilities/vision)

`settings.resendThinking` é verdadeiro por padrão. Quando falso, `runAgent` remove blocos `thinking` e `redacted_thinking` somente da projeção do histórico enviada na próxima chamada; o histórico/checkpoint original não é alterado. A opção é encaminhada também a workers quando fases estão habilitadas. A interface continua sem exibir pensamento privado.

### Controle de internet

`settings.internetAccess` é habilitado por padrão. Ao desativar na UI, tarefas em andamento são abortadas; o modo Chat recebe um registry vazio e não pode pesquisar. No modo Agente, `web_search` e `web_open_page` não são registrados, `run_command` é removido e o browser aceita navegação apenas para `localhost`, `127.0.0.1` e `::1`; a rota do browser bloqueia requisições HTTP(S) externas e service workers. O próprio endpoint do Ollama também deve apontar para loopback. Ativar novamente restaura as ferramentas para novas tarefas. O controle aplica-se aos modos Chat/Agente desta interface; não configura firewall global do sistema operacional.

### Evidência e gate seguinte

A implementação adiciona a UI estática, API local, persistência de sessões por workspace, catálogo de modelos Ollama, seleção de domínio, controles de orçamento e políticas de aprovação; a marca usada é `public/assets/atlas-logo.png`. O CLI continua com `npm start`.

### Validação real do streaming na interface

Em 07/12/2026, foi concluído um teste manual na interface web com `gemma4:e4b` usando o pedido “Explique como funcionam os harnesses de IA e pesquise fontes recentes.” O modo Chat consultou a web, executou uma chamada `web_search`, recebeu cinco resultados e continuou a conversa com o modelo até entregar a resposta final. A sessão terminou como `completed`, em duas chamadas ao modelo e duas etapas, com 2.810 tokens reportados (1.101 de entrada e 1.709 de saída). O usuário confirmou que a resposta incremental funcionou corretamente na interface.

Esse teste confirma o caminho real de streaming, a continuação após o resultado de ferramenta e a entrega final no Chat. O arquivo da sessão guarda o resultado e os contadores de tokens, mas não persiste os tempos de cabeçalho/primeiro texto/fim; esses tempos são emitidos como eventos de progresso durante a execução. Portanto, este teste não permite comparar numericamente o tempo até o primeiro texto nem medir redução do tempo total. O próximo gate é validar uma tarefa curta no modo Agente e, se necessário, persistir essas métricas para comparação futura.
