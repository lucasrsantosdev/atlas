# ATLAS.IA — Instalação em um novo computador

Guia rápido para Windows 10/11, utilizando VS Code e PowerShell.

**Versão de referência:** commit `648e521` — `ultima versao funcional`.

## 1. Pré-requisitos

Instale, caso ainda não estejam disponíveis:

- [VS Code](https://code.visualstudio.com/)
- [Git](https://git-scm.com/download/win)
- [PowerShell 7](https://github.com/PowerShell/PowerShell/releases)
- [Python 3.12](https://www.python.org/downloads/)
- [Node.js e npm](https://nodejs.org/)
- [UV](https://docs.astral.sh/uv/getting-started/installation/)

No VS Code, abra o terminal PowerShell e confira:

```powershell
$PSVersionTable.PSVersion
git --version
python --version
node --version
npm.cmd --version
uv --version
```

Se apenas o UV estiver faltando, instale com `winget install --id astral-sh.uv -e` e reabra o terminal.

## 2. Baixar o ATLAS do GitHub

No VS Code, abra o terminal e execute:

```powershell
$Base = Join-Path $env:USERPROFILE 'PROJETOS'
New-Item -ItemType Directory -Path $Base -Force | Out-Null
Set-Location $Base
git clone --branch main https://github.com/lucasrsantosdev/atlas.git atlas
```

Se a pasta `atlas` já existir, não sobrescreva: confira o repositório existente antes de continuar. Caso o GitHub solicite autenticação, use uma conta autorizada.

Após o clone:

```powershell
cd atlas
code -r .
```

Alternativamente, use `Ctrl+Shift+P` → `Git: Clone` no VS Code, informe a URL do repositório, selecione a pasta `PROJETOS` do seu perfil e abra o clone.

Abra um novo terminal na raiz do projeto e confira:

```powershell
git status
git log -1 --oneline
```

A branch deve ser `main`. O commit pode ser diferente da referência se houver atualizações posteriores.

## 3. Instalar dependências Python

```powershell
cd "$env:USERPROFILE\PROJETOS\atlas"
uv sync --python 3.12 --locked
uv pip install --python '.\.venv\Scripts\python.exe' fastapi 'uvicorn[standard]'
```

O UV cria o ambiente `.venv`. A instalação adicional de FastAPI e Uvicorn é necessária na versão testada; essas dependências ainda não estão no lockfile. Se executar `uv sync` novamente, reinstale-as caso tenham sido removidas.

## 4. Executar testes

Na raiz do projeto:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests
```

Resultado observado no commit de referência:

```text
61 passed in 2.41s
```

Se houver falhas, investigue antes de prosseguir.

## 5. Instalar e compilar o frontend

```powershell
cd "$env:USERPROFILE\PROJETOS\atlas\integrations\atlas-web\frontend"
npm.cmd install
npm.cmd run build
```

A compilação deve terminar com sucesso. Use `npm.cmd` para evitar problemas com a política de execução de scripts do PowerShell.

## 6. Iniciar backend — Terminal 01

```powershell
cd "$env:USERPROFILE\PROJETOS\atlas"
.\.venv\Scripts\python.exe -m uvicorn atlas.interfaces.web:app --app-dir src --host 127.0.0.1 --port 8000
```

Mantenha o terminal aberto. Resultado esperado: `Application startup complete`.

## 7. Iniciar frontend — Terminal 02

Abra outro terminal no VS Code:

```powershell
cd "$env:USERPROFILE\PROJETOS\atlas\integrations\atlas-web\frontend"
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

Mantenha os dois terminais abertos.

## 8. Acessar o ATLAS

- Interface: http://127.0.0.1:5173/
- Documentação da API: http://127.0.0.1:8000/docs

## 9. IA local — Ollama

Para gerar respostas localmente, instale o [Ollama](https://ollama.com/download/windows), abra-o e confira o modelo configurado em `config/models.yaml`. Para o modelo utilizado anteriormente no ATLAS:

```powershell
ollama --version
ollama pull qwen2.5:3b
ollama list
```

Caso o serviço não esteja ativo, inicie `ollama serve` em outro terminal. Essa etapa e a geração de respostas ainda não foram validadas no novo notebook.

## Uso diário

Depois da primeira instalação, basta repetir as etapas 6 e 7 e manter o Ollama ativo para conversar com a IA. Para encerrar, pressione `Ctrl+C` em cada terminal de servidor.

## Problemas comuns

| Erro | Solução |
|---|---|
| `Permission denied` no clone | Use uma pasta dentro de `$env:USERPROFILE` com permissão de escrita. |
| `.venv\Scripts\python.exe` não encontrado | Volte à raiz do projeto e execute a etapa 3. |
| `No module named fastapi` | Instale as dependências web da etapa 3. |
| `npm ENOENT / package.json` | Execute npm dentro de `integrations/atlas-web/frontend`. |
| `No module named atlas.models.runtime` | Confira a integridade do clone e o commit; não misture versões. |

## Validação e pendências

- 61 testes aprovados, build do frontend concluído e servidores backend/frontend iniciados com sucesso no commit de referência.
- O npm reportou uma vulnerabilidade de severidade alta e um aviso de script de instalação do esbuild. Revisar com `npm.cmd audit` na pasta frontend antes de distribuição; não executar correções automáticas forçadas sem testes.
- O teste integrado de conversa com a IA local permanece pendente.
- Recomenda-se formalizar as dependências web no projeto para tornar a instalação totalmente reproduzível.
