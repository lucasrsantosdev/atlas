# ATLAS.IA — Roteiro de apresentação e revisão interna

**SAVOYA | Pré-incubação | 11/12/2026**
**Uso interno:** Victor, Lucas e equipe. Este arquivo organiza o ensaio, as responsabilidades a combinar e os critérios de aprovação. Não é o material institucional para entregar à banca.

## 1. Objetivo da apresentação

Demonstrar o problema que o Atlas pretende resolver, apresentar as três soluções, comprovar o estágio de desenvolvimento e solicitar ao Parque apoio concreto para os próximos ciclos de validação.

A mensagem central é: **três soluções complementares, uma identidade e uma estratégia local-first. Software primeiro; hardware e robótica como evolução condicionada à pesquisa.**

- Material para o Parque: [Kit institucional SAVOYA](ATLAS_KIT_SAVOYA_V0_1_ATUALIZADO.md).
- Preparação dos computadores: [Instalar e rodar o Atlas](INSTALAR_atlas.md).

## 2. Ordem dos materiais

| Ordem | Material | Slides | Uso durante a sessão |
|---:|---|---:|---|
| 1 | Pitch obrigatório + Canvas | 11 | Apresentação principal: 7 min sugeridos |
| 2 | Produto, aplicações e parceiros | 8 | Aprofundamento, se autorizado: 5–7 min |
| 3 | Consultoria e evidências | 9 | Capacidade de entrega: 5–8 min, se solicitado |
| 4 | Arquitetura e evolução | 6 | Apoio às perguntas técnicas |
| 5 | Infraestrutura e robótica | 6 | Apoio às perguntas sobre recursos e P&D |

Não apresentar os 40 slides em sequência. Confirmar previamente a duração e o formato exigidos pela banca. A demonstração ao vivo entra em um bloco adicional somente se houver tempo e ensaio.

## 3. Pitch — roteiro falado de 7 minutos

| Bloco | Duração | Fala sugerida |
|---|---:|---|
| 1. Abertura | 25 s | Somos o Atlas.IA. Nossa proposta é desenvolver inteligência artificial adaptável, útil e orientada à autonomia das pessoas e organizações. |
| 2. Problema | 35 s | Hoje, conhecimento disperso, dependência de serviços externos e falta de contexto dificultam o uso efetivo da IA. Queremos reduzir essas barreiras. |
| 3. Solução | 45 s | O Atlas evoluiu para três experiências: Education, para estudos; Research, para ciência; Enterprise, para agentes e empresas. Azul e Vermelho compartilham o Core e o Harness possui servidor próprio. |
| 4. Evidência | 40 s | Na integração de 11/12/2026 registramos 422 testes aprovados e dois builds concluídos. Temos interfaces e inferência local demonstráveis, com limitações conhecidas e próximos passos de homologação. |
| 5. Mercado | 40 s | Vamos validar necessidades em escolas, universidades e empresas por meio de descoberta e pilotos autorizados, sem presumir clientes existentes. |
| 6. Negócio | 35 s | Nossa hipótese combina produto próprio, consultoria e capacitação. Queremos validar qual frente gera mais valor e viabilidade. |
| 7. Canvas | 50 s | Destacar proposta de valor, públicos, canais, parceiros, recursos, receitas e custos qualitativos. Não ler cada bloco nem apresentar números sem comprovação. |
| 8. Roadmap | 45 s | Consolidar instalação e segurança, validar os três produtos com usuários e evoluir, conforme recursos, para dispositivos, robótica e IoT. |
| 9. Equipe | 35 s | Apresentar competências e papéis confirmados, valorizando a contribuição do Igor, Fernando e demais integrantes. |
| 10. Pedido ao Parque | 45 s | Buscamos mentoria, conexões para pilotos, orientação de infraestrutura, propriedade intelectual e apoio de pesquisa e desenvolvimento. |
| 11. Encerramento | 25 s | Convidamos o Parque a participar da validação colaborativa do Atlas e da construção dos próximos ciclos de evolução. |
| **Total** | **7 min** | Ajustar ao tempo oficial após ensaio. |

## 4. Demonstração — sequência recomendada

Preparar os cinco terminais usando `INSTALAR_atlas.md` e manter as interfaces abertas. Usar apenas dados sintéticos e executar uma geração por vez, para evitar competição de memória.

| Ordem | Interface | Pergunta ou atividade | Critério de aceite |
|---:|---|---|---|
| 1 | Azul — 5173 | “Explique o conceito de média com um exercício simples, sem dar a resposta de imediato.” | Resposta coerente, com orientação pedagógica; registrar se o modelo atende ao pedido |
| 2 | Vermelho — 5174 | Criar projeto de teste e pesquisar um documento sintético previamente colocado no workspace | Projeto e conversa disponíveis, leitura e referências conferidas; não alegar recuperação automática no chat |
| 3 | Enterprise — 4173 | Em Chat local, com Gemma original, pedir um plano de análise de um conjunto de dados fictício | Resposta coerente e modelo selecionado; não alegar execução real se só houve planejamento |
| 4 | Comparação opcional | Repetir uma pergunta neutra nos dois Gemma, em conversas separadas | Registrar modelo, resposta e tempo; variante experimental somente em sessão técnica supervisionada |

Antes de cada interface, confirmar que o backend correto está ativo. Se uma função falhar, apresentar a captura anterior como **evidência datada**, explicar a limitação e seguir o pitch. Não tentar corrigir código durante a apresentação.

## 5. O que fica, o que sai e o que fica em apoio

| Fica no pitch | Material de apoio | Não apresentar como fato |
|---|---|---|
| Problema, proposta, três soluções, evidência datada, Canvas, equipe e pedido | Arquitetura detalhada, laboratório SQL sintético, portfólio próprio, piloto educacional, robótica e infraestrutura | Clientes, contratos, receita, projeções sem dados, certificação, operação offline integral ou robô fabricado |

Evitar slides institucionais duplicados, listagem de 31 repositórios, SQL de clientes e exposição não autorizada de nomes ou logos. Não incluir a proposta MAUY não executada como entrega. Não divulgar colocação na seleção enquanto as versões divergentes não forem reconciliadas com o documento oficial.

Se utilizado, abrir `ATLAS_Portfolio_Consultoria_v2.html` no Chrome ou Edge. Mostrar projetos próprios (Atlas, Simbiose, Observatório, Power BI GenAI), laboratório SQL sintético e catálogo de serviços. Revisar links e referências de terceiros antes de abrir.

## 6. Pauta de revisão com Victor e equipe

### A. Narrativa e governança

- [ ] Confirmar tempo, formato e requisitos oficiais da banca.
- [ ] Aprovar nomenclatura Education, Research e Enterprise e revisar a consistência dos cinco PPTs.
- [ ] Confirmar nomes, papéis, grafia Victor/Vitor, responsáveis pela fala e pela demonstração.
- [ ] Validar narrativa de produto próprio, consultoria e capacitação; definir pedido concreto ao Parque.
- [ ] Reconciliar informação da seleção com o documento oficial; não afirmar classificação não verificada.

### B. Validação técnica

- [x] Integração original de 11/12/2026: 403 testes Python + 19 Node.js aprovados; um teste de link simbólico ignorado.
- [x] Builds Azul e Vermelho aprovados naquela integração.
- [x] Código V0 integrado ao privado (`1706e23`); documentação publicada em main e master (`32fbf48`).
- [ ] Registrar testes, builds e instalação independente no clone oficial; guardar log, data e commit.
- [ ] Validar conversação nas três interfaces, data, recuperação de conversa e memória, arquivos e permissões.
- [ ] Confirmar comparação Gemma original e experimental em Chat local; manter controles operacionais.
- [ ] Conferir RAM, CPU/GPU, disco, latência e concorrência; validar eletrônica, CAD e controle com o responsável técnico.
- [ ] Preparar capturas de contingência, sem dados sensíveis.

### C. Pilotos, proteção e aprovação

- [ ] Confirmar piloto docente, público, autorizações, instrumentos e critérios de avaliação.
- [ ] Revisar licenças dos modelos, confidencialidade, propriedade intelectual e referências a terceiros.
- [ ] Confirmar permissões dos integrantes no GitHub privado; configurar proteção de main e master.
- [ ] Revisar e aprovar o kit institucional antes de compartilhar externamente.
- [ ] Aprovar V1.0 após revisão, preservando o histórico V0.

## 7. Registro de decisões do ensaio

| Item | Responsável (a definir) | Decisão / evidência |
|---|---|---|
| Pitch e tempo oficial | | |
| Demonstração e contingência | | |
| Testes no clone oficial | | |
| Educação e piloto docente | | |
| Arquitetura, segurança e licenças | | |
| Pedido ao Parque | | |

**Critério de liberação:** pitch ensaiado no tempo acordado, demonstração validada ou contingência preparada, evidências revisadas e autorização da equipe para apresentação. A V0 não deve ser apresentada como produto de produção homologado.

---

Referências de trabalho: kit SAVOYA original de 27/11/2026, cinco PPTs, inventário ATLAS Investigator, mapas SQL e portfólio V2.0. O inventário de novembro não executou testes. Os resultados automatizados de dezembro correspondem à integração original. Os SQLs originais não acompanham o kit e as artes Mini são conceituais.
