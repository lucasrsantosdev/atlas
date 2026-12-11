# ATLAS.IA V0 — Instalação e execução

## 1. Instalação inicial

Instale Git, Python 3.12, Node.js 22+, Ollama e VS Code.

Abra a pasta do repositório Atlas no VS Code.

### Instalar backend Python

Na raiz do repositório:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,enterprise,hardening,vector]" fastapi "uvicorn[standard]"
```

### Instalar os três frontends

```powershell
foreach ($p in @("integrations/atlas-web/frontend","integrations/mosaic/frontend","integrations/atlas-harness")) {
    Push-Location $p
    try {
        if (Test-Path package-lock.json) {
            npm.cmd ci --include=dev
        } else {
            npm.cmd install --include=dev
        }
        if ($LASTEXITCODE -ne 0) { throw "Falha: $p" }
    } finally {
        Pop-Location
    }
}
```

## 2. Instalar os modelos

Inicie o Ollama:

```powershell
ollama serve
```

Em outro terminal, baixe somente os modelos que faltam.

### Modelo 1 — Atlas Estudos

Qwen 2.5, modelo leve para educação.

```powershell
ollama pull qwen2.5:3b
```

### Modelo 2 — Gemma original

Modelo convencional com alinhamento original.

```powershell
ollama pull gemma4:e4b
```

### Modelo 3 — Gemma experimental

Variante Heretic de terceiros para pesquisa supervisionada.

```powershell
ollama pull igorls/gemma-4-E4B-it-heretic-GGUF:Q4_K_M
```

Confira os modelos instalados:

```powershell
ollama list
```

## 3. Execução diária do Atlas

Abra cada terminal na raiz do repositório.
Não é necessário reinstalar as dependências.

### TERMINAL 1 — Ollama

Se ainda não estiver ativo:

```powershell
ollama serve
```

### TERMINAL 2 — Backend Azul e Vermelho

```powershell
$Python = "$PWD\.venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    $Python = "$env:USERPROFILE\ATLAS_FERNANDO_20261209_121232\.venv\Scripts\python.exe"
}

if (-not (Test-Path $Python)) {
    throw "Execute a instalacao inicial do Python."
}

$env:PYTHONPATH = "$PWD\src"
$env:ATLAS_DATA_DIR = "$env:LOCALAPPDATA\AtlasV0"

Remove-Item Env:ATLAS_CONFIG -ErrorAction SilentlyContinue

& $Python -m uvicorn atlas.interfaces.web:app --app-dir src --host 127.0.0.1 --port 8000
```

### TERMINAL 3 — Frontend Atlas Azul

```powershell
cd integrations/atlas-web/frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Acesse: http://127.0.0.1:5173

### TERMINAL 4 — Frontend Atlas Vermelho

```powershell
cd integrations/mosaic/frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5174 --strictPort
```

Acesse: http://127.0.0.1:5174

### TERMINAL 5 — Atlas Agent Harness

Backend e frontend do Igor:

```powershell
cd integrations/atlas-harness
npm.cmd run web
```

Acesse: http://127.0.0.1:4173

## 4. Escolher o modelo

### Atlas Azul — Estudos

Modelo padrão: qwen2.5:3b.

### Atlas Agent Harness

1. Finalize a geração atual.
2. Clique em Nova conversa.
3. Selecione o modo Chat.
4. Escolha o modelo no canto superior direito.

Original:
gemma4:e4b

Experimental:
igorls/gemma-4-E4B-it-heretic-GGUF:Q4_K_M

Para retornar ao original, abra uma nova conversa
e selecione gemma4:e4b.

Não precisa reiniciar o servidor.

### Atlas Vermelho — Mosaic

O seletor utiliza os modelos cadastrados no Core.

Na versão atual, apenas o modelo primary está disponível.

Para trocar temporariamente:

1. Encerre o backend Python com Ctrl+C.
2. Abra config/models.yaml.
3. Altere o campo name do modelo primary.
4. Inicie novamente o Terminal 2.
5. Atualize a página e abra uma nova conversa.

Essa alteração também afeta o Azul.
O seletor independente por conversa está em implementação.

## 5. Conferir se o backend está funcionando

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/models
Invoke-RestMethod http://127.0.0.1:8000/models/status
```

## 6. Liberar memória entre modelos

Após finalizar a resposta:

```powershell
ollama ps
```

Pare somente o modelo carregado, utilizando seu nome exato.

Exemplo:

```powershell
ollama stop gemma4:e4b
```

Não apague os modelos para realizar a troca.

## 7. Uso dos modelos

- Estudos: Qwen.
- Uso convencional: Gemma original.
- Pesquisa supervisionada: Gemma experimental.

Avalie o experimental em Chat local, sem ferramentas,
internet ou dados sensíveis.

A seleção do modelo não altera as políticas de segurança.
Mantenha os servidores em localhost.
Revise as licenças antes de qualquer uso comercial.
