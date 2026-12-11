# ATLAS.IA — Kit institucional SAVOYA

**Parque Tecnológico de Santo André | Pré-incubação | V0.1**
**Referência técnica:** 11/12/2026
**Finalidade:** apresentar o projeto, suas soluções, evidências de desenvolvimento e proposta de colaboração com o Parque. Material sujeito à aprovação da equipe antes de circulação externa.

## 1. Quem somos

O ATLAS.IA é um projeto de inteligência artificial modular, orientado à autonomia humana e à utilização responsável de tecnologia. Nossa proposta é desenvolver um ecossistema de soluções que apoie a educação, a pesquisa científica e as atividades empresariais, respeitando o contexto, a privacidade e as necessidades de cada público.

O projeto adota a filosofia **local-first / offline-first**: privilegiar o processamento e a conservação de informações no ambiente do usuário quando tecnicamente possível, sem impedir integrações externas autorizadas. A V0 prioriza software e inferência local; a expansão para dispositivos, robótica e IoT é uma frente de pesquisa e desenvolvimento.

## 2. Oportunidade e proposta de valor

| Desafio | Proposta do Atlas |
|---|---|
| Dependência de serviços externos de IA | Possibilitar inferência local e escolha de modelos compatíveis |
| Conhecimento disperso | Organizar contexto, projetos, memória e arquivos |
| Uso passivo da IA na educação | Estimular raciocínio, aprendizagem e autonomia |
| Dificuldade de experimentar soluções de IA | Oferecer um ambiente de pesquisa e avaliação de hipóteses |
| Atividades profissionais repetitivas | Apoiar análise, desenvolvimento e automação assistida por agentes |

O diferencial proposto não é apenas disponibilizar um chat, mas construir experiências especializadas sobre uma arquitetura modular, evolutiva e orientada a diferentes necessidades humanas.

## 3. Três soluções, uma identidade

### 🔵 Atlas Education — Educação e desenvolvimento humano

Destinado a estudantes, professores e instituições de ensino. O objetivo é apoiar o estudo, a compreensão de conceitos, a resolução de problemas e o desenvolvimento da autonomia intelectual. A interface educacional já permite conversação com um modelo local; experiências pedagógicas personalizadas, avaliação de aprendizagem e supervisão específica para menores são evoluções a validar.

![Atlas Education — interface educacional](assets/branding/atlas%20azul.png)

**Proposta de piloto:** cocriar atividades com educadores, comparar respostas e estratégias de aprendizagem, observar compreensão e independência dos alunos, mediante autorizações e instrumentos apropriados.

### 🔴 Atlas Research — Pesquisa e experimentação

Destinado a professores universitários, pesquisadores, laboratórios e centros de inovação. O ambiente Mosaic reúne projetos, conversas, memória contextual e mecanismos de pesquisa em arquivos. A proposta é auxiliar na formulação de hipóteses, organização de evidências, provas de conceito e investigação assistida por IA.

![Atlas Research — interface experimental Mosaic](assets/branding/atlas%20vermelho.png)

**Proposta de piloto:** selecionar um problema de pesquisa, trabalhar com documentos autorizados, avaliar qualidade de recuperação, referências e reprodutibilidade. A seleção independente de modelos por conversa e a validação integral dos fluxos ainda são frentes de evolução.

### 🤖 Atlas Enterprise — Agentes inteligentes e aplicações empresariais

Destinado a empresas, equipes de engenharia, dados, tecnologia e inovação. Incorpora o Agent Harness desenvolvido pelo Igor, com modos de conversa e agente, seleção de modelos locais e mecanismos de utilização de ferramentas. Pretende apoiar planejamento, desenvolvimento de software, análise de informações e automação assistida.

![Atlas Enterprise — interface Agent Harness](assets/branding/atlas%20agentes.png)

**Proposta de piloto:** executar uma tarefa controlada com dados sintéticos, medir qualidade e tempo, verificar permissões e documentar o resultado. A homologação corporativa, as integrações com sistemas de terceiros e os controles de produção permanecem em desenvolvimento.

> As imagens são capturas de interfaces de desenvolvimento. Não representam certificação, resultados de pilotos ou aprovação institucional.

## 4. Arquitetura e estágio tecnológico

```mermaid
flowchart TD
    A[ATLAS.IA — Ecossistema] --> E[Education]
    A --> R[Research / Mosaic]
    A --> H[Enterprise / Agent Harness]
    E --> C[Atlas Core — Python]
    R --> C
    H --> N[Harness — Node.js]
    C --> O[Inferência local — Ollama]
    N --> O
    A -. Evolução planejada .-> D[Dispositivos, robótica e IoT]
```

Azul e Vermelho compartilham o Core Python. O Harness possui backend próprio; a integração completa entre os dois ambientes é uma frente de desenvolvimento. A arquitetura contempla identidade, memória, conhecimento e controles de execução, com diferentes níveis de maturidade.

| Evidência registrada em 11/12/2026 | Resultado |
|---|---|
| Testes automatizados Python na integração original | 403 aprovados; 1 ignorado por limitação de links simbólicos no Windows |
| Testes automatizados Node.js do Harness | 19 aprovados |
| Total de testes aprovados | 422, sem falhas registradas naquela execução |
| Builds dos frontends Azul e Vermelho | Aprovados na integração original |
| Código consolidado | V0 integrada em repositório privado |
| Documentação | Main e master sincronizadas no checkpoint 32fbf48 |

Os resultados acima são evidências técnicas datadas, não uma certificação. A homologação completa em instalação limpa, os pilotos com usuários, a avaliação de segurança operacional e a validação de hardware ainda precisam ser registradas. Não há alegação de produto comercial homologado, clientes, receita ou robô físico fabricado.

## 5. Modelo de negócio e desenvolvimento de mercado

A hipótese de negócio combina três frentes complementares: produto próprio, consultoria tecnológica e capacitação. A pré-incubação deverá ajudar a validar o público, o problema prioritário, a proposta de valor, os canais e a viabilidade de pilotos.

| Frente | Hipótese a validar |
|---|---|
| Educação | Apoio pedagógico e experiências de aprendizagem com IA |
| Pesquisa | Ambientes de experimentação e organização de conhecimento |
| Empresas | Agentes, automação e soluções de dados |
| Consultoria e capacitação | Projetos, provas de conceito e formação técnica |

O Canvas original será apresentado com seus segmentos, canais, recursos, parceiros, receitas e custos qualitativos. Não são assumidos preços, faturamento, contratos ou projeções financeiras sem evidência.

## 6. O que buscamos na pré-incubação

Solicitamos apoio do Parque para transformar a V0 em soluções validadas, com objetivos verificáveis:

- Mentoria tecnológica e de negócios, incluindo arquitetura, segurança, licenciamento e propriedade intelectual.
- Conexão com professores, universidades, laboratórios e empresas interessados em pilotos supervisionados.
- Apoio à definição de métricas de aprendizagem, pesquisa e produtividade, sem antecipar resultados.
- Orientação para dimensionamento de infraestrutura de inferência local e evolução de robótica e IoT.
- Apoio à estruturação de governança, estratégia comercial e preparação de futuras etapas de incubação.

## 7. Roadmap de colaboração

| Fase proposta | Entrega esperada | Critério de avanço |
|---|---|---|
| 1 — Consolidação técnica | Instalação reproduzível e demonstração das três soluções | Testes e evidências registrados |
| 2 — Descoberta e pilotos | Hipóteses e atividades definidas com participantes autorizados | Escopo e indicadores aprovados |
| 3 — Avaliação | Resultados de uso, desempenho, segurança e aprendizado | Evidências revisadas com parceiros |
| 4 — Evolução | Refinamento dos produtos, estratégia de mercado e P&D de hardware | Decisões baseadas nos resultados |

As fases são propostas de trabalho, condicionadas a recursos, autorizações e validações.

## 8. Materiais de apresentação

| Material | Slides | Finalidade |
|---|---:|---|
| 01 — Pitch obrigatório + Canvas | 11 | Apresentação principal do projeto e da proposta de valor |
| 02 — Produto, aplicações e parceiros | 8 | Aprofundamento das soluções e possibilidades de colaboração |
| 03 — Consultoria e evidências | 9 | Competências técnicas e exemplos autorizados de entrega |
| 04 — Arquitetura e evolução | 6 | Discussão técnica sobre software e roadmap |
| 05 — Infraestrutura e robótica | 6 | Discussão de recursos, dispositivos e pesquisa futura |

Os materiais estão organizados no diretório `assets/ppts/` do projeto. A versão HTML de portfólio `ATLAS_Portfolio_Consultoria_v2.html`, quando disponível e autorizada, poderá complementar a apresentação com projetos próprios e laboratório SQL sintético. A equipe deve revisar referências a terceiros antes de qualquer exposição.

## 9. Compromisso com a colaboração

O ATLAS.IA busca construir tecnologia útil, acessível e responsável em conjunto com o ecossistema de inovação. O objetivo da pré-incubação é validar necessidades reais, consolidar a base tecnológica e transformar hipóteses em evidências para os próximos ciclos de desenvolvimento.

**ATLAS.IA — Inteligência ao seu lado. Educação, ciência e aplicações empresariais.**

---

**Base documental:** kit SAVOYA de 27/11/2026, cinco apresentações previstas, relatório ATLAS Investigator, materiais de consultoria e registros de integração e testes de 11/12/2026. As artes do Atlas Mini são conceituais; não há dimensionamento ou orçamento de hardware aprovado. Revisar e aprovar este material antes de compartilhá-lo com o Parque.
