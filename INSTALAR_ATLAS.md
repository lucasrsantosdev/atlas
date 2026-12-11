# ATLAS.IA V0 — Instalar, rodar e trocar modelos

**Windows 10/11 · PowerShell · VS Code · Repositório privado oficial**

Guia operacional para Lucas, Igor, Fernando, Victor, Jhon e demais integrantes autorizados. Execute os blocos na ordem indicada. Instalação inicial é feita uma vez por clone; execução diária começa na etapa 3.

## 0. Baixar ou atualizar o Atlas

Pré-requisitos: Git, Python 3.12, Node.js 22+ (preferencialmente 22.12+ ou 24), Ollama e VS Code instalados. A conta GitHub precisa ter acesso ao repositório privado.

### Primeiro acesso — clonar e abrir no VS Code

```powershell
Set-Location $env:USERPROFILE -ErrorAction Stop
git clone --branch main https://github.com/lucasrsantosdev/ATLAS_PRE_INCUBACAO.git ATLAS_PRE_INCUBACAO_OFICIAL
if ($LASTEXITCODE -ne 0) { throw "Falha no clone. Verifique acesso e pasta de destino." }
Set-Location "$env:USERPROFILE\ATLAS_PRE_INCUBACAO_OFICIAL" -ErrorAction Stop
code .
```

### Já tenho o Atlas — atualizar a main

Encerre os servidores Atlas antes de atualizar. Não repita o clone se a pasta já existir.

```powershell
& {
    Set-Location "$env:USERPROFILE\ATLAS_PRE_INCUBACAO_OFICIAL" -ErrorAction Stop
    if ((git remote get-url origin) -ne "https://github.com/lucasrsantosdev/ATLAS_PRE_INCUBACAO.git") { throw "Repositorio incorreto." }
    if (@(git status --porcelain).Count -gt 0) { throw "Existem alteracoes locais. Revise antes de atualizar." }
    git switch main
    if ($LASTEXITCODE -ne 0) { throw "Falha ao acessar main." }
    git pull --ff-only origin main
    if ($LASTEXITCODE -ne 0) { throw "Falha na atualizacao." }
    git status -sb
    git branch -avv
}
```

## 1. Instalar dependências — uma vez por clone

### Python — backend Azul e Vermelho

```powershell
& {
    Set-Location "$env:USERPROFILE\ATLAS_PRE_INCUBACAO_OFICIAL" -ErrorAction Stop
    if (-not (Test-Path ".venv\Scripts\python.exe")) {
        py -3.12 -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw "Falha ao criar ambiente Python." }
    }
    & .\.venv\Scripts\python.exe -m pip install -e ".[dev,enterprise,hardening,vector]" fastapi "uvicorn[standard]"
    if ($LASTEXITCODE -ne 0) { throw "Falha na instalacao Python." }
    & .\.venv\Scripts\python.exe -m pip check
    if ($LASTEXITCODE -ne 0) { throw "Dependencias Python inconsistentes." }
}
```

### Node.js — Azul, Vermelho e Agent Harness

Encerre servidores Node.js antes de instalar. O comando instala o Vite e as demais dependências sem criar lockfile quando ele não existe.

```powershell
& {
    Set-Location "$env:USERPROFILE\ATLAS_PRE_INCUBACAO_OFICIAL" -ErrorAction Stop
    foreach ($p in @("integrations/atlas-web/frontend","integrations/mosaic/frontend","integrations/atlas-harness")) {
        Push-Location $p -ErrorAction Stop
        try {
            if (Test-Path package-lock.json) { npm.cmd ci --include=dev }
            else { npm.cmd install --include=dev --no-package-lock }
            if ($LASTEXITCODE -ne 0) { throw "Falha na instalacao: $p" }
        } finally { Pop-Location }
    }
}
```

Não reinstale a cada execução. Repita após alterações nas dependências. O ambiente `.venv` pertence ao próprio clone; não depende da pasta de outro integrante. A instalação independente ainda precisa ter seu resultado de homologação registrado.

## 2. Baixar os modelos

Abra um terminal e inicie o Ollama, somente se ainda não estiver ativo:

```powershell
ollama serve
```

Em outro terminal, execute `ollama list`. Baixe apenas os modelos ausentes.

| Modelo | Finalidade |
|---|---|
| `qwen2.5:3b` | Modelo leve; padrão do Atlas Education e do Core compartilhado |
| `gemma4:e4b` | Gemma original, com alinhamento convencional (perfil com salvaguardas do modelo) |
| `igorls/gemma-4-E4B-it-heretic-GGUF:Q4_K_M` | Variante experimental de terceiros, com alinhamento modificado, para avaliação científica supervisionada |

```powershell
ollama pull qwen2.5:3b
ollama pull gemma4:e4b
```

Opcional, para pesquisadores autorizados em avaliação local:

```powershell
ollama pull igorls/gemma-4-E4B-it-heretic-GGUF:Q4_K_M
```

```powershell
ollama list
```

A variante experimental (Heretic, também chamada de obliterada) não garante ausência de restrições. A comparação não altera aprovações de ferramentas, permissões ou políticas operacionais. Utilizar somente em Chat local supervisionado, sem ferramentas, acesso externo ou dados sensíveis. Revisar procedência e licenças dos modelos antes de distribuição ou uso comercial. Os controles específicos para menores ainda não estão homologados.

## 3. Rodar o Atlas — cinco terminais

Abra um terminal separado no VS Code para cada serviço. Os caminhos são completos para evitar duplicação de diretórios. Mantenha os terminais abertos enquanto estiver usando as interfaces.

### TERMINAL 1 — Ollama (inferência dos três Atlas)

Se já estiver ativo, não inicie uma segunda instância.

```powershell
ollama serve
```

Porta 11434. Para verificar em outro terminal: `ollama list`.

### TERMINAL 2 — Backend do Azul e Vermelho (Python)

```powershell
Set-Location "$env:USERPROFILE\ATLAS_PRE_INCUBACAO_OFICIAL" -ErrorAction Stop
$Python = "$PWD\.venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { throw "Execute a etapa 1: instalar dependencias Python." }
$env:PYTHONPATH = "$PWD\src"
$env:ATLAS_DATA_DIR = "$env:LOCALAPPDATA\AtlasV0"
Remove-Item Env:ATLAS_CONFIG -ErrorAction SilentlyContinue
& $Python -m uvicorn atlas.interfaces.web:app --app-dir src --host 127.0.0.1 --port 8000
```

API: http://127.0.0.1:8000/docs. Um único servidor atende Azul e Vermelho. Na máquina de integração antiga, o ambiente do Fernando pode ser usado temporariamente se já estiver preparado, mas a instalação própria acima é o padrão para a equipe.

### TERMINAL 3 — 🔵 Atlas Azul (Education)

```powershell
Set-Location "$env:USERPROFILE\ATLAS_PRE_INCUBACAO_OFICIAL\integrations\atlas-web\frontend" -ErrorAction Stop
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Acesse: http://127.0.0.1:5173/ — Estudos e educação. O modelo padrão é Qwen 2.5 3B.

### TERMINAL 4 — 🔴 Atlas Vermelho (Research / Mosaic)

```powershell
Set-Location "$env:USERPROFILE\ATLAS_PRE_INCUBACAO_OFICIAL\integrations\mosaic\frontend" -ErrorAction Stop
npm.cmd run dev -- --host 127.0.0.1 --port 5174 --strictPort
```

Acesse: http://127.0.0.1:5174/ — Pesquisa, projetos, memória e arquivos. Usa o backend do terminal 2.

### TERMINAL 5 — 🤖 Atlas Enterprise (Agent Harness — Igor)

```powershell
Set-Location "$env:USERPROFILE\ATLAS_PRE_INCUBACAO_OFICIAL\integrations\atlas-harness" -ErrorAction Stop
npm.cmd run web
```

Acesse: http://127.0.0.1:4173/ — Agentes e aplicações empresariais. Esse comando inicia o backend Node.js e o frontend juntos. Não precisa do backend Python para execução isolada.

## 4. Trocar modelos sem reinstalar

### Enterprise — seletor de modelos no canto superior direito

1. Finalize a resposta atual.
2. Clique em **Nova conversa** e selecione **Chat**.
3. Mantenha o modo local e sem ferramentas ou acesso externo durante a comparação.
4. Escolha o modelo desejado na lista superior direita. Se não aparecer, verifique `ollama list` e atualize a página.

**Modelo original (alinhamento convencional):** `gemma4:e4b`.

**Variante experimental de pesquisa:** `igorls/gemma-4-E4B-it-heretic-GGUF:Q4_K_M`.

**Voltar ao original:** finalize a geração, abra outra conversa e escolha novamente `gemma4:e4b`. Não é necessário reiniciar o backend nem reinstalar o modelo. Para comparar, use a mesma pergunta neutra e configurações equivalentes nas duas conversas. A escolha no Harness não modifica o Core Python.

### Azul e Vermelho — modelo compartilhado

Na V0 o seletor do Mosaic oferece somente a rota `primary`. Para uma avaliação temporária com outro modelo instalado:

1. Finalize todas as gerações no Azul e no Vermelho e encerre o terminal 2 com `Ctrl+C`.
2. Abra a configuração a partir de qualquer terminal PowerShell:

```powershell
Set-Location "$env:USERPROFILE\ATLAS_PRE_INCUBACAO_OFICIAL" -ErrorAction Stop
code config/models.yaml
```

3. Localize o modelo cuja função é `primary` e altere apenas o valor de `name` para o nome exato do modelo instalado.
4. Salve e execute novamente o terminal 2. Atualize as duas páginas e abra novas conversas.
5. Ao terminar, restaure `qwen2.5:3b` e reinicie o backend antes de usar a interface educacional.

A alteração afeta ambos os frontends. Não use a interface educacional enquanto o perfil compartilhado estiver configurado para experimentação. Não versione mudanças locais de configuração por engano. A seleção independente por conversa no Vermelho está pendente.

## 5. Limpar memória RAM e reiniciar o Ollama

Finalize todas as respostas em andamento antes de executar.

### Limpar os modelos carregados na memória

```powershell
ollama ps | Select-Object -Skip 1 | ForEach-Object {
    $Modelo = ($_ -split '\s+')[0]
    if ($Modelo) {
        ollama stop $Modelo
    }
}
```

### Reiniciar completamente o Ollama

Encerre o Ollama normalmente. Caso esteja travado:

```powershell
Get-Process -Name "ollama*" -ErrorAction SilentlyContinue |
    Stop-Process -Force
```

Inicie novamente:

```powershell
ollama serve
```

### Conferir se a memória dos modelos está limpa

Em outro terminal:

```powershell
ollama ps
```

A lista deverá estar vazia.

### Conferir a RAM disponível

```powershell
Get-CimInstance Win32_OperatingSystem | Select-Object `
    @{Name="RAM Total (GB)";Expression={[math]::Round($_.TotalVisibleMemorySize / 1MB,2)}}, `
    @{Name="RAM Livre (GB)";Expression={[math]::Round($_.FreePhysicalMemory / 1MB,2)}}
```

Pronto! Os modelos poderão ser carregados novamente pelo Atlas.

Esse procedimento não apaga modelos instalados, conversas,
projetos ou memória persistente.

## 6. Conferir se os três Atlas estão ativos

Em outro terminal:

```powershell
ollama list
ollama ps
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/models | ConvertTo-Json -Depth 5
Invoke-RestMethod http://127.0.0.1:8000/models/status | ConvertTo-Json -Depth 5
Get-NetTCPConnection -LocalPort 11434,8000,5173,5174,4173 -State Listen -ErrorAction SilentlyContinue |
    Select-Object LocalAddress,LocalPort,OwningProcess
```

| Serviço | Porta / endereço |
|---|---|
| Ollama | 11434 |
| Core API | http://127.0.0.1:8000/docs |
| Education | http://127.0.0.1:5173 |
| Research | http://127.0.0.1:5174 |
| Enterprise | http://127.0.0.1:4173 |

Teste uma pergunta em cada interface, uma por vez. Verifique modelo, resposta e data. No Mosaic, confira recuperação de conversa e memória; no Harness, confirme resposta dos modelos selecionados. Porta ativa não comprova inferência.

## 7. Problemas comuns

| Erro | Como resolver |
|---|---|
| `.venv\Scripts\python.exe` não encontrado | Execute a instalação Python da etapa 1 no clone oficial |
| `vite` não reconhecido | Encerre o frontend e instale as dependências Node.js da etapa 1 |
| Caminho `frontend\integrations\mosaic\frontend` duplicado | Use o caminho absoluto do terminal 4 |
| Ollama: conexão recusada | Inicie o terminal 1 e confirme `ollama list` |
| Vermelho sem modelos ou memória com Not Found | Confirme o backend do clone oficial e os endpoints `/models`, `/models/status` e `/docs`; reinicie o backend correto e atualize a página |
| Porta já em uso | Identifique o processo com a etapa 6 e encerre o servidor correto no próprio terminal; não mate processos indiscriminadamente |
| Modelo lento ou falta de RAM | Finalize a geração, descarregue o modelo e execute uma interface por vez; use Qwen para testes leves |
| Branch não aparece no VS Code | Confira `git branch --show-current` e `git status -sb`; abra a raiz do clone e recarregue a janela |

## 8. Regras de operação

Mantenha os servidores em localhost, sem publicar credenciais, modelos, bancos, workspaces ou dados pessoais. Utilize somente o repositório privado. A `main` integra contribuições, a `master` conserva a versão estável e as branches `lucas`, `igor`, `fernando`, `victor` e `jhon` são individuais. Trabalhos seguem por Pull Request; não sobrescreva branches de colegas.

A V0 registrou 422 testes aprovados na integração original em 11/12/2026, com um teste ignorado. A execução em instalação limpa e a validação completa das interfaces ainda precisam ser registradas. Não tratar a V0 como produto de produção homologado.
