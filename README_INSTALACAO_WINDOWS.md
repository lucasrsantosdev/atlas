# ATLAS.IA — Instalação em um novo computador

Guia de instalação, configuração e execução do ecossistema
ATLAS.IA no Windows 10/11, utilizando VS Code e PowerShell.

**Versão de referência:** commit `648e521` — `ultima versao funcional`.

**Repositório oficial:** https://github.com/lucasrsantosdev/atlas

---

## 1. Conhecendo o ecossistema ATLAS.IA

O ATLAS.IA é uma plataforma modular de inteligência artificial,
desenvolvida com foco em autonomia, memória, conhecimento,
personalização, automação e execução local.

Atualmente, o projeto possui duas interfaces de referência.

### 1.1. ATLAS Chat — Interface principal

O ATLAS Chat, identificado pela sua interface azul, é a
interface principal do projeto ATLAS.IA.

Seu objetivo é disponibilizar uma experiência de interação
com a inteligência artificial e servir como ambiente de
desenvolvimento, experimentação e evolução das funcionalidades
do núcleo tecnológico do Atlas.

Principais frentes de desenvolvimento:

- Comunicação com o ATLAS Core.
- Interação com modelos de inteligência artificial.
- Memória persistente e contextual.
- Base de conhecimento.
- Agentes inteligentes.
- Ferramentas e automações.
- Integração com modelos de IA locais.
- Evolução da identidade e autonomia do ATLAS.IA.

**Endereço local:** http://127.0.0.1:5173/

**Diretório:** `integrations/atlas-web/frontend`

### 1.2. ATLAS Mosaic — Interface para parceiros

O ATLAS Mosaic é a interface de referência que utilizaremos
como modelo de adaptação e personalização das soluções de
inteligência artificial para nossos parceiros da pré-incubação
SAVOYA, no Parque Tecnológico de Santo André.

A proposta é entregar uma IA personalizada para cada parceiro,
adaptando sua identidade visual, conhecimento, funcionalidades,
agentes e integrações conforme suas necessidades de negócio.

Possibilidades de adaptação:

- Identidade visual personalizada.
- Nome e identidade da inteligência artificial.
- Conhecimento especializado por organização.
- Agentes direcionados ao segmento de atuação.
- Integração com sistemas empresariais.
- Integração com bancos de dados e APIs.
- Automação de processos.
- Inteligência analítica e indicadores.
- Assistentes especializados.
- Governança e isolamento das informações.

O Mosaic será utilizado como ponto de partida para demonstrações,
provas de conceito e desenvolvimento de soluções individualizadas,
permitindo que cada parceiro tenha sua própria experiência
com inteligência artificial.

**Endereço local:** http://127.0.0.1:5174/

**Diretório:** `integrations/mosaic/frontend`

**Status:** modelo de referência em desenvolvimento, destinado
à demonstração, personalização e futura implantação de soluções
nos parceiros SAVOYA.

As funcionalidades específicas e o isolamento entre parceiros
deverão ser validados antes das implantações definitivas.

### 1.3. Arquitetura de referência

```text
                 ATLAS.IA
                    |
                ATLAS CORE
                    |
                ATLAS API
              Porta: 8000
                    |
         +----------+----------+
         |                     |
     ATLAS CHAT           ATLAS MOSAIC
     Porta: 5173          Porta: 5174
         |                     |
   Interface oficial     Interface de referência
   Evolução do Atlas     Personalização para parceiros
   Experimentação        Soluções empresariais
   Inteligência local    Projetos SAVOYA
```

### 1.4. Resumo das aplicações

| Aplicação | Finalidade | Porta |
|---|---|---|
| ATLAS Core | Núcleo tecnológico | Interno |
| ATLAS API | Comunicação com o backend | 8000 |
| ATLAS Chat | Interface principal do Atlas | 5173 |
| ATLAS Mosaic | Personalização para parceiros | 5174 |
| Ollama | Execução local de modelos de IA | 11434 |

---

## 2. Pré-requisitos

Instale, caso ainda não estejam disponíveis:

- [Visual Studio Code](https://code.visualstudio.com/)
- [Git](https://git-scm.com/download/win)
- [PowerShell 7](https://github.com/PowerShell/PowerShell/releases)
- [Python 3.12](https://www.python.org/downloads/)
- [Node.js e npm](https://nodejs.org/)
- [UV](https://docs.astral.sh/uv/getting-started/installation/)
- [Ollama](https://ollama.com/download/windows)

No VS Code, abra o terminal PowerShell e confira:

```powershell
$PSVersionTable.PSVersion
git --version
python --version
node --version
npm.cmd --version
uv --version
```

Se apenas o UV estiver faltando, execute:

```powershell
winget install --id astral-sh.uv -e
```

Após a instalação, feche e reabra o terminal.

---

## 3. Baixar o ATLAS do GitHub

No VS Code, abra o terminal PowerShell e execute:

```powershell
$Base = Join-Path $env:USERPROFILE "PROJETOS"

New-Item -ItemType Directory -Path $Base -Force | Out-Null

Set-Location $Base

git clone --branch main https://github.com/lucasrsantosdev/atlas.git atlas
```

Se a pasta `atlas` já existir, não sobrescreva.
Confira o repositório existente antes de continuar.

Caso o GitHub solicite autenticação, utilize uma conta autorizada.

Após o clone:

```powershell
Set-Location "$env:USERPROFILE\PROJETOS\atlas"

code -r .
```

Alternativamente, utilize:

`Ctrl+Shift+P` → `Git: Clone`

Informe a URL do repositório, selecione a pasta `PROJETOS`
do seu perfil e abra o projeto.

### 3.1. Validar o repositório

Abra um terminal na raiz do projeto:

```powershell
git status

git branch --show-current

git log -1 --oneline

git remote -v
```

A branch deve ser `main`.

O commit pode ser diferente da referência caso existam
atualizações posteriores no GitHub.

---

## 4. Instalar dependências Python

Na raiz do projeto, execute:

```powershell
Set-Location "$env:USERPROFILE\PROJETOS\atlas"

uv sync --python 3.12 --locked

uv pip install --python ".\.venv\Scripts\python.exe" fastapi "uvicorn[standard]"
```

O UV criará o ambiente virtual `.venv`.

A instalação adicional de FastAPI e Uvicorn é necessária
na versão testada, pois essas dependências ainda não estão
formalizadas no lockfile.

Se executar `uv sync` novamente, reinstale as dependências
web caso tenham sido removidas.

### 4.1. Validar ambiente Python

```powershell
.\.venv\Scripts\python.exe --version

.\.venv\Scripts\python.exe -c "import fastapi; import uvicorn; print('Dependencias web OK')"
```

Resultado esperado:

```text
Dependencias web OK
```

---

## 5. Executar testes

Na raiz do projeto:

```powershell
Set-Location "$env:USERPROFILE\PROJETOS\atlas"

.\.venv\Scripts\python.exe -m pytest -q tests
```

Resultado observado no commit de referência:

```text
61 passed in 2.41s
```

A quantidade de testes e o tempo de execução podem variar
conforme a versão do projeto.

Se houver falhas, investigue antes de prosseguir.

---

## 6. Instalar e compilar os frontends

### 6.1. ATLAS Chat

```powershell
$ErrorActionPreference = "Stop"

Set-Location "$env:USERPROFILE\PROJETOS\atlas\integrations\atlas-web\frontend"

if (-not (Test-Path ".\package.json")) {
    throw "package.json do ATLAS Chat nao encontrado."
}

npm.cmd install

if ($LASTEXITCODE -ne 0) {
    throw "Falha na instalacao do ATLAS Chat."
}

npm.cmd run build

if ($LASTEXITCODE -ne 0) {
    throw "Falha no build do ATLAS Chat."
}
```

### 6.2. ATLAS Mosaic

```powershell
$ErrorActionPreference = "Stop"

Set-Location "$env:USERPROFILE\PROJETOS\atlas\integrations\mosaic\frontend"

if (-not (Test-Path ".\package.json")) {
    throw "package.json do ATLAS Mosaic nao encontrado."
}

npm.cmd install

if ($LASTEXITCODE -ne 0) {
    throw "Falha na instalacao do ATLAS Mosaic."
}

npm.cmd run build

if ($LASTEXITCODE -ne 0) {
    throw "Falha no build do ATLAS Mosaic."
}
```

Utilize `npm.cmd` para evitar problemas relacionados à política
de execução de scripts do PowerShell.

Os comandos npm devem ser executados dentro do diretório
do respectivo frontend, onde está localizado o `package.json`.

Não execute `npm.cmd run build` na raiz do ATLAS.

---

## 7. Iniciar backend — Terminal 01

Abra o primeiro terminal PowerShell no VS Code:

```powershell
Set-Location "$env:USERPROFILE\PROJETOS\atlas"

.\.venv\Scripts\python.exe -m uvicorn atlas.interfaces.web:app --app-dir src --host 127.0.0.1 --port 8000
```

Resultado esperado:

```text
INFO: Application startup complete.
INFO: Uvicorn running on http://127.0.0.1:8000
```

Mantenha este terminal aberto.

### Acessar documentação da API

http://127.0.0.1:8000/docs

---

## 8. Iniciar ATLAS Chat — Terminal 02

Abra um segundo terminal PowerShell no VS Code:

```powershell
Set-Location "$env:USERPROFILE\PROJETOS\atlas\integrations\atlas-web\frontend"

npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Resultado esperado:

```text
Local: http://127.0.0.1:5173/
```

### Acessar ATLAS Chat

http://127.0.0.1:5173/

Ou abra diretamente pelo PowerShell:

```powershell
Start-Process "http://127.0.0.1:5173/"
```

Execute o comando de abertura em outro terminal ou acesse
o endereço diretamente pelo navegador.

Mantenha o servidor ativo durante a utilização.

---

## 9. Iniciar ATLAS Mosaic — Terminal 03

Com o backend ativo, abra um terceiro terminal PowerShell
no VS Code:

```powershell
$ErrorActionPreference = "Stop"

Set-Location "$env:USERPROFILE\PROJETOS\atlas\integrations\mosaic\frontend"

if (-not (Test-Path ".\package.json")) {
    throw "package.json do ATLAS Mosaic nao encontrado."
}

if (-not (Test-Path ".\node_modules")) {
    npm.cmd install

    if ($LASTEXITCODE -ne 0) {
        throw "Falha na instalacao das dependencias."
    }
}

npm.cmd run dev -- --host 127.0.0.1 --port 5174 --strictPort
```

Resultado esperado:

```text
Local: http://127.0.0.1:5174/
```

### Acessar ATLAS Mosaic

http://127.0.0.1:5174/

Ou abra diretamente pelo PowerShell:

```powershell
Start-Process "http://127.0.0.1:5174/"
```

Execute o comando de abertura em outro terminal ou acesse
o endereço diretamente pelo navegador.

O ATLAS Mosaic pode ser executado simultaneamente ao
ATLAS Chat, pois utiliza uma porta diferente.

Mantenha os três terminais abertos.

---

## 10. IA local — Ollama

Para gerar respostas localmente, instale o Ollama:

https://ollama.com/download/windows

Confira o modelo configurado no arquivo:

`config/models.yaml`

Para utilizar o modelo anteriormente configurado no ATLAS:

```powershell
ollama --version

ollama pull qwen2.5:3b

ollama list
```

Caso o serviço não esteja ativo, abra um quarto terminal:

```powershell
ollama serve
```

Se o Ollama já estiver executando em segundo plano,
não será necessário iniciar outra instância do serviço.

### 10.1. Testar o modelo local

Em outro terminal, execute:

```powershell
ollama run qwen2.5:3b
```

Envie uma mensagem de teste.

Para sair da conversa:

```text
/bye
```

O teste integrado de geração de respostas entre o Ollama
e o ATLAS permanece pendente de validação no novo computador.

---

## 11. Endereços de acesso

| Aplicação | Endereço |
|---|---|
| ATLAS Chat | http://127.0.0.1:5173/ |
| ATLAS Mosaic | http://127.0.0.1:5174/ |
| ATLAS API | http://127.0.0.1:8000/ |
| Documentação Swagger | http://127.0.0.1:8000/docs |
| Ollama API | http://127.0.0.1:11434/ |

Os endereços utilizam `127.0.0.1`, portanto o acesso está
restrito ao computador onde os serviços estão sendo executados.

O acesso às interfaces pelo navegador não representa
autenticação de usuários ou validação de permissões.

### 11.1. Abrir as interfaces simultaneamente

Em um terminal livre, execute:

```powershell
Start-Process "http://127.0.0.1:5173/"

Start-Process "http://127.0.0.1:5174/"

Start-Process "http://127.0.0.1:8000/docs"
```

---

## 12. Validar os serviços

Abra um terminal adicional no PowerShell:

```powershell
$Servicos = @(
    @{ Nome = "ATLAS API";    Porta = 8000 }
    @{ Nome = "ATLAS Chat";   Porta = 5173 }
    @{ Nome = "ATLAS Mosaic"; Porta = 5174 }
    @{ Nome = "Ollama";       Porta = 11434 }
)

Write-Host "`n===== ATLAS.IA - STATUS DOS SERVICOS =====" -ForegroundColor Cyan

foreach ($Servico in $Servicos) {

    $Online = Test-NetConnection `
        -ComputerName "127.0.0.1" `
        -Port $Servico.Porta `
        -InformationLevel Quiet `
        -WarningAction SilentlyContinue

    if ($Online) {

        Write-Host "$($Servico.Nome): PORTA ATIVA - $($Servico.Porta)" `
            -ForegroundColor Green

    } else {

        Write-Host "$($Servico.Nome): PORTA INATIVA - $($Servico.Porta)" `
            -ForegroundColor Red
    }
}

Write-Host "`n===== VALIDACAO FINALIZADA =====" -ForegroundColor Cyan
```

Resultado esperado quando todos os serviços estiverem ativos:

```text
===== ATLAS.IA - STATUS DOS SERVICOS =====

ATLAS API: PORTA ATIVA - 8000
ATLAS Chat: PORTA ATIVA - 5173
ATLAS Mosaic: PORTA ATIVA - 5174
Ollama: PORTA ATIVA - 11434

===== VALIDACAO FINALIZADA =====
```

Essa validação verifica a disponibilidade das portas.
O funcionamento integrado das aplicações deve ser
validado por meio de testes funcionais.

---

## 13. Uso diário

Após a primeira instalação, não é necessário reinstalar
todas as dependências a cada utilização.

Basta iniciar os serviços conforme os comandos abaixo.

### Terminal 01 — Backend

```powershell
Set-Location "$env:USERPROFILE\PROJETOS\atlas"

.\.venv\Scripts\python.exe -m uvicorn atlas.interfaces.web:app --app-dir src --host 127.0.0.1 --port 8000
```

### Terminal 02 — ATLAS Chat

```powershell
Set-Location "$env:USERPROFILE\PROJETOS\atlas\integrations\atlas-web\frontend"

npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

### Terminal 03 — ATLAS Mosaic

```powershell
Set-Location "$env:USERPROFILE\PROJETOS\atlas\integrations\mosaic\frontend"

npm.cmd run dev -- --host 127.0.0.1 --port 5174 --strictPort
```

### Terminal 04 — Ollama (se necessário)

```powershell
ollama serve
```

### Encerrar os serviços

Pressione `Ctrl+C` em cada terminal de servidor.

Encerre os serviços antes de realizar operações Git
que possam alterar arquivos utilizados pelas aplicações.

---

## 14. Problemas comuns

| Erro | Solução |
|---|---|
| `Permission denied` no clone | Utilize uma pasta dentro de `$env:USERPROFILE` com permissão de escrita e confira a autorização no GitHub. |
| `.venv\Scripts\python.exe` não encontrado | Volte à raiz do projeto e execute a etapa 4. |
| `No module named fastapi` | Instale as dependências web da etapa 4. |
| `No module named uvicorn` | Instale as dependências web da etapa 4. |
| `npm ENOENT / package.json` | Execute npm dentro do diretório do frontend correspondente. |
| `Set-Location: caminho não encontrado` | Confira o diretório de instalação e utilize `$env:USERPROFILE`. |
| `npm.ps1 cannot be loaded` | Utilize `npm.cmd` em vez de `npm`. |
| `Port 5173 is already in use` | Verifique se o ATLAS Chat já está ativo. |
| `Port 5174 is already in use` | Verifique se o ATLAS Mosaic já está ativo. |
| `Address already in use` | Verifique se o serviço correspondente já está executando. |
| `No module named atlas.models.runtime` | Confira a integridade do clone e o commit; não misture versões. |
| `ollama não é reconhecido` | Instale o Ollama e reabra o terminal. |
| `Connection refused` | Confira se o backend ou serviço correspondente está ativo. |
| Frontend abre, mas não responde | Verifique a API, o Ollama e a configuração de integração do frontend. |

---

## 15. Validação e pendências

### Validações realizadas no commit de referência

- [x] Instalação do projeto no Windows.
- [x] Criação do ambiente virtual Python.
- [x] Instalação das dependências Python.
- [x] Execução de 61 testes com sucesso.
- [x] Build do ATLAS Chat concluído.
- [x] Inicialização do backend FastAPI.
- [x] Inicialização do ATLAS Chat.

### Validações pendentes

- [ ] Reexecutar os testes na versão mais recente.
- [ ] Validar o build do ATLAS Mosaic no novo ambiente.
- [ ] Validar a comunicação do Mosaic com a API.
- [ ] Validar a execução integrada dos dois frontends.
- [ ] Validar a instalação e execução local do Ollama.
- [ ] Validar conversas com a IA local.
- [ ] Validar persistência e recuperação de memória.
- [ ] Formalizar dependências web no lockfile.
- [ ] Revisar vulnerabilidades das dependências npm.
- [ ] Validar isolamento de dados entre futuros parceiros.
- [ ] Padronizar a implantação de instâncias personalizadas.

O npm reportou anteriormente uma vulnerabilidade de
severidade alta e um aviso relacionado ao script de
instalação do esbuild.

Realize a revisão com `npm.cmd audit` dentro de cada
diretório frontend antes da distribuição.

Não execute correções automáticas forçadas sem realizar
os testes necessários.

---

## 16. Segurança e governança

Antes de disponibilizar o ATLAS para parceiros:

- Não compartilhar credenciais ou tokens de acesso.
- Não versionar arquivos `.env` contendo segredos.
- Proteger bancos de dados e arquivos de memória local.
- Revisar os arquivos sensíveis já rastreados pelo Git.
- Garantir o isolamento das informações de cada parceiro.
- Validar permissões e autenticação.
- Revisar dependências e vulnerabilidades.
- Utilizar dados fictícios ou autorizados nas demonstrações.
- Preservar a privacidade das informações utilizadas pela IA.

O `.gitignore` não remove arquivos anteriormente
versionados nem elimina informações do histórico Git.

---

## 17. Visão estratégica

O ATLAS Chat representa a evolução da inteligência
artificial principal do projeto ATLAS.IA.

O ATLAS Mosaic representa nosso modelo de referência
para adaptação dessa tecnologia aos diferentes segmentos,
organizações e parceiros de negócio.

Dentro do programa de pré-incubação SAVOYA, o objetivo
é utilizar essa estrutura para investigar necessidades,
desenvolver provas de conceito e construir soluções
personalizadas de inteligência artificial.

Nossa proposta é evoluir para um ecossistema no qual
cada parceiro possa ter sua própria inteligência artificial,
aproveitando uma base tecnológica compartilhada, modular,
reutilizável e segura.

**Um núcleo tecnológico. Múltiplas inteligências especializadas.**

---

## ATLAS.IA

Inteligência Artificial | Engenharia de Dados | Automação |
Robótica | Educação | Pesquisa | Inovação

**Projeto selecionado para a pré-incubação SAVOYA.**

Parque Tecnológico de Santo André.

Edital de Chamamento Público SDGE nº 007/2026.

Repositório oficial:
https://github.com/lucasrsantosdev/atlas