# #654 — Fechamento da certificação Web: P3, investigações e cenários isolados

**CURRENT — 06/12/2026 BRT:** PR #659 integrada na main; PR #663 publicada na production; **WEB_CERTIFICATION_PASS / OWNER_ACCEPTED**. **CRON_RELEASE_PASS** às 13:35:05 BRT. Freeze ausente; ciclo natural e invariância da produção comprovados. O checkpoint anterior permanece histórico; ver encerramento ao final. O texto de investigação e os testes abaixo preservam a evidência histórica da candidata; não devem ser executados novamente por mera leitura.

**Base histórica da candidata #659:**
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

## Gates históricos da candidata #659
CI integral, T2, merge, publicação e 92 combinações concluídos e aceitos no escopo descrito no checkpoint abaixo. Liberação do cron permanece pendente.

## Checkpoint de continuidade — 06/12/2026 BRT

### Identidade, provas e limites

| Marco | Estado | Evidência |
| --- | --- | --- |
| #659 integrada em main | MERGED / CI PASS | `6c054146875cfdc401026905396db87702970f91`; [CI #47607362241](https://github.com/faabio3131/nf-core-v001/actions/runs/47607362241), [governança #47607362219](https://github.com/faabio3131/nf-core-v001/actions/runs/47607362219) |
| #663 integrada em production | MERGED / T2 / CI PASS | `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff`, árvore `ab9777cf6ed7f1acbea7f9cac6517facf6d92603`, base `cfc5b2df653a0d77419bca4c788b88037517fc20`; [T2 efetiva](https://github.com/faabio3131/nf-core-v001/actions/runs/47658960926), [CI production](https://github.com/faabio3131/nf-core-v001/actions/runs/47659020906) |
| Publicação coordenada | DEPLOY REPORTED PASS; identidade reconferida por SSH | [Registro operacional de 11:28 BRT](https://github.com/faabio3131/nf-core-v001/issues/654#issuecomment-7459062991); backup/checksum, restore isolado de 56 tabelas, API/Portal/Worker/PostgreSQL, fiscal v23, Cakto v3 e paridade de ciphertext A1 registrados pelo executor |
| Recertificação Web | WEB_CERTIFICATION_PASS | [Parecer de 11:40 BRT](https://github.com/faabio3131/nf-core-v001/issues/654#issuecomment-7459652191): 23 superfícies x 4 viewports efetivos, 92/92; P3-01..04 e selo Ambientes aprovados; zero pageerrors; Bling indisponível com falha fechada |
| Evidências | 232 arquivos conferidos pelo executor | 184 capturas, 46 pranchas e 2 JSON sanitizados; SHA-256 do manifesto `a0ee197e7082b04e0f77e869b37bbb770db2cbdd06b0448ead272e3770211768`; originais privados, não reinspecionados nesta rodada documental |
| Cenários complementares | PASS no ambiente isolado | Frontend, FastAPI e PostgreSQL reais; Extrema positivo/negativos, isolamento, datas civis em quatro fusos, capacidades e estados Bling; atraso controlado da resposta para loading; não houve OAuth externo |
| Aceite do proprietário | OWNER_ACCEPTED | [#654](https://github.com/faabio3131/nf-core-v001/issues/654#issuecomment-7459937406), [#447](https://github.com/faabio3131/nf-core-v001/issues/447#issuecomment-7459937916); liberação do cron especificamente autorizada **sob condições**, não automaticamente |
| Cron | CRON_RELEASE_PENDING / PREFLIGHT_INCOMPLETE | Última verificação 12:46:57 BRT; freeze ativo; processo de preflight encerrou com exit 1 na sequência de verificações do Worker |
| UIR-001 1C-2b-1 | AGUARDA CRON GATE | Retomar o checkpoint existente da Onda 1, sem repetir blocos integrados nem tocar nas candidatas concorrentes |

A CI no SHA integrado em production comprova 7.592 testes Python aprovados (um skip preexistente), 31 frontend e 127 Playwright. O estado fechado da #654 precedeu o aceite formal; os comentários posteriores reconciliam esse marco. Certificação Web não equivale à certificação independente integral da V1, recuperação criptográfica/escrow A1, OAuth externo ou homologação fiscal real.

### Último preflight no host (somente leitura)

Canal: SSH administrativo existente para a Contabo; host e identidade conferidos, sem alteração de credenciais ou elevação da chave de auditoria do Plano B. Hora inicial UTC `2026-12-06T15:46:57Z`. Comando terminou em 12,17 s com código 1. Não houve release, reinício, mudança de configuração, DDL ou escrita no banco.

| Controle | Resultado observado |
| --- | --- |
| SHA no checkout, marker, HEAD remoto de production, árvore e checkout limpo | PASS |
| Arquivo de lock oficial e aquisição exclusiva durante a leitura | PASS; lock liberado ao encerrar o processo |
| Freeze | ACTIVE |
| Marcador de falha | Sem conteúdo de falha (teste `! -s .failed-sha` passou) |
| deploy.sh e deploy-lib.sh | SHA-256 iguais aos blobs da release |
| Cron | Serviço ativo; uma entrada do usuário para deploy canônico, periodicidade */5 |
| API e Portal | Running/healthy; revisão da imagem, tags correntes, imagem anterior distinta com revisão cfc5b2df e hash de Compose iguais, PASS |
| Worker | Running/healthy, PASS; controles de revisão/tag/rollback/hash Compose não chegaram ao marcador final de PASS |
| PostgreSQL | Listagem docker mostrou healthy; asserção explícita posterior não foi atingida |
| Smoke local e HTTPS da execução atual | NÃO EXECUTADO pelo abortamento do preflight |
| Causa do exit 1 | NÃO IDENTIFICADA; não inferir corrupção, divergência real do Worker ou falha de rollback |

### Sequência de retomada obrigatória (não duplicar trabalho)

1. Reconfirmar SHA, marker, árvore, ausência de mudança concorrente, freeze e lock. Diagnosticar individualmente e em leitura cada asserção do Worker (revisão do container/imagem, tag controlada, imagem e revisão de rollback, hash de Compose), com status explícito. Comparar com autoridade canônica de deploy e a evidência da #663; distinguir erro da asserção de desvio operacional. Não retaggear, reconstruir, reiniciar, remover marcador de falha ou editar Compose para obter PASS artificial. Correções que excedam a autorização exigem gate próprio.
2. Concluir preflight: lock, saúde dos quatro serviços produtivos, identidade dos scripts e containers, rollback 3/3, ausência de deploy concorrente, guard de schema somente leitura e controles protegidos; smoke local e HTTPS. Reusar a prova de backup/restore da #663 no seu escopo e conferir sua integridade/disponibilidade, sem presumir novo restore do A1. Não executar migrations.
3. Somente com preflight integral PASS, reconferir sob o lock oficial e retirar **apenas** o freeze autorizado. Não alterar crontab, branch, scripts, flags, credenciais ou outros SaaS. O executor canônico deve impedir mudança automática com Worker existente sem autorização coordenada por SHA.
4. Observar um ciclo **natural** do cron de cinco minutos. Como o caso de SHA igual sai com código 0 sem marcador novo de deploy no log, comprovar disparo e término pela evidência do daemon/sessão, ausência de mudança/rollback e identidade contínua de marker, SHA, containers e saúde. Execução manual não substitui ciclo natural. Se houver anomalia, restabelecer freeze de modo seguro sob lock, registrar NO_GO e tratar a causa.
5. Atualizar #654 e #447 com horários, checks, evidência do ciclo e estado final; só então registrar `CRON_RELEASE_PASS`. Reconciliar esta documentação e AGENTS/cronograma/ledgers sem promover outros estados por associação.
6. Retomar UIR-001 — 1C-2b-1 conforme ADR existente, revalidando CURRENT e último checkpoint do supervisor. Sem Etapa B, v24–26, efeito fiscal real ou promoção automática. Preservar as PRs concorrentes #639, #641, #642 e #653. 

### Pendências independentes e escopo

- [#661](https://github.com/faabio3131/nf-core-v001/issues/661): assinatura de testes SISTEM preservada; portal/backend exibiam 25/11/2026; nova data e evento de prorrogação ainda não comprovados. Não classificar a natureza da conta como defeito; investigar ciclo comercial em frente própria.
- [#662](https://github.com/faabio3131/nf-core-v001/issues/662): decisão arquitetural de apresentação municipal por perfil vigente da unidade, sem enfraquecer autoridade fiscal do servidor. Não presumir aprovada ou implementada.
- A1: não promover paridade de registros cifrados e integridade do backup a prova de descriptografia, custódia externa ou recuperação criptográfica.
- Não alterar estados/IDs/ordem/percentuais dos 59 itens ou do BUILD. Esta reconciliação é documental, sem novos testes de runtime ou autorização implícita de merge/deploy. #639 e #653 também modificam documentos canônicos; reconciliar aditivamente quando suas candidatas forem retomadas.
- Certificação independente integral pelo Claude Code permanece obrigatória após concluir a construção interna V1.

## Encerramento operacional — 06/12/2026 13:35:05 BRT

**Estado final: WEB_CERTIFICATION_PASS / OWNER_ACCEPTED / CRON_RELEASE_PASS.** As etapas 1–5 da sequência anterior foram concluídas; a etapa 6 fica liberada no escopo do ADR aprovado. Evidências registradas em [#654](https://github.com/faabio3131/nf-core-v001/issues/654#issuecomment-7460861696) e [#447](https://github.com/faabio3131/nf-core-v001/issues/447#issuecomment-7460862237).

| Controle | Evidência observada | Estado |
|---|---|---|
| Identidade e concorrência | checkout, marker, HEAD remoto, árvore e scripts canônicos iguais; lock exclusivo reconfirmado | PASS |
| Causa do preflight anterior | consulta Compose omitira overlays `compose.worker.opt-in.yml` e `compose.worker.host-db.override.yml`, perfil `worker-authorized` e referência da identidade existente; nenhuma inconsistência produtiva | RESOLVIDA SEM ALTERAÇÃO |
| Compose efetivo | API, Portal e Worker: hashes efetivos iguais aos registrados nos respectivos containers; identidade do Worker montada somente leitura | 3/3 PASS |
| Saúde e rollback | API, Portal, Worker e PostgreSQL saudáveis; Worker sem restart; imagens correntes e anteriores certificadas 3/3 | PASS |
| Schema | guard canônico `--assert-current-production`: READ_ONLY CURRENT, no migration needed; política conhecida 1–26/Cakto 3 não implica instalação v24–26. Fiscal v23/Cakto v3 preservados | PASS |
| Backup | `nfcore-20261206-152624.dump` checksum conferido, TOC 243; restore isolado da #663 registrado anteriormente, não repetido | PASS |
| Liberação | cron canônico */5, lock oficial mantido durante retirada exclusiva do freeze, às 13:33:41 BRT | PASS |
| Ciclo natural | 13:35 BRT; processo cron→sh→flock→deploy.sh, PIDs 2259659/2259667/2259669, observado até término; FETCH_HEAD atualizado 13:35:01 | PASS |
| Invariância | mesmo SHA production/checkout/origin/marker `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff`, snapshots de ID/imagem/RestartCount/StartedAt dos 4 containers iguais; log sem delta; smoke local e HTTPS PASS | PASS |
| Pós-ciclo | consulta independente exit 0: freeze ausente, cron ativo, 4/4 healthy, sem conteúdo .failed-sha, FETCH_HEAD confirmado; último log FROZEN anterior (13:30:01 BRT) | PASS |

**Limites da evidência:** journal administrativo não acessível pela sessão. O processo natural foi observado por árvore de processos e término, FETCH_HEAD e invariância; não se capturou diretamente o código de saída do processo cron. O shell monitorador saiu 1 por CR residual do transporte PowerShell após emitir os marcadores PASS (não uma falha do deploy). A verificação independente posterior saiu 0. Nenhum serviço foi recriado, nenhuma configuração/cron/credencial alterada, nenhuma migration aplicada. O freeze não precisa ser removido novamente. Não promover os checks do cron a homologação fiscal externa, recuperabilidade criptográfica A1 ou certificação integral da V1.

**Próxima fatia:** UIR-001 1C-2b-1 sobre main certificada, [ADR-UIR-002 aprovado e integrado #649](https://github.com/faabio3131/nf-core-v001/pull/649#issuecomment-7416345570). Somente PREPARE distinto de ISSUE, extensão `fiscal.service.prepare`, packs autorizados, preflight fail-closed, queryCapabilities/schema v2 e testes sintéticos/negativos. Manifesto conserva indisponibilidade da rota. Matriz real vazia. Não antecipar 2b-2..5, não tocar nas PRs concorrentes ou em produção. Exigir CI própria e gates de revisão/merge por SHA. #661 e #662 permanecem independentes; auditoria integral pelo Claude Code após construção interna.
