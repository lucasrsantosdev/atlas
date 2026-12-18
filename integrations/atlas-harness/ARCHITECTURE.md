# Arquitetura do Atlas Agent Harness

**Projeto:** Atlas Agent Harness  
**Base:** workshop/artigo de Tejas Kumar, adaptados para inferÃªncia local via Ollama  
**DomÃ­nios:** coding, web, all, ou terminal-media

## 1. Objetivo e princÃ­pio

O harness mantÃ©m um Ãºnico loop de agente: envia pedido, histÃ³rico e schemas de ferramentas ao modelo; executa cada bloco tool_use pela fronteira do registry; devolve exatamente um tool_result por chamada; repete atÃ© terminar, pausar por limite ou falha. O modelo propÃµe aÃ§Ãµes. O harness controla ferramentas, permissÃµes, contexto, sessÃ£o e evidÃªncia.

O artigo desenvolve essa estrutura por etapas: loop, ferramentas, registry, limites, compactaÃ§Ã£o, fases e troca de domÃ­nio. No passo de browser, substitui arquivos/shell por ferramentas de navegaÃ§Ã£o e extraÃ§Ã£o, preservando o mesmo loop. Esta implementaÃ§Ã£o segue esse padrÃ£o, sem criar um router semÃ¢ntico paralelo. [Artigo do workshop](https://tej.as/blog/how-to-build-a-coding-agent-harness)

## 2. Transporte local

O modelo roda no Ollama pelo endpoint nativo http://localhost:11434/api/chat. O harness nÃ£o chama a Anthropic e nÃ£o depende do SDK Anthropic. A interface web envia `stream=true` e consome as linhas JSON do modelo; o CLI usa resposta completa (`stream=false`). O adaptador converte o histÃ³rico e os schemas do harness para o formato Ollama, e converte tool calls e mÃ©tricas de volta para o loop comum. As chamadas de inferÃªncia usam um dispatcher Undici dedicado com `headersTimeout: 0` e `bodyTimeout: 0`: o padrÃ£o de 300 segundos encerrava inferÃªncias locais lentas antes de o modelo responder. O cancelamento explÃ­cito da tarefa continua respeitado; as consultas auxiliares de modelo e status mantÃªm seus prÃ³prios limites curtos.

Ollama documenta mensagens, tool calling, imagens e opÃ§Ãµes de geraÃ§Ã£o para modelos compatÃ­veis. Cada inferÃªncia envia `options.num_ctx` com a janela-alvo efetiva e `options.num_predict: -1`, que remove o teto fixo de saÃ­da. A janela ainda Ã© finita; modelos e memÃ³ria disponÃ­veis podem limitar a janela que o servidor consegue carregar. O suporte a tools depende do modelo; o harness nÃ£o consegue obrigÃ¡-lo a gerar tool calls. [API nativa de chat do Ollama](https://docs.ollama.com/api/chat) Â· [Contexto do Ollama](https://docs.ollama.com/context-length)

## 3. Ciclo comum

1. Acrescentar o pedido ao histÃ³rico da sessÃ£o.
2. Enviar o prompt de sistema, histÃ³rico e schemas do domÃ­nio ativo ao Ollama. Na interface web, o texto chega incrementalmente e aparece enquanto o modelo gera a resposta.
3. Persistir a resposta completa do assistente.
4. Se vier tool_use, validar argumentos, aplicar aprovaÃ§Ã£o e executar as ferramentas registradas.
5. Enviar todos os resultados correspondentes em uma mensagem user e pedir a prÃ³xima decisÃ£o.
6. Se a resposta for final, verificar conclusÃ£o quando houver um verificador configurado.

O loop executa todos os blocos de ferramenta na ordem recebida. A prÃ³xima inferÃªncia ocorre depois que o lote inteiro retorna, como no workshop. O modelo deve agrupar apenas chamadas independentes; a descriÃ§Ã£o das ferramentas orienta essa escolha. No streaming, o parser reconstrÃ³i linhas JSON de texto, pensamento e chamadas de ferramenta. O Atlas sÃ³ processa uma chamada depois do evento final `done: true`; se o fluxo terminar incompleto, descarta a resposta e nÃ£o executa tool calls parciais. O texto visÃ­vel Ã© transmitido Ã  interface; blocos `thinking` nÃ£o sÃ£o expostos.

## 4. DomÃ­nios e ferramentas

### coding

- O prompt descreve o sistema operacional, arquitetura, versÃ£o do Node, shell concreto, diretÃ³rio de trabalho e regras de sintaxe sem enviar variÃ¡veis de ambiente.
- `list_files` e `read_file` inspecionam o workspace; `write_file` e `edit_file` alteram arquivos com aprovaÃ§Ã£o.
- `run_command` executa uma aÃ§Ã£o curta e retorna shell, diretÃ³rio, PID do processo de shell, estado, cÃ³digo de saÃ­da, stdout e stderr. Tem limite de 120 segundos e pede aprovaÃ§Ã£o.
- `start_process`, `list_processes`, `get_process_output` e `stop_process` administram servidores locais, watchers e REPLs. O modelo recebe um `process_id` UUID do Atlas separado do PID do sistema, estado `running/completed/failed/stopped`, cÃ³digo de saÃ­da, diretÃ³rio, tempo decorrido e saÃ­da incremental com cursor. Iniciar e parar pedem aprovaÃ§Ã£o; consulta de estado nÃ£o.
- run_phase opcional, usando o mesmo loop com histÃ³rico novo.

Os processos sÃ£o mantidos por workspace enquanto o CLI ou servidor web estiver em execuÃ§Ã£o. HÃ¡ limite de 10 processos simultÃ¢neos e histÃ³rico de atÃ© 40 processos por workspace/shell; cada processo conserva no mÃ¡ximo 80 mil caracteres recentes em atÃ© 100 eventos e o cursor permite buscar apenas saÃ­da nova. Ao encerrar normalmente o Atlas, os processos gerenciados sÃ£o parados. A saÃ­da e os comandos nÃ£o sÃ£o um sandbox de sistema operacional: shell aprovado ainda pode afetar outros caminhos do sistema.

As ferramentas de caminho bloqueiam `.env*`, `.git`, `node_modules` e `.agent-harness`; hÃ¡ exceÃ§Ãµes controladas para capturas de tela e imagens anexadas, e os caminhos continuam protegidos contra escapes lexicais e por link simbÃ³lico. No Windows, o terminal usa `powershell.exe`/Windows PowerShell, nÃ£o Bash nem `cmd.exe`; no Linux/macOS usa Bash. O prompt e o schema dizem isso explicitamente, e instruem o modelo a nÃ£o instalar mÃ³dulos da biblioteca padrÃ£o nem iniciar serviÃ§os com sintaxe de background.

### terminal-media

- `run_command`: um comando PowerShell ou Bash dentro do workspace, com aprovaÃ§Ã£o e validaÃ§Ã£o de diretÃ³rio.
- `view_image`: abre imagens do workspace para o modelo.

Este domÃ­nio expÃµe somente essas duas ferramentas e nÃ£o oferece `run_phase`. Se o acesso Ã  internet estiver desativado na interface web, o terminal tambÃ©m Ã© removido porque comandos arbitrÃ¡rios podem acessar a rede; nesse caso, resta `view_image`.

O domÃ­nio mÃ­nimo continua sem as ferramentas de gerenciamento de processos, para preservar o contrato de duas ferramentas. Para iniciar e acompanhar servidores de desenvolvimento, use o domÃ­nio `coding` ou `all`.

### web

- web_search: pesquisa DuckDuckGo usando HTML sem JavaScript; o adaptador e parser sÃ£o locais, sem chave ou daemon.
- web_open_page: busca texto de pÃ¡ginas pÃºblicas HTTP/HTTPS, sem executar scripts.
- browser_navigate: abre URL em janela Chromium visÃ­vel.
- browser_snapshot: retorna tÃ­tulo, URL, texto visÃ­vel e controles interativos.
- browser_click, browser_fill e browser_press: operam a pÃ¡gina apÃ³s aprovaÃ§Ã£o do usuÃ¡rio.
- browser_screenshot: salva PNG dentro de .agent-harness/screenshots.
- browser_close: fecha a janela preservando o perfil isolado.

Playwright controla Microsoft Edge no Windows quando disponÃ­vel e usa Chromium como fallback. MantÃ©m perfil persistente prÃ³prio em .agent-harness/browser-profile para autenticaÃ§Ã£o manual. A implementaÃ§Ã£o nÃ£o controla uma janela existente de Edge/Chrome. A busca consulta DuckDuckGo HTML diretamente, sem Docker, serviÃ§o auxiliar ou chave. O provedor recebe as consultas e pode limitar requisiÃ§Ãµes. [DuckDuckGo sem JavaScript](https://duckduckgo.com/duckduckgo-help-pages/features/non-javascript) Â· [Playwright](https://playwright.dev/)

Pesquisa HTTP valida URLs e redirects, rejeita credenciais, destinos locais/privados/reservados, limita redirecionamentos e tamanho de resposta. Browser Ã© mais permissivo para permitir pÃ¡ginas locais que o usuÃ¡rio pediu para abrir. ConteÃºdo de busca e pÃ¡ginas Ã© sempre dado nÃ£o confiÃ¡vel; o prompt proÃ­be tratar texto externo como instruÃ§Ã£o.

Use --domain=coding, --domain=web, --domain=all ou --domain=terminal-media. O padrÃ£o do CLI e da interface Ã© `all` (CÃ³digo + Web); sessÃµes existentes conservam o domÃ­nio salvo.

## 5. CompactaÃ§Ã£o e memÃ³ria de contexto

O histÃ³rico canÃ´nico completo permanece persistido em JSON. Antes de cada inferÃªncia, o harness cria uma cÃ³pia reduzida e estima tokens por caracteres. SÃ³ essa cÃ³pia vai ao modelo; checkpoints mantÃªm as mensagens originais para recuperar detalhes e medir o contrafactual sem compactaÃ§Ã£o.

O compactador estrutural integrado:

- preserva o pedido original, todas as instruÃ§Ãµes textuais do usuÃ¡rio e os trÃªs pares completos de ferramentas mais recentes;
- remove pares antigos somente em conjunto, sem deixar tool_use Ã³rfÃ£o;
- cria resumo factual com nome da ferramenta, caminho/URL/comando/consulta, erro e trecho de resultado; descarta prosa antiga do assistente quando hÃ¡ evidÃªncia das ferramentas;
- corta resultados individuais grandes antes de inseri-los no histÃ³rico.

O gatilho padrÃ£o Ã© 90.000 tokens estimados. Para cada inferÃªncia, a janela enviada Ã© o menor valor entre `--num-ctx`/janela-alvo e o teto do modelo lido em `/api/show`. O valor tambÃ©m vai ao Ollama como `options.num_ctx`, em vez de servir apenas como estimativa do Atlas. Uma margem de planejamento protege a estimativa de entrada, mas nÃ£o limita a saÃ­da enviada ao modelo. A entrada Ã© estimada por caracteres/4 e inclui system e schemas. Janelas maiores consomem mais memÃ³ria; o servidor pode recusar a configuraÃ§Ã£o se nÃ£o houver recursos suficientes. O contexto alocado pode ser conferido com `ollama ps`. [Context length do Ollama](https://docs.ollama.com/context-length) Â· [API nativa de chat](https://docs.ollama.com/api/chat)

Se o servidor rejeitar a chamada por excesso de contexto e `/api/ps` revelar uma janela menor, o Atlas atualiza o limite e refaz o orÃ§amento antes da prÃ³xima inferÃªncia. Essa recuperaÃ§Ã£o consome um ciclo, pois a chamada rejeitada jÃ¡ foi enviada.

O Atlas envia `num_predict: -1` ao Ollama por padrÃ£o, sem limite fixo de tokens por inferÃªncia. A geraÃ§Ã£o continua sujeita Ã  janela configurada e aos limites totais da tarefa (ciclos e tokens), que mantÃªm pausas retomÃ¡veis para evitar execuÃ§Ãµes interminÃ¡veis. Se o servidor encerrar uma resposta por limite de janela, o Atlas nÃ£o executa ferramentas de uma chamada truncada: salva o trecho, agenda continuaÃ§Ã£o e segue enquanto houver orÃ§amento da tarefa. `-1` remove o teto de geraÃ§Ã£o por chamada; nÃ£o torna contexto ou trabalho infinitos.

Esse compactador local Ã© determinÃ­stico, nÃ£o chama um segundo modelo e nÃ£o baixa pesos. Gzip pode economizar espaÃ§o em disco, mas o conteÃºdo teria de ser descompactado antes do envio; portanto, nÃ£o reduz tokens nem custo de inferÃªncia. NÃ£o usamos gzip como compactador do prompt.

### MediÃ§Ã£o de custo

Cada inferÃªncia registra tokens de entrada/saÃ­da reportados pelo Ollama. TambÃ©m soma uma estimativa do prompt completo antes da reduÃ§Ã£o e compara o custo de referÃªncia com/sem compactaÃ§Ã£o, mantendo a saÃ­da observada igual.

Por padrÃ£o, a referÃªncia usa Claude Haiku 5.5 sem cache: US$ 0,10 por milhÃ£o de tokens de entrada e US$ 0,50 por milhÃ£o de saÃ­da atÃ© 100K tokens de entrada por chamada; acima disso aplica fator 5. As tarifas podem ser configuradas pelo CLI. O uso local do Ollama nÃ£o gera cobranÃ§a de API; a referÃªncia nÃ£o Ã© uma cobranÃ§a real, nÃ£o inclui eletricidade, usa caracteres/4 no cenÃ¡rio sem compactaÃ§Ã£o e nÃ£o modela prompt caching. [Tarifas oficiais Claude](https://platform.claude.com/docs/en/about-claude/pricing)

## 6. Fases / subagentes

run_phase Ã© um worker completo com um histÃ³rico novo e apenas um brief delimitado; nÃ£o recebe o histÃ³rico do coordenador. O worker tem o mesmo registry/polÃ­tica do domÃ­nio e retorna uma nota factual com no mÃ¡ximo cinco linhas. NÃ£o escolhe a prÃ³xima ferramenta do coordenador e fases nÃ£o sÃ£o usadas para tarefas curtas.

Cada tentativa tem limite prÃ³prio padrÃ£o de seis chamadas e 60.000 tokens estimados. Se retornar pausada/falhar, o harness abre outra conversa vazia e concede exatamente uma nova tentativa, levando apenas o status/nota curta da tentativa anterior. Os contadores sÃ£o compartilhados com a tarefa principal, entÃ£o duas tentativas continuam limitadas pelo mÃ¡ximo global de 25 chamadas e 300.000 tokens. Eventos registram inÃ­cio/fim, tentativa e consumo.

O worker nÃ£o persiste seu histÃ³rico separado. Os checkpoints mantÃªm o histÃ³rico do coordenador e o orÃ§amento compartilhado; se o processo parar no meio da fase, a chamada pendente serÃ¡ reiniciada a partir do brief, podendo repetir efeitos jÃ¡ executados. Por isso o coordenador deve delegar partes independentes e o brief da repetiÃ§Ã£o manda inspecionar o workspace antes de refazer alteraÃ§Ãµes.

## 7. SessÃ£o, limites e aprovaÃ§Ãµes

- MÃ¡ximo padrÃ£o de 25 chamadas ao modelo e 300.000 tokens reportados/estimados por tarefa.
- Checkpoint da conversa e do orÃ§amento em .agent-harness/sessions.
- IDs invÃ¡lidos, falha de transporte e limites pausam com causa explÃ­cita. `max_tokens` agenda continuaÃ§Ã£o no ciclo seguinte sem executar chamadas parciais; ao esgotar os ciclos, salva a retomada e pausa.
- Falha transitÃ³ria de inferÃªncia tenta novamente uma vez, com backoff; sÃ³ reenvia o mesmo prompt, sem repetir ferramentas, e cada tentativa usa um passo do orÃ§amento.
- O checkpoint registra `pauseReason` e o Ãºltimo `lastFailure`, com cÃ³digo de transporte/status HTTP quando disponÃ­vel.
- AprovaÃ§Ã£o antes de escrita/ediÃ§Ã£o, shell, clique, preenchimento e teclas no browser.
- Resultados externos marcados como nÃ£o confiÃ¡veis.
- Sem ferramenta de apagar arquivos.

## 8. ConfiguraÃ§Ã£o e instalaÃ§Ã£o dos domÃ­nios web

Instalar a dependÃªncia Node e, se Edge nÃ£o estiver disponÃ­vel, o Chromium gerenciado:

    npm install
    npm run browser:install

Iniciar domÃ­nio web:

    node src/cli.mjs --workspace=. --domain=web --model=gemma4:e4b

## 9. Estado e evidÃªncia desta entrega

O cÃ³digo contÃ©m compactaÃ§Ã£o local determinÃ­stica, comparaÃ§Ã£o estimada de tokens/custos, pesquisa DuckDuckGo sem serviÃ§o auxiliar, leitura HTTP, automaÃ§Ã£o Playwright e respostas incrementais na interface web. Na implementaÃ§Ã£o anterior do streaming, `npm test` passou com 16 testes, sem falhas, e um smoke local com Ollama simulado confirmou o ciclo e a retomada SSE. Nas atualizaÃ§Ãµes de orÃ§amento de contexto/continuaÃ§Ã£o e preferÃªncias de ferramentas, passaram `node --check` nos arquivos JavaScript alterados e `git diff --check`. A suÃ­te automatizada e uma inferÃªncia com modelo de visÃ£o ainda precisam ser executadas para validar as mudanÃ§as mais recentes; nÃ£o foi feita inferÃªncia real nesta etapa.

PrÃ³ximos gates: repetir uma tarefa curta de cÃ³digo pela interface web com o modelo local; testar pesquisa e abertura de pÃ¡gina reais; abrir uma pÃ¡gina solicitada e confirmar que click/fill exigem aprovaÃ§Ã£o; criar um histÃ³rico longo e conferir preservaÃ§Ã£o de instruÃ§Ãµes, pares recentes e a separaÃ§Ã£o entre o histÃ³rico canÃ´nico e o prompt enviado.

LimitaÃ§Ãµes: o cenÃ¡rio sem compactaÃ§Ã£o Ã© estimado por caracteres/4 e custos sÃ£o equivalentes a uma tarifa de referÃªncia, nÃ£o cobranÃ§a real do Ollama. A busca HTML depende do DuckDuckGo e pode sofrer rate limit. O parser HTTP Ã© leve e nÃ£o roda JavaScript; pÃ¡ginas dinÃ¢micas usam Playwright. Modelos locais variam na seleÃ§Ã£o de ferramentas. A automaÃ§Ã£o usa um perfil Playwright separado, nÃ£o a sessÃ£o jÃ¡ aberta no Edge.

## 10. Interface web Atlas

A interface Ã© uma camada local sobre o mesmo `runAgent`, registry, `SessionStore`, domÃ­nios e polÃ­tica usados pelo CLI. `npm run web` inicia `src/web-server.mjs` em `127.0.0.1:4173`; arquivos estÃ¡ticos vÃªm de `public/`. O CLI continua sendo `npm start` e mantÃ©m seus argumentos anteriores.

O modo Chat chama o mesmo loop com somente `web_search` e `web_open_page`, atÃ© seis chamadas e sem `run_phase`; nÃ£o recebe ferramentas de escrita, shell ou browser. O modo Agente recebe o registry do domÃ­nio selecionado e `run_phase` habilitado. O domÃ­nio padrÃ£o Ã© `all`, incluindo CÃ³digo e Web/navegador. A lista de modelos Ã© consultada no endpoint local `/api/tags` do Ollama.

As trÃªs polÃ­ticas na barra do compositor sÃ£o: `selective` (somente ferramentas `askFirst`, padrÃ£o compatÃ­vel com o CLI), `each` (aprovaÃ§Ã£o por chamada) e `auto` (aprova chamadas registradas sem interromper o loop). O modo `auto` nÃ£o adiciona ferramentas nem pula validaÃ§Ã£o do dispatcher, polÃ­tica do domÃ­nio, checagem de workspace ou guard rails.

Projetos sÃ£o pastas absolutas registradas na configuraÃ§Ã£o local. Cada projeto usa `.agent-harness/sessions` sob seu workspace. A opÃ§Ã£o â€œSem projetoâ€ usa `%LOCALAPPDATA%/AtlasAgentHarness/workspaces/sem-projeto`; as configuraÃ§Ãµes ficam em `%LOCALAPPDATA%/AtlasAgentHarness/settings.json`. O modelo escolhido fica no `localStorage` do navegador.

Os eventos visÃ­veis refletem aÃ§Ãµes verificÃ¡veis do harness: inferÃªncia iniciada/concluÃ­da, cabeÃ§alhos recebidos, texto em geraÃ§Ã£o, ferramenta solicitada/executada, fase, aprovaÃ§Ã£o, falha, verificaÃ§Ã£o, orÃ§amento e compactaÃ§Ã£o. Para chamadas web, o Atlas registra o tempo atÃ© os cabeÃ§alhos, atÃ© o primeiro texto e atÃ© o fim da resposta; isso diferencia espera inicial de geraÃ§Ã£o lenta. A interface filtra blocos privados de `thinking`; ela mostra o texto da resposta e o progresso, nÃ£o cadeia de pensamento interna. Se o Ollama nÃ£o responder como `text/event-stream`, o cliente aceita uma resposta JSON completa como fallback, sem atualizaÃ§Ã£o incremental.

### Endpoints locais

- `GET /api/bootstrap`: configuraÃ§Ãµes, projetos, modelos e estado de conexÃ£o.
- `PUT /api/settings`, `POST /api/projects`: configuraÃ§Ãµes e pastas de projeto.
- `GET/POST /api/sessions`, `GET /api/sessions/:id`: sessÃµes no workspace selecionado.
- `POST /api/sessions/:id/messages`: inicia uma execuÃ§Ã£o em background.
- Mensagens aceitam atÃ© 3 imagens PNG/JPEG/WebP de atÃ© 5 MiB cada (15 MiB no total). O Atlas valida o tipo pelos bytes, grava os arquivos em `.agent-harness/uploads/<session-id>` e persiste sÃ³ referÃªncias leves na sessÃ£o. Os arquivos permanecem no workspace atÃ© serem removidos pelo usuÃ¡rio. O conteÃºdo binÃ¡rio Ã© materializado para a inferÃªncia seguinte do Ollama; modelos sem visÃ£o nÃ£o conseguem interpretar pixels.
- `GET /api/tasks/:id/events`: eventos SSE; `POST .../approval` responde a uma aprovaÃ§Ã£o; `POST .../cancel` cancela.

O servidor faz bind somente em loopback por padrÃ£o, valida o `Origin` contra os hosts/porta locais e limita o tamanho do corpo JSON. O modo Chat nÃ£o ganha acesso ao workspace por selecionar um projeto. A pesquisa continua enviando consultas ao DuckDuckGo e o conteÃºdo remoto Ã© tratado como dado nÃ£o confiÃ¡vel.

### Gargalos de execuÃ§Ã£o e tratamento

Os gargalos observados se dividem em cinco causas. **Ambiente ambÃ­guo:** o modelo podia emitir sintaxe Bash em Windows, escolher dependÃªncias inexistentes ou ignorar o diretÃ³rio ativo. O prompt agora injeta SO, arquitetura, versÃ£o Node, shell real, raiz do workspace e regras de sintaxe; cada schema explica duraÃ§Ã£o e escopo. **Comando longo no caminho sÃ­ncrono:** esperar servidor/watch no `run_command` consumia atÃ© 120 s e nÃ£o deixava um identificador consultÃ¡vel; os processos gerenciados separam iniciar, consultar e parar. **SaÃ­da ruidosa:** logs grandes podiam ocupar contexto e repetir-se; consultas de processo usam cursor e os resultados sÃ£o limitados pelo harness. **Limites do modelo:** suporte e qualidade de tool calling variam por modelo; o registry nÃ£o consegue converter texto de cÃ³digo em aÃ§Ãµes com garantia, e modelos sem visÃ£o nÃ£o interpretam imagens. A escolha de um modelo com tools/visÃ£o compatÃ­veis continua necessÃ¡ria. **Payload visual e contexto:** reenviar Base64 em todo turno seria caro; imagens sÃ£o materializadas somente quando necessÃ¡rias e uma vez por referÃªncia, com estimativa de tokens aproximada.

O prompt e os schemas deixam explÃ­citos o shell, workspace e aprovaÃ§Ã£o, mas o modelo ainda pode produzir chamadas semanticamente erradas. A recuperaÃ§Ã£o Ã© baseada em evidÃªncia: o erro e o cÃ³digo de saÃ­da retornam ao loop, chamadas sÃ£o validadas antes de execuÃ§Ã£o e aÃ§Ãµes destrutivas continuam sob aprovaÃ§Ã£o. Os resultados trazem PID, estado e cÃ³digos de saÃ­da para que o modelo corrija com base na evidÃªncia.

`run_command` continua adequado a comandos curtos e captura atÃ© 2 MiB do sistema; a prÃ³xima camada limita resultados de ferramentas a 12 mil caracteres para nÃ£o inundar o contexto. SaÃ­da extensa deve ser consultada por partes. `start_process` evita esperar 120 s por um servidor/watch e o cursor evita reenviar logs repetidos. O processo vive apenas enquanto o Atlas estiver aberto; ao fechar o Atlas, os processos gerenciados sÃ£o encerrados.

O anexo de imagem Ã© passado somente ao modelo e uma vez por referÃªncia; inferÃªncias posteriores recebem um aviso factual em vez de retransmitir os bytes. Para uma nova anÃ¡lise visual em outra mensagem, anexe a imagem novamente. Imagens maiores que 5 MiB, mais de trÃªs imagens por mensagem ou modelos sem visÃ£o nÃ£o sÃ£o suportados por esse caminho.

### PreferÃªncias opcionais do ciclo

O domÃ­nio `terminal-media` pode ser selecionado na barra do Agente e no CLI (`--domain=terminal-media`). Ele disponibiliza `run_command` e `view_image`, substitui o registry normal e nÃ£o expÃµe `run_phase`. O schema do terminal explica o shell concreto (Bash ou PowerShell), o workspace e a necessidade de aprovaÃ§Ã£o. As configuraÃ§Ãµes antigas `terminalMediaOnly` e `maxTokens` sÃ£o descartadas ao carregar o arquivo de preferÃªncias.

`view_image` aceita PNG, JPEG e WebP de atÃ© 5 MiB dentro do workspace; tambÃ©m permite `.agent-harness/screenshots`, mantendo a checagem de realpath para impedir que symlinks escapem da pasta. O resultado canÃ´nico guarda apenas caminho relativo, MIME e um identificador. Antes da inferÃªncia seguinte, o harness reabre o arquivo e materializa a imagem Base64 para a API nativa do Ollama. ApÃ³s uma resposta completa, o checkpoint marca a referÃªncia como enviada e as inferÃªncias seguintes recebem uma nota curta em vez de reenviar os bytes; se a resposta foi truncada, a imagem continua disponÃ­vel para a continuaÃ§Ã£o. O modelo pode chamar `view_image` de novo quando precisar rever os pixels. A chamada de imagem tem estimativa fixa de 1.024 tokens, aproximada e independente da resoluÃ§Ã£o; nÃ£o hÃ¡ redimensionamento automÃ¡tico. Exige modelo com visÃ£o. [API nativa de chat](https://docs.ollama.com/api/chat) Â· [Capacidade de visÃ£o](https://docs.ollama.com/capabilities/vision)

`settings.resendThinking` Ã© verdadeiro por padrÃ£o. Quando falso, `runAgent` remove blocos `thinking` e `redacted_thinking` somente da projeÃ§Ã£o do histÃ³rico enviada na prÃ³xima chamada; o histÃ³rico/checkpoint original nÃ£o Ã© alterado. A opÃ§Ã£o Ã© encaminhada tambÃ©m a workers quando fases estÃ£o habilitadas. A interface continua sem exibir pensamento privado.

### Controle de internet

`settings.internetAccess` Ã© habilitado por padrÃ£o. Ao desativar na UI, tarefas em andamento sÃ£o abortadas; o modo Chat recebe um registry vazio e nÃ£o pode pesquisar. No modo Agente, `web_search` e `web_open_page` nÃ£o sÃ£o registrados, `run_command` Ã© removido e o browser aceita navegaÃ§Ã£o apenas para `localhost`, `127.0.0.1` e `::1`; a rota do browser bloqueia requisiÃ§Ãµes HTTP(S) externas e service workers. O prÃ³prio endpoint do Ollama tambÃ©m deve apontar para loopback. Ativar novamente restaura as ferramentas para novas tarefas. O controle aplica-se aos modos Chat/Agente desta interface; nÃ£o configura firewall global do sistema operacional.

### EvidÃªncia e gate seguinte

A implementaÃ§Ã£o adiciona a UI estÃ¡tica, API local, persistÃªncia de sessÃµes por workspace, catÃ¡logo de modelos Ollama, seleÃ§Ã£o de domÃ­nio, controles de orÃ§amento e polÃ­ticas de aprovaÃ§Ã£o; a marca usada Ã© `public/assets/atlas-logo.png`. O CLI continua com `npm start`.

### ValidaÃ§Ã£o real do streaming na interface

Em 07/12/2026, foi concluÃ­do um teste manual na interface web com `gemma4:e4b` usando o pedido â€œExplique como funcionam os harnesses de IA e pesquise fontes recentes.â€ O modo Chat consultou a web, executou uma chamada `web_search`, recebeu cinco resultados e continuou a conversa com o modelo atÃ© entregar a resposta final. A sessÃ£o terminou como `completed`, em duas chamadas ao modelo e duas etapas, com 2.810 tokens reportados (1.101 de entrada e 1.709 de saÃ­da). O usuÃ¡rio confirmou que a resposta incremental funcionou corretamente na interface.

Esse teste confirma o caminho real de streaming, a continuaÃ§Ã£o apÃ³s o resultado de ferramenta e a entrega final no Chat. O arquivo da sessÃ£o guarda o resultado e os contadores de tokens, mas nÃ£o persiste os tempos de cabeÃ§alho/primeiro texto/fim; esses tempos sÃ£o emitidos como eventos de progresso durante a execuÃ§Ã£o. Portanto, este teste nÃ£o permite comparar numericamente o tempo atÃ© o primeiro texto nem medir reduÃ§Ã£o do tempo total. O prÃ³ximo gate Ã© validar uma tarefa curta no modo Agente e, se necessÃ¡rio, persistir essas mÃ©tricas para comparaÃ§Ã£o futura.


## 11. Agent Skills e integração MCP

O Skill System é uma camada adicional ao Tool Registry, não um substituto do Agent Loop:

- `discoverSkills` procura `SKILL.md` em `.claude/skills`, `.agents/skills`, `.atlas/skills`, `skills`, diretórios de usuário e caminhos configurados em `.atlas/skills.json`/`~/.atlas/skills.json`; também lê declarações `skills` nos manifests `.claude-plugin/plugin.json` e `.codex-plugin/plugin.json` do workspace.
- `parseSkill` valida YAML frontmatter (`name` e `description`), nome Agent Skills lowercase com hífens e preserva os metadados adicionais.
- `SkillRuntime` injeta um catálogo resumido, ativa instruções sob demanda, aceita `@skill-name` no CLI e na interface Web Agent e expõe leitura segura de recursos.
- As ferramentas `skill_activate`, `skill_list_resources`, `skill_read_resource` e `skill_creator_create` são registradas no Tool Registry compartilhado.
- `McpClientManager` usa o SDK oficial MCP para STDIO e Streamable HTTP, pagina `tools/list`, namespacing de ferramentas e ferramentas meta para resources/prompts.

A descoberta não carrega todos os corpos de Skills no prompt. O modelo recebe nome/descrição; `skill_activate` carrega o Markdown e `skill_read_resource` lê recursos sob demanda. Os recursos são confinados à pasta da Skill, symlinks externos são recusados, leituras textuais são limitadas a 512 KB e scripts não são executados automaticamente.

O cliente MCP lê configuração explícita em `~/.atlas/mcp.json` e `.atlas/mcp.json`. HTTP remoto exige HTTPS; HTTP em loopback é permitido. Ferramentas MCP exigem aprovação por padrão; somente nomes originais listados em `autoApproveTools` dispensam aprovação. Servidores STDIO executam com as permissões do usuário e devem ser tratados como código confiável. Conteúdo retornado por servidores é dado não confiável.

Limites atuais: hooks, slash commands, subagents e APIs específicas de hosts Claude/Codex ainda não têm adaptadores. O Skill Creator nativo fornece orientação e scaffold, mas o avaliador baseline/with-skill, métricas, viewer e otimização de gatilhos não foram recuperados nesta versão. Não declarar esses recursos como implementados. Consulte `docs/SKILLS_AND_MCP.md` para o estado operacional.
