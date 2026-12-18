# Agent Skills e MCP no Atlas

## Agent Skills

O Atlas descobre diretÃ³rios `SKILL.md` nos caminhos `.claude/skills`, `.agents/skills`, `.atlas/skills` e `skills` do projeto, alÃ©m dos diretÃ³rios equivalentes do usuÃ¡rio e dos caminhos em `.atlas/skills.json` e `~/.atlas/skills.json`. SÃ£o aceitos caminhos para uma Skill individual ou para uma coleÃ§Ã£o de Skills. Manifestos de plugins Claude/Codex podem declarar diretÃ³rios de Skills.

O frontmatter YAML exige `name` e `description`. O catÃ¡logo Ã© injetado no prompt do agente. O modelo pode ativar uma Skill por `@nome-da-skill` ou pela ferramenta `skill_activate`; a ativaÃ§Ã£o carrega as instruÃ§Ãµes completas e o inventÃ¡rio dos recursos. `skill_list_resources` lista arquivos e classifica scripts; `read_skill_resource` lÃª recursos textuais (limite de 512 KB). Caminhos sÃ£o confinados Ã  pasta da Skill e symlinks externos sÃ£o recusados.

### Scripts das Skills

Scripts `.js`, `.mjs`, `.cjs`, `.py` e `.ps1` sÃ£o disponibilizados ao modelo pela ferramenta `skill_run_script`. O modelo informa o nome da Skill, caminho relativo do script e argumentos em array (nÃ£o shell command). A execuÃ§Ã£o ocorre com o diretÃ³rio de trabalho limitado Ã  raiz da Skill, sem shell intermediÃ¡rio, timeout mÃ¡ximo de 120 segundos e captura de saÃ­da limitada a 64 KiB. Scripts fora da pasta, extensÃµes nÃ£o suportadas e argumentos invÃ¡lidos sÃ£o recusados.

A ferramenta declara `askFirst: true`:
- **AprovaÃ§Ã£o seletiva:** a execuÃ§Ã£o de script pede autorizaÃ§Ã£o antes de iniciar.
- **Perguntar em cada aÃ§Ã£o:** tambÃ©m pede autorizaÃ§Ã£o antes de executar.
- **Aprovar tudo (auto):** segue a polÃ­tica automÃ¡tica jÃ¡ escolhida pelo usuÃ¡rio e nÃ£o pede confirmaÃ§Ã£o adicional para a ferramenta.

O mesmo comportamento vale para as demais ferramentas conforme suas prÃ³prias regras de aprovaÃ§Ã£o. Aprovar uma execuÃ§Ã£o significa autorizar aquele script e seus efeitos; scripts de terceiros podem acessar arquivos, rede e executar aÃ§Ãµes conforme o processo e as permissÃµes do sistema operacional. O Atlas nÃ£o interpreta um script como seguro apenas por estar dentro de uma Skill. O modelo deve inspecionar o script e os recursos relevantes antes de executÃ¡-lo, quando possÃ­vel. Scripts nunca sÃ£o executados automaticamente sÃ³ porque uma Skill foi descoberta ou ativada.

Skills sÃ£o procedimentos de nÃ­vel usuÃ¡rio e nÃ£o podem alterar permissÃµes, aprovaÃ§Ãµes ou instruÃ§Ãµes de prioridade superior. ConteÃºdo externo deve ser tratado como nÃ£o confiÃ¡vel.

## MCP

Configure servidores explicitamente em `.atlas/mcp.json` (projeto) ou `~/.atlas/mcp.json` (usuÃ¡rio):

```json
{
  "mcpServers": {
    "example": {
      "command": "node",
      "args": ["server.mjs"],
      "askFirst": true
    }
  }
}
```

STDIO e Streamable HTTP sÃ£o suportados pelo SDK oficial. HTTP remoto exige HTTPS; HTTP em loopback Ã© permitido. Ferramentas sÃ£o registradas no Tool Registry com namespace `mcp_<servidor>_<ferramenta>` e exigem aprovaÃ§Ã£o por padrÃ£o. `autoApproveTools` sÃ³ deve listar nomes explicitamente confiÃ¡veis. Recursos e prompts podem ser consultados pelas ferramentas meta `mcp_list_resources`, `mcp_read_resource`, `mcp_list_prompts` e `mcp_get_prompt`.

Nenhum servidor MCP Ã© iniciado sem configuraÃ§Ã£o explÃ­cita. Erros de conexÃ£o sÃ£o reportados como diagnÃ³sticos e nÃ£o devem derrubar o Harness.

## Estado e limitaÃ§Ãµes

O runtime de Skills, descoberta e ativaÃ§Ã£o estÃ£o integrados Ã  CLI e ao Web Agent. A execuÃ§Ã£o controlada de scripts foi adicionada nesta etapa. O fluxo avanÃ§ado de avaliaÃ§Ã£o baseline/with-skill, viewer e otimizaÃ§Ã£o de gatilhos ainda nÃ£o estÃ¡ disponÃ­vel. O Skill Creator fornece instruÃ§Ãµes e scaffold, mas nÃ£o o pipeline completo de avaliaÃ§Ã£o.

O formato `SKILL.md` e recursos relativos sÃ£o suportados; isso nÃ£o equivale a compatibilidade integral com todos os recursos de hosts Claude Code/Codex. Hooks, slash commands, subagents, lifecycle APIs e extensÃµes proprietÃ¡rias ainda exigem adaptadores.

## EvidÃªncias

- `npm test`: executar apÃ³s cada alteraÃ§Ã£o; registrar o total efetivo do relatÃ³rio.
- MCP STDIO: fixture com SDK oficial, handshake e chamada de ferramenta validados.
- Scripts: teste automatizado executa um script Node de fixture, verifica argumentos e bloqueia traversal.
- MCP Streamable HTTP: transporte implementado; servidor HTTP real nÃ£o foi reexecutado em E2E nesta etapa.
- CLI e Web: consultar resultados de inicializaÃ§Ã£o e testes no terminal para a validaÃ§Ã£o mais recente.


## Skills manager in the web UI

Open **ConfiguraÃ§Ãµes â†’ Skills** to inspect the Skills discovered for the current workspace. The panel shows each Skill's origin, description, resource/script counts, and an expandable resource inventory. Use the switch to enable or disable a Skill; the choice is persisted in <workspace>/.atlas/skills-state.json and applies to new agent tasks.

Disabled Skills remain visible in the manager but are excluded from the model's Skill catalog, explicit @skill-name activation, and registered Skill tools. Their source files are not deleted or modified. The refresh button re-runs discovery. The image attachment control in the composer uses a photo/image icon.

The inventory endpoint is GET /api/skills?projectId=<id>; PUT /api/skills/<skill-name> accepts { "projectId": "none", "enabled": true|false }. Only Skills actually discovered in the selected workspace can be toggled.


### Installing Skills from the web UI

In **ConfiguraÃ§Ãµes â†’ Skills**, select **Adicionar Skill**:
- **RepositÃ³rio Git:** enter a public HTTPS repository URL and, optionally, a branch. Atlas performs a shallow clone into the workspace-managed .atlas/installed-skills directory.
- **DiretÃ³rio local:** enter the absolute path to a folder containing a SKILL.md file or a direct collection of Skill folders. Atlas registers the path without copying or modifying the source directory.

Both methods validate that at least one valid Skill can be discovered before reporting success. Git installation uses the system Git executable without a shell, rejects non-HTTPS URLs and embedded credentials, validates branch names, and removes an unsuccessful clone. Installation is scoped to the selected workspace. The discovered Skills can then be enabled or disabled independently.

### Execução de scripts shell (.sh)
O runtime classifica arquivos .sh como scripts executáveis da Skill e os inicia diretamente com bash <arquivo> <argumentos...> (sem shell:true). O runtime tenta localizar automaticamente o Git Bash nos caminhos padrão do Git for Windows no Windows; caso não encontre, procura bash no PATH. Em Linux/macOS, usa bash no PATH. A ausência de Bash resulta em erro de execução; o arquivo continua visível como script no inventário. A execução permanece sujeita ao fluxo de aprovação de ferramentas já configurado.\n\nA ferramenta read_skill_resource l? recursos somente depois de skill_activate, usando nome da Skill e caminho relativo. A leitura permanece confinada ao diret?rio real da Skill, rejeita traversal e symlinks externos e mant?m o limite de 512 KB. Ela n?o altera permiss?es do workspace nem substitui a aprova??o exigida para executar scripts.

## Chat continuity, inference cards and attachments

The web chat streams the model's visible response into one collapsible card per inference. These cards show user-visible output only; hidden chain-of-thought is never exposed. The activity panel remains separate for tool/progress events.

The task control now pauses the active run through the existing AbortSignal and checkpoint callback. A paused or failed session can be resumed from its last persisted session history. Resume resets the per-run step/token counters while preserving the saved conversation, workspace, model configuration and cumulative usage metrics. It does not replay a new user goal. A partial streamed answer is stored as a continuation checkpoint if an inference fails or is paused mid-stream. When a completed response exceeds the task token budget, the visible response is checkpointed and requested tools are not executed.

The composer accepts up to 10 files of any MIME type (25 MiB combined; 10 MiB per non-image file; 5 MiB per image; at most 3 images). Images remain visual model inputs. Other files are stored under `.agent-harness/uploads/<session-id>` with random disk names and are referenced from the user message. The first 64 KiB of text files and selectable PDF text (up to 100 pages / 64 KiB extracted text) are added as untrusted text context; PDFs can also be read with the workspace `read_file` tool. Scanned PDFs may need OCR. Other binary formats are retained for compatible tools; they are not executed automatically.


## Skill-root execution and task controls

Every activated Skill exposes its resolved filesystem root in the activation response. Skill-relative resources must be read with read_skill_resource; individual scripts use skill_run_script; multi-command procedures use skill_run_command. The latter starts its shell with cwd set to the activated Skill root (or a subdirectory selected relative to that root), enforces realpath containment, supports cancellation and a bounded timeout/output, and remains approval-gated. Workspace tools such as read_file and run_command remain restricted to the project workspace; do not use them for paths that belong to an installed/configured Skill.

The work panel now offers separate Pause and Stop actions while a task is running. Pause preserves a checkpoint that can be resumed; Stop terminates the run and marks the session cancelled so it is not offered as resumable. Inference/tool output areas have larger viewport limits and independent scrollbars for long command output.
