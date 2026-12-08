<div align="center">
  <img src="public/assets/atlas-logo.png" alt="Atlas IA — Inteligência ao seu lado" width="560">
  <h1>Atlas Agent Harness</h1>
  <p>Um loop de agente local, explícito e verificável — com Chat, ferramentas, browser e CLI.</p>
</div>

<p align="center">
  <img alt="Node.js 22+" src="https://img.shields.io/badge/Node.js-22%2B-43853d?style=flat-square&logo=nodedotjs&logoColor=white">
  <img alt="JavaScript ES modules" src="https://img.shields.io/badge/JavaScript-ES%20Modules-f0db4f?style=flat-square&logo=javascript&logoColor=222">
  <img alt="Ollama local models" src="https://img.shields.io/badge/Models-Ollama%20local-111?style=flat-square&logo=ollama&logoColor=white">
  <img alt="Playwright browser automation" src="https://img.shields.io/badge/Browser-Playwright-2e9d75?style=flat-square&logo=playwright&logoColor=white">
  <img alt="Local first" src="https://img.shields.io/badge/Local--first-Offline%20option-08a99b?style=flat-square">
  <img alt="Atlas Agent Harness v0.1.0" src="https://img.shields.io/badge/ATLAS-Agent%20Harness%20v0.1.0-0879c9?style=flat-square">
</p>

<p align="center">
  <a href="#começar">Começar</a> · <a href="#como-o-loop-funciona">Arquitetura</a> · <a href="#chat-agente-e-domínios">Chat e Agente</a> · <a href="#configuração">Configuração</a>
</p>

## O que é

O Atlas Agent Harness é uma aplicação local para conversar com modelos do Ollama e deixá-los executar tarefas por meio de ferramentas explícitas. O modelo propõe a próxima ação; o harness valida schema e domínio, aplica aprovações, executa a ferramenta e devolve o resultado ao modelo.

A interface web e o CLI usam o mesmo loop. O histórico, os limites, as ferramentas e os checkpoints ficam sob controle do harness. Não há SDK da Anthropic, serviço de agente em nuvem ou Docker.

## Começar

**Requisitos:** Node.js 22+, Ollama em execução e um modelo instalado. Para browser, use Microsoft Edge ou instale o Chromium do Playwright.

```powershell
npm install
npm run web
```

Abra <http://127.0.0.1:4173>. A lista de modelos é carregada do Ollama local. Para usar o CLI:

```powershell
npm start -- --workspace=. --model=gemma4:e4b
```

Sem `--domain`, o Agente habilita **Código + Web**. Para restringir o CLI: `--domain=coding`, `--domain=web` ou `--domain=all`.

### Modelo recomendado

Para começar, recomendamos **`gemma4:e4b`** no Ollama. Foi o modelo usado nos testes práticos deste harness e, em um teste, executou chamadas de ferramentas para criar um gerenciador de tarefas funcional. O suporte a tool calling varia entre modelos; confirme que o modelo esteja instalado e selecione-o na interface ou no CLI.

Baixe-o com `ollama pull gemma4:e4b`. O comando do CLI acima já mostra como escolher esse modelo.

## Como o loop funciona

<p align="center">
  <img src="docs/assets/agent-loop.gif" alt="Diagrama animado do loop do Atlas: pedido, contexto, modelo, ferramentas, resultado e nova inferência" width="100%">
</p>

<p align="center"><a href="docs/agent-loop.html">Abrir a animação do fluxo</a> · <a href="ARCHITECTURE.md">Ler a arquitetura completa</a></p>

O desenho mostra o caminho normal de uma chamada de ferramenta:

1. **Pedido e estado:** o Atlas guarda a conversa e o workspace na sessão. O prompt de sistema, as mensagens e os schemas ativos formam a entrada de cada chamada.
2. **Inferência local:** `runAgent` envia esse contexto ao endpoint Messages compatível do Ollama. A resposta pode ser texto final ou um ou mais `tool_use`.
3. **Fronteira de execução:** cada chamada passa pelo registry. O harness valida o nome e os argumentos, aplica o domínio e pede aprovação quando a política exigir.
4. **Resultado e continuidade:** a ferramenta roda no executor registrado. O Atlas grava o resultado como `tool_result` e o devolve ao modelo; o loop continua com a evidência da execução.
5. **Saída:** quando o modelo termina, a sessão recebe o estado final ou pausado. O verificador independente é um ponto opcional do loop e precisa ser configurado pelo chamador; a UI atual não declara uma verificação automática universal.

### Contexto e tarefas maiores

O histórico canônico permanece salvo na sessão. Quando o prompt cresce, o compactador local monta uma cópia menor para a próxima inferência, mantendo instruções essenciais e pares recentes de chamada/resultado. O gatilho padrão é 90 mil tokens estimados. Antes de cada chamada, o Atlas limita a janela-alvo ao menor valor entre a configuração local, o teto informado pelo modelo (`/api/show`) e, quando disponível, o contexto carregado (`/api/ps`).

O campo **Janela-alvo do Ollama** é um limite para o orçamento do Atlas; ele não configura o servidor Ollama. O endpoint Messages compatível não aceita `num_ctx` no corpo da requisição. Configure a janela no app/servidor Ollama ou com `OLLAMA_CONTEXT_LENGTH`, e confira o valor efetivamente carregado com `ollama ps`. O Atlas reserva espaço para saída e margem de segurança dentro da janela observada, reduzindo `max_tokens` da chamada se necessário. [Compatibilidade Anthropic do Ollama](https://docs.ollama.com/api/anthropic-compatibility) · [Tamanho de contexto do Ollama](https://docs.ollama.com/context-length)

Se uma inferência terminar com `max_tokens`, o Atlas registra o texto parcial visível e uma instrução interna de continuação, descarta todas as chamadas de ferramenta daquela resposta e usa outro ciclo para continuar. Repetições preservam o texto completo na sessão, mas enviam ao modelo somente a cauda recente do trecho parcial, além do estado relevante. O ciclo só conclui quando o modelo terminar normalmente; se os ciclos ou o orçamento total acabarem, a sessão pausa com o ponto de retomada salvo. Uma resposta truncada nunca conta como conclusão.

Para tarefas maiores, `run_phase` inicia um worker com contexto novo e um brief curto. Ele usa as mesmas ferramentas e o mesmo orçamento global, pode ter uma repetição e devolve uma nota curta ao coordenador. Fases são uma opção do loop; não viram um DAG nem escolhem todas as ações antecipadamente.

## Chat, Agente e domínios

| Modo | Ferramentas disponíveis | Uso |
|---|---|---|
| **Chat** | Pesquisa e leitura de páginas públicas | Conversar e pesquisar sem acesso aos arquivos do projeto ou ao shell. |
| **Agente — Código + Web** | Arquivos, comandos, pesquisa web e browser | Padrão para tarefas que podem combinar implementação e navegação. |
| **Agente — Só código** | Arquivos e comandos | Implementação dentro do workspace escolhido. |
| **Agente — Só Web** | Pesquisa e browser | Pesquisa ou automação de páginas. |

O Agente oferece três políticas de aprovação: **Só o necessário** (pede nas ferramentas marcadas), **Perguntar em cada ação** e **Aprovar tudo**. O último modo só aceita chamadas já registradas e continua sujeito ao dispatcher e às validações do harness. O limite padrão é 25 chamadas ao modelo e pode ser ajustado por tarefa.

### Desativar a internet

Em **Configurações → Permitir acesso à internet**, desmarque a opção para aplicar o modo offline à interface:

- Chat deixa de receber ferramentas web.
- O Agente deixa de receber pesquisa e execução de shell.
- O browser aceita somente páginas em `localhost`/loopback e bloqueia requisições externas.
- Tarefas em andamento são interrompidas; o Ollama precisa estar neste computador.

Isso limita as ferramentas do Atlas. Não configura o firewall do Windows nem restringe outros programas. O modo offline vale para Chat e Agente da interface web; o CLI mantém sua configuração própria.

### Opções de ferramentas do Agente

Em **Configurações**, o **modo enxuto** é opcional e vem desativado para manter o ciclo padrão. Quando ligado, substitui as ferramentas do domínio selecionado por apenas `run_command` (terminal Bash no Linux/macOS ou PowerShell no Windows) e `view_image`. O modelo pode editar e verificar arquivos pelo terminal; `run_phase` não é oferecida nesse modo. Se o acesso à internet estiver desativado, a proteção existente também remove o terminal, deixando apenas a visualização de imagens.

`view_image` lê uma imagem local PNG, JPEG ou WebP dentro do workspace (também aceita capturas do Atlas em `.agent-harness/screenshots`) e a envia uma única vez como entrada visual na inferência seguinte. O arquivo não é copiado em base64 para o histórico da sessão. O limite é 5 MiB; imagens maiores precisam ser reduzidas pelo usuário. A estimativa de contexto reserva 1.024 tokens por imagem, como aproximação; a quantidade efetiva depende do modelo. É necessário selecionar um modelo com visão; modelos somente de texto não conseguem analisar pixels. O formato de imagem Base64 no endpoint Messages do Ollama é documentado [aqui](https://docs.ollama.com/api/anthropic-compatibility#endpoints).

A opção **Reenviar blocos thinking entre inferências** vem ativada para preservar o comportamento atual. Ao desativá-la, o Atlas remove blocos `thinking`/`redacted_thinking` apenas da cópia enviada ao modelo; o checkpoint canônico permanece intacto. Essa opção não expõe nem mostra cadeia de pensamento na interface.

## Projetos e dados locais

Adicione uma pasta para usar como workspace. As conversas desse projeto ficam em `.agent-harness/sessions` dentro da pasta. Conversas **Sem projeto** usam um workspace próprio em `%LOCALAPPDATA%\AtlasAgentHarness\workspaces\sem-projeto`.

Preferências da aplicação ficam em `%LOCALAPPDATA%\AtlasAgentHarness\settings.json`; a seleção de modelo fica no armazenamento local do navegador. O browser do Playwright usa um perfil separado e não assume a sessão de uma janela já aberta.

## Ferramentas e limites

- **Código:** listar, ler, criar e editar arquivos no workspace; executar comandos sujeitos a aprovação e limite do workspace.
- **Pesquisa:** `web_search` usa o adaptador HTML do DuckDuckGo; `web_open_page` lê texto de páginas públicas sem executar JavaScript.
- **Browser:** Playwright automatiza uma janela e perfil próprios. Cliques, preenchimentos e teclas podem exigir aprovação.
- **Sessões:** histórico e resultados são persistidos; a UI transmite progresso e texto gerado por eventos SSE. Chamadas de ferramenta só são executadas após o fluxo terminar e os argumentos completos serem validados.
- **Limites:** padrão de 25 chamadas e orçamento de tokens por tarefa; falhas, truncamentos e pausas ficam registrados.

O shell aprovado não é um sandbox do sistema operacional. O conteúdo de páginas e resultados web é tratado como dado não confiável. Modelos locais variam no suporte a tool calling; o harness não pode obrigar um modelo a pedir ferramentas.

## Tecnologias

Node.js e JavaScript ES modules executam o servidor e o loop; Ollama fornece inferência local pelo endpoint Messages compatível; Playwright controla o browser; HTML, CSS, JavaScript e Server-Sent Events formam a interface. A pesquisa web é implementada no próprio projeto, sem chave ou serviço auxiliar.

## Mais detalhes

- [Arquitetura do harness](ARCHITECTURE.md)
- [Código-fonte da animação do loop](docs/agent-loop.html)
- [Artigo do workshop que inspirou o loop](https://tej.as/blog/how-to-build-a-coding-agent-harness)
- [Compatibilidade Messages e tool calling do Ollama](https://docs.ollama.com/api/anthropic-compatibility)
- [Playwright](https://playwright.dev/)

O Atlas adapta a estrutura incremental do workshop ao Ollama local: um loop único, registry com schemas e executores, limites, aprovações, compactação e fases. O workshop usa o SDK Anthropic e a API de compactação do Claude; este projeto envia requisições locais e faz compactação estrutural no próprio harness.
