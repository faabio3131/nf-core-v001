# #654 — Fechamento da certificação Web: P3, investigações e cenários isolados

Estado: candidata em validação (PR #659, Draft). Não integrada, não publicada.
Base: main `9c23a773f31487fa9c7e5b03969402ca1220aab0`; production `cfc5b2df653a0d77419bca4c788b88037517fc20`.
Parecer anterior: auditoria da PR #658, WEB_CERTIFICATION_PENDING (0 P0/P1/P2, 4 P3, 4 cenários NOT_VERIFIED).

## Bloco 1 — Correções (somente `portal/app.js`)

| ID | Causa raiz | Correção | Regressão |
|---|---|---|---|
| P3-01 | `fieldLabel`/`termLabels` sem `mutable`, `activation`, `password_recovery`; `unit_ids: null` virava "—" | Rótulos PT-BR; `null` = "Todas as unidades autorizadas" | `web_p3_closure_654.spec.js` P3-01 |
| P3-02 | Texto fixo do aviso de inutilização citava "backend" | "A produção exige autorização específica concedida pelo NFCore." | P3-02 |
| P3-03 | `shown([])` devolvia `""` | Estado vazio explícito: genérico "Nenhum item" e rótulos por campo | P3-03 (2 testes) |
| P3-04 | Contagens exibidas por `String(number)` | `Intl.NumberFormat("pt-BR")` só para `used`, `limit`, `remaining`, `unit_count`, `attempt_count` | P3-04 |
| P3-05 (novo) | Regime federal exibido como `slice(0,10)` do ISO ("2026-01-01") | Data civil em dd/mm/aaaa, sem deslocamento de fuso | `web_scenarios_pg_654.spec.js`, 4 fusos |
| O-01 | Ambientes não tem campo de estado; `rowElement` usava `enabled: true` como selo | Selo booleano nomeia o campo: "Habilitado: Sim" | O-01 |

Consumidores de `shown()` avaliados antes de mudar o caso da lista vazia: objetos aninhados, `displayField` (detalhes do registro e células de linha), linhas de projeção, valores de plano, opções de `<select>` e papel. Todos são apenas exibição; nenhum usa o texto vazio como condição. Identificadores, versões, códigos, valores canônicos e payloads não são formatados.

## Bloco 2 — Investigação funcional

### Formulário de revisão de substituição NFS-e de Cajamar sem perfil fiscal
- **Causa raiz:** `appendCajamarSubstitutionReview` exige apenas as permissões `document.issue` e `document.cancel` e a presença de `reviewCajamarSubstitution` em `configured_fiscal_operations`. Essa lista vem do executor canônico do processo (`portal_runtime.snapshot`), igual para todos os tenants, e não do perfil fiscal da unidade. A preparação de Extrema, por outro lado, lê o perfil vigente (GET tax-reform).
- **Contrato aplicável:** `FiscalApplicationService.review_prepared_cajamar_substitution` é somente pré-análise. Exige homologação, NFS-e original AUTORIZADA e candidata reservada no mesmo escopo, emitente e jurisdição IBGE 3509205 e XML autorizado arquivado. Caso contrário, responde 409 `CAJAMAR_SUBSTITUTION_SOURCE_NOT_READY` ou 400. Nunca transmite: `official_fiscal_confirmation=false`. O cliente também recusa envio fora de homologação.
- **Impacto:** somente de descoberta na interface. Um tenant sem unidade em Cajamar vê um formulário que sempre será recusado. Não há efeito fiscal, vazamento nem bypass.
- **Severidade:** P3 (UX/consistência). O mesmo padrão em nível de tenant se aplica às demais ações municipais revisadas (Osasco, Santana de Parnaíba, Jundiaí, Guarulhos e substituição de Extrema).
- **Solução recomendada (exige decisão):** condicionar as ações municipais ao perfil vigente da unidade, com a mesma leitura escopada da preparação de Extrema, de forma uniforme. Sem mudança no backend. Não implementada nesta candidata, por alterar a descoberta de mais de dez fluxos municipais.

### Selo booleano sem identificação em Ambientes
Corrigido como O-01 (acima). O contrato da superfície lista apenas pares unidade/ambiente habilitados (`enabled` sempre `true`).

### Conta de testes SISTEM e assinatura em período de teste
O proprietário declarou que a SISTEM é a conta de testes e que o período de teste foi prorrogado intencionalmente; a natureza de conta de testes não é defeito.
- **Leitura disponível (captura de 05/12/2026 01:25 UTC, somente GET):** a superfície de cobrança do backend devolvia `starter`/`trial`, início 11/11/2026 22:19:24 UTC e fim 25/11/2026 22:19:24 UTC, fonte `canonical_subscription`. O Portal exibia os mesmos valores ("Período de teste", fim 25/11/2026 19:19:24 BRT). A Auditoria do tenant tinha 74 eventos (`organization.onboarded`, `unit.onboarded` e 72 `fiscal_intent.recovered`), nenhum comercial.
- **Código:** o NFCore não tem operação de prorrogação de teste. `CommercialTrialService` tem `expire` e `convert`, sem chamador agendado em `src/`; um teste com `period_end` vencido continua `trial` até alguém invocar `expire`.
- **Conclusão:** backend e Portal concordam entre si. A prorrogação declarada não aparece na assinatura canônica nem na auditoria do NFCore. Por isso, não está comprovada divergência entre prorrogação registrada e Portal, e o item não é classificado como defeito. Identificadores, data nova e histórico auditável dependem de leitura ao vivo com sessão do proprietário, ou da fonte onde a prorrogação foi registrada.

## Bloco 3 — Cenários antes NOT_VERIFIED

`tests/e2e/web_scenarios_pg_fixture.py` sobe o Portal real e o FastAPI real (`build_postgres_runtime_composition`) sobre um schema PostgreSQL descartável em loopback, com dados sintéticos. Servidores: 4177, com Bling multi-instalação composto pelas rotas canônicas, e 4178, sem Bling, como em produção hoje. A fronteira externa do Bling (HTTP/OAuth) nunca é chamada. Segredos sintéticos são gerados por processo, gravados com permissão 0600 e descartados. A única interceptação no navegador atrasa uma resposta real, para observar o estado de carregamento.

| Cenário | Prova |
|---|---|
| Extrema positivo | Perfil MG/3125101 vigente: formulário visível em homologação, oculto em produção, sem POST |
| Negativos | Unidade SP e unidade sem perfil: formulário oculto; aviso de perfil não confirmado |
| Isolamento | Operador restrito vê apenas `unit-a` e recebe 403 em `unit-b`; tenant-b, com o mesmo id `unit-a`, não recebe o perfil MG |
| Datas civis × fusos | America/Sao_Paulo, UTC, Asia/Tokyo e America/Los_Angeles: regime federal "01/01/2026" em todos; instante da Auditoria no fuso do navegador |
| Capacidades | Declarada/não declarada pela matriz governada (CONTRACT_ONLY); unidade sem perfil = bloqueada |
| Bling | Carregando → vazio → vínculo e empresa cadastrados via rotas reais → listada; sem composição: indisponível (404, mesmo contrato da produção) |

Limites: são testes isolados, não execução em produção. Não houve homologação externa nem conexão OAuth real com o Bling.

## Gates seguintes
CI integral no HEAD exato, T2 efetiva, autorização específica de merge, publicação governada e reexecução das 92 combinações no SHA publicado. O freeze do cron continua. Sem Etapa B ou UIR-001 até o aceite formal da certificação Web.
