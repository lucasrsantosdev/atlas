# RC1 — consolidação parcial

Executado: 222 testes, cobertura 83,23%. Preservados os 208 testes anteriores.
Novos testes: isolamento de tenant nos 13 perfis com embeddings simulados; persistência e adulteração da cadeia de auditoria SQLite.

| Gate | Estado |
|---|---|
| 1 regressão | Aprovado localmente |
| 2 PostgreSQL | Parcial, não executado |
| 3 OIDC | Parcial |
| 4 SSO LDAP MFA | Pendente |
| 5 TLS e repouso | Parcial |
| 6 auditoria | Parcial: cadeia integrada mediante chave, PostgreSQL e âncora externa não homologados |
| 7 recuperação | Parcial |
| 8 resiliência | Parcial: embeddings integrados |
| 9 cache concorrência | Parcial |
| 10 observabilidade | Parcial |
| 11 Qdrant real | Pendente |
| 12 modelos reais | Pendente |
| 13 frontend backend | Parcial |
| 14 carga segurança | Parcial |
| 15 offline | Pendente |
| 16 cobertura | Aprovado localmente |
| 17 main | Pendente |
| 18 encerramento | Pendente |

## Operação
Configure ATLAS_AUDIT_KEY_FILE apontando para arquivo privado com pelo menos 32 bytes aleatórios. Monte-o somente leitura no container e configure a variável no serviço API. Sem essa configuração a auditoria anterior permanece ativa. Não versionar a chave. Registros históricos não são retroativamente assinados. Retenha a cabeça da cadeia externamente para detectar truncamento. A cadeia não substitui armazenamento imutável.

O script scripts/homologation.ps1 executa regressão e smoke check, não certifica todos os gates. Docker indisponível no ambiente de geração. Não houve reconciliação com main nem homologação comercial.
