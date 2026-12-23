# CURRENT — Master v4.2 — cronograma único e oficial do NFCore V1 — 17/12/2026

> **Estado:** ADOTADA pelo proprietário em 17/12/2026 como cronograma único e oficial. R0 (documentação) integrado à main na [PR #705](https://github.com/faabio3131/nf-core-v001/pull/705), commit `3f2023973fdfdb95f369a6c6d461deccfc1a6cf8`, sem deploy. Matriz de lançamento aprovada em 17/12/2026 (NFC-e completa na expansão como prioridade 1; Cajamar na matriz inicial com limitações registradas; Santos, Salto e Louveira preservados). R1 (engenharia de operações) integrado pela [PR #706](https://github.com/faabio3131/nf-core-v001/pull/706), com CI pós-merge aprovada e sem ativação externa ou deploy. Construção interna 51/51 DONE_CERTIFIED_INTERNAL. Certificação comercial definitiva **não declarada**: R1, R2 e R3 e as homologações H01–H06 continuam obrigatórios.

## 1. O que a v4.2 consolida

A v4.2 une, sem apagar histórico, dois cronogramas que corriam em paralelo:

| Cronograma anterior | Papel até 16/12/2026 | Papel na v4.2 |
|---|---|---|
| Master v4.1 (51 entregas internas T01–T33 + ERP-01–18, H01–H06), texto em `docs/NFCORE_CENTRAL_ECONOMIA_FISCAL_EXECUTION_SCHEDULE.md` e XLSX na Biblioteca do proprietário | construção interna | bloco **I** (fechado, 51/51) e blocos **H01–H06** (inalterados) |
| Plano histórico de 59 IDs: `docs/NFCORE_V1_COMPLETION_MASTER_EXECUTION_SCHEDULE_2026-10-05.md` (autoridade de escopo) e `docs/NFCORE_V1_EXECUTION_LEDGER.md` (estado e prova) | lançamento V1 | 32 IDs aceitos preservados; os 27 restantes distribuídos em R0–R3 e H01/H05 sem duplicação |
| Plano BUILD (`docs/NFCORE_V1_BUILD_INTEGRATION_EXECUTION_2026-10-18.md` + ledger BUILD) | integração | preservado como histórico; não há tarefa nova nele |

Regra de autoridade: daqui em diante o estado do NFCore V1 é lido neste documento. O ledger de 59 IDs continua sendo o registro de prova por ID e continua validado por `scripts/check_nfcore_plan.py`, sem alteração do validador. O XLSX da v4.1 na Biblioteca do proprietário ainda precisa ser reconciliado com a v4.2; isso fica como pendência documental do proprietário, fora do repositório.

## 2. Bloco I — construção interna (fechado)

51/51 DONE_CERTIFIED_INTERNAL. Última entrega: **T33** (Folha e DP no Portal, jornada da admissão ao dossiê). [PR #704](https://github.com/faabio3131/nf-core-v001/pull/704) integrada em 17/12/2026 01:10 UTC; candidata `e6b0dfa97d3012fc82ce615fd31de55515c9ab44` → main `10330c57b6c79394facbc438c8f7e11c73cfd436`, mesma árvore `ecb699c4e43c32ab9bb762baf9efb239a16eb55c`. Na candidata: [CI #4094](https://github.com/faabio3131/nf-core-v001/actions/runs/49935381772), governança #3495, PR Block Completeness #1976 e evidência XSD T28 #18 aprovadas. Na main: [CI pós-merge #4095](https://github.com/faabio3131/nf-core-v001/actions/runs/49948159257) e [governança #3496](https://github.com/faabio3131/nf-core-v001/actions/runs/49948159705) aprovadas. Auditoria independente de 17/12/2026 sem achado crítico.

Regras que continuam valendo: preservar as 51 entregas; não reconstruir funcionalidade existente; não duplicar autoridades ou serviços; não reiniciar fases comprovadas; ausência documental não é ausência de implementação; implementação existente não é homologação comprovada.

## 3. Blocos de lançamento

| Bloco | Natureza | Conteúdo | Autorização |
|---|---|---|---|
| **R0** | Documentação | D1 ledger reconciliado; D2 matriz de lançamento; D3 índice de runbooks Contabo; D4 decisão de segredos e promoção; D5 política LTV; D6 matrizes de prontidão A–D | integrado pela #705; sem deploy |
| **R1** | Engenharia | E1 monitoramento externo sem custo e alertas fora do servidor; E3 correção de backup (RPO 15 min, cópia cifrada fora do servidor, restauração isolada). E2 não acionado (NFC-e na expansão) | implementação integrada pela #706 em `c17c9871b26f00a08f3358d11f148fc47dec9cc9`; [CI pós-merge](https://github.com/faabio3131/nf-core-v001/actions/runs/50373881457) e [governança](https://github.com/faabio3131/nf-core-v001/actions/runs/50373881464) aprovadas. Ativação externa e alteração produtiva exigem autorização específica |
| **R2** | Certificação operacional interna | C1 smoke da release atual com onboarding e Worker; C5 restauração isolada a partir da cópia externa cifrada, com RPO ≤ 15 min medido; C6 Go/No-Go e promoção da main atual | pendente; deploy exige autorização específica |
| **R3** | Certificação comercial real | C2 compra controlada, claim, login OWNER e reembolso; C3 eventos de ciclo de vida Cakto; C4 conciliação contra a conta real | pendente; compra real exige autorização específica |
| **H01–H06** | Homologação externa | inalteradas em relação à v4.1. H01 limitada às células da matriz aprovada; H05 piloto controlado; H06 virada fiscal de produção | pendente |

Ordem: R0 → R1 → R2 → R3 → H01–H06. R1, R2 e R3 são obrigatórios (determinação 6). Pela regra do proprietário, homologação externa não bloqueia certificação interna.

Contexto operacional: o NFCore ainda não tem clientes ativos. A atualização da produção (branch `production` em `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff`, 06/12/2026, 355 commits atrás da main) será planejada depois do R0, aproveitando a janela pré-comercial, sem transição de versões para clientes ativos e preservando configurações, certificados, integrações, dados, backup e rollback. Deploy e alterações produtivas exigem autorização específica.

## 4. Distribuição dos 27 IDs sem aceite

| ID | Classe | Bloco v4.2 | O que fecha o ID |
|---|---|---|---|
| NFV1-P05-T03 | B | R2 (C1) | smoke da release atual com onboarding e Worker |
| NFV1-P05-T04 | B | R3 (C2) + H01 | fecha com a compra controlada e com a homologação |
| NFV1-P05-T05 | A | R0 | registro do ensaio de rollback de 06/12 (#663, 3/3) |
| NFV1-P07-T01 | B | R0 (D2) | aprovação da matriz de lançamento |
| NFV1-P07-T02 | B | R1 (E2, condicional) + H01 | engenharia só para células sem transporte escolhidas |
| NFV1-P07-T03 | A | R0 (D5) | política LTV aprovada |
| NFV1-P07-T04 | A | R0 | registro dos testes de contrato existentes |
| NFV1-P08-T01 | A | R0 | registro do provedor Cakto ativo (decisão de 09/11) |
| NFV1-P08-T02 | B | R3 (C2) | compra real controlada com reembolso |
| NFV1-P08-T03 | B | R3 (C3) | eventos de ciclo de vida Cakto |
| NFV1-P08-T04 | B | R3 (C4) | conciliação contra a conta real |
| NFV1-P09-T04 | B | R1 (E3) + R2 (C5) | correção de backup e prova de restauração |
| NFV1-P09-T05 | A | R0 (D3) | índice de runbooks Contabo |
| NFV1-P10-T01 | D | H01 | credenciais oficiais |
| NFV1-P10-T02 | D | H01 | homologação oficial |
| NFV1-P10-T03 | D | H01 | evidências oficiais por célula |
| NFV1-P10-T04 | D | H05 | piloto controlado |
| NFV1-P11-T01 | A | R0 (D4) | decisão de segredos sem GSM |
| NFV1-P11-T02 | A | R0 | registro de DNS/TLS vigentes (health 4/4 em 06/12) |
| NFV1-P11-T03 | C | R1 (E1) | monitor externo e alertas fora do servidor |
| NFV1-P11-T04 | A | R0 (D4) | promoção pelo runbook P0 |
| NFV1-P12-T01 | B | R0 (D6-A) + H01 | matriz A; parte real em H01 |
| NFV1-P12-T02 | B | R0 (D6-B) + R3 | matriz B; fecha com P08 |
| NFV1-P12-T03 | A | R0 (D6-C) | matriz C |
| NFV1-P12-T04 | C | R1 + R2 (D6-D) | fecha com P11-T03, P09-T04 e matriz D |
| NFV1-P12-T05 | D | H05 | prontidão comercial com piloto |
| NFV1-P12-T06 | B | R2 (C6) | Go/No-Go humano e promoção da main atual |

Contagem: A 9, B 11, C 2, D 5. Detalhe por ID com evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

Nenhum ID foi marcado como concluído no ledger: o validador exige ordem sequencial e o primeiro ID aberto (P05-T03) pertence ao R2. As classes e os blocos estão registrados em cada item do ledger como reconciliação R0.

## 5. Escopo exato do R1 (autorizado em 17/12/2026)

| Item | Obrigatório | Entrega | Fecha |
|---|---|---|---|
| E1 | Sim | Monitor HTTP externo de `/health/ready` da API e do Portal na conta Better Stack já existente (plano gratuito) e heartbeat do backup e do cron de deploy (Healthchecks.io gratuito ou heartbeat Better Stack, se o plano gratuito permitir). Entrega de alertas fora do servidor a partir de `runtime/alert_rules.py` (hoje sem entrega externa) por e-mail ou webhook do serviço escolhido. Sem assinatura nova paga | NFV1-P11-T03; parte de NFV1-P12-T04 |
| E3 | Sim (RPO confirmado no repositório) | Cópia cifrada do banco fora da VPS, alvo único de RPO registrado (recomendado 15 min com arquivamento contínuo de WAL; mínimo, dump frequente com envio externo), retenção 7 diárias + 4 semanais, teste de restauração a partir da cópia externa e alerta de falha de backup. Revisão dos runbooks de `WP_WEB_08` para Contabo | NFV1-P09-T04 (engenharia); prova no R2 |
| E2 | Não acionado | A matriz aprovada não inclui célula sem transporte. NFC-e completa, São Paulo capital e PDF municipal ficam na expansão | NFV1-P07-T02 segue em H01 |

Itens determinados pelo proprietário em 17/12/2026: monitoramento externo da API e do Portal; saúde do Worker e do banco; validade dos certificados TLS; alertas de falhas operacionais; monitoramento da execução dos backups; backup cifrado fora do servidor; RPO máximo de 15 minutos; política de retenção e recuperação; teste de restauração em ambiente isolado; documentação e procedimentos operacionais; testes automatizados aplicáveis. Serviços gratuitos e infraestrutura existente primeiro; nenhuma contratação paga sem autorização. Construção em branch própria (`feat/nfcore-v1-r1-ops-monitoring-backup`), detalhada em `docs/operations/NFCORE_V1_R1_MONITORING_BACKUP_2026-12-17.md`.

Fora do R1: compra real, eventos Cakto reais, deploy, promoção, homologação fiscal.

## 6. D6 — Matrizes de prontidão A–D

### Matriz A — funcional (NFV1-P12-T01)

| Critério | Evidência interna | Pendência real |
|---|---|---|
| Emissão, consulta, cancelamento por célula do lançamento | testes de runtime e E2E citados na reconciliação de 19/11; CI #4094/#4095 | respostas oficiais em H01 |
| Portal único, RBAC, tenant | P01-T03, P02-T04 aceitos | nenhuma |
| Central de Economia Fiscal, Folha/DP, Hub ERP | bloco I 51/51 | integrações reais em H01–H06 |

### Matriz B — comercial (NFV1-P12-T02)

| Critério | Evidência interna | Pendência real |
|---|---|---|
| Aquisição, trial, claim, lifecycle | P03-T01..T05 aceitos; `application/commercial_claim.py`, `application/commercial_fulfillment.py` | compra controlada (R3) |
| Provedor de pagamento | Cakto ativo desde 09/11 (AGENTS.md) | KYC, webhook e eventos reais (R3, verificação Cakto) |
| Faturamento via FM Command | ingresso S2S existente | vínculo S2S real (verificação Command) |

### Matriz C — técnica de produção (NFV1-P12-T03)

| Critério | Evidência | Pendência real |
|---|---|---|
| HEAD final com CI verde | main `10330c57`, CI #4095 e governança #3496 | nova CI na data da promoção (R2) |
| Migrations governadas | `scripts/ci/migration_guard.py`; schema v1–23 no runbook P0 | conferência de schema da produção no plano de atualização |
| Imagens e compose | `deploy/contabo/compose.prod.yml`, digests e label OCI em `deploy/contabo/deploy.sh` | nenhuma documental |

### Matriz D — operacional (NFV1-P12-T04)

| Critério | Evidência | Pendência real |
|---|---|---|
| Disponibilidade monitorada de fora | nenhuma (Better Stack sem monitor do NFCore) | E1 |
| Alertas fora do servidor | `runtime/alert_rules.py` sem entrega externa | E1 |
| Backup e RPO | dump diário local, 7 dias | E3 + C5 |
| Rollback | ensaio 3/3 em 06/12 (#663) | repetir na promoção (R2) |
| Runbooks | índice D3 | revisão Contabo no R1 |

### Expansão nacional — ordem

1. NFC-e modelo 65 completa e contingência offline/EPEC (prioridade 1 depois do lançamento; implementação existente preservada).
2. Lacunas de Cajamar GAP-CAJ-02 (substituição) e GAP-CAJ-03 (PDF municipal), quando o contrato municipal for comprovado.
3. Demais itens da seção 4 de `docs/coverage/NFCORE_V1_LAUNCH_MATRIX_PROPOSAL_2026-12-17.md`, incluindo regime normal de Santos e o canal de pessoa física de Louveira.

### Curadoria documental nacional — controle de execução (22/12/2026)

A execução documental autorizada dos seis lotes está consolidada em [Cronograma Nacional de Cobertura Documental](coverage/NFCORE_NATIONAL_DOCUMENTARY_EXECUTION_SCHEDULE_2026-12-22.md), subordinado à Master v4.2. A main certificou os lotes 1–5 (#728/#730/#732/#733/#735), 298/298 municípios reconciliados (100% do recorte prioritário documental); lote 3 (49 municípios) com CI #4193, governança #3591, T2 #2105, CI pós-merge #4195 e governança #3593 PASS; lote 4 (#733, 84 municípios) integrado em a81ed25aec67ddc2c90c33c4d2ec07f7bd792c77 com CI #4196, governança #3594 e T2 efetiva #2109 PASS; pós-merge #4199 e governança #3596 PASS; lote 5 (#735, 42 municípios Norte) integrado em 9f193835ef90086e8ae39395a13afd601bda6844 com CI #4204, gov #3601, T2 #2118 PASS; pós-merge #4208 e governança #3605 PASS; cinco confirmações #736 preservadas, pós #4203 e gov #3600 PASS; lote 6: #739 integrada em 455ed7c5d953d9809e22890d2c8b5bb78f5fad54; CI #4212, governança #3609 e T2 efetiva #2129 PASS; pós-merge #4215 e governança #3611 PASS. Os seis lotes estão integrados e certificados no recorte de reconciliação documental (CERTIFIED_DOCUMENTARY_RECONCILIATION); nenhuma homologação fiscal ou prontidão comercial inferida. As 11 evidências residuais do lote 2 estão materializadas. Catálogo preservado: 298 IBGE, 27 UFs, 38 grupos, sem promoção fiscal. O cronograma de cobertura, seus checkpoints e fila nominal são a referência da frente documental; não alteram o ledger 51/51, a ordem de implementação acima, H01–H06, bloqueios externos ou prontidão comercial.

## 7. Verificações específicas pendentes

Contabo, Cakto e FM Command, todas somente leitura e feitas pelo proprietário. Lista exata em `docs/operations/NFCORE_V1_R0_OPERATIONS_RECORD_2026-12-17.md`, seção 6.

## 8. Documentos do R0

- Este documento (Master v4.2).
- `docs/coverage/NFCORE_V1_LAUNCH_MATRIX_PROPOSAL_2026-12-17.md` (D2).
- `docs/operations/NFCORE_V1_R0_OPERATIONS_RECORD_2026-12-17.md` (D3, D4, D5, RPO, monitoramento, verificações).
- `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md` (D1, reconciliação por ID).
- Banners CURRENT em `AGENTS.md`, `docs/NFCORE_V1_EXECUTION_LEDGER.md`, `docs/NFCORE_V1_COMPLETION_MASTER_EXECUTION_SCHEDULE_2026-10-05.md` e `docs/NFCORE_CENTRAL_ECONOMIA_FISCAL_EXECUTION_SCHEDULE.md`.

---

## 8. Certificação Pós-Merge PR #707 (Folha de Pagamento) e Reconciliação V3 (18/12/2026)

- **Folha de Pagamento — [PR #707](https://github.com/faabio3131/nf-core-v001/pull/707):** integrada na `main` no SHA `b65753a414ff3b316141c74c6db19e694ca2015a` com **52/52 requisitos internos**, XSD oficial eSocial aprovado, governança aprovada, T2 efetiva aprovada e CI pós-merge aprovada ([run 50306406330](https://github.com/faabio3131/nf-core-v001/actions/runs/50306406330) e [run 50306406282](https://github.com/faabio3131/nf-core-v001/actions/runs/50306406282)). **Status:** `DONE_CERTIFIED_INTERNAL`.
- **Santos (`3548500`) e 9 Municípios SP (Decisão R0 `28f4a98c`):** auditados contra `docs/coverage/NFCORE_V1_LAUNCH_MATRIX_PROPOSAL_2026-12-17.md` e `docs/coverage/NFCORE_SP22_OPERATION_READINESS_2026-11-12.json`. Em `NFCORE_SP22_OPERATION_READINESS_2026-11-12.json`, Santos consta com `municipal_contract_verified: false` e `approved_transport_endpoint: null` (sem endpoint municipal aprovado nessa matriz); pela decisão expressa do proprietário em R0 (`28f4a98cbbf4e7fbc974895e48aa115a5a7ae402`), Santos, Salto e Louveira estão preservados no lançamento em **L1 (NFS-e Nacional)** para MEI/ME/EPP elegíveis (`gateway/municipal_sp_routing.py`), enquanto o canal municipal próprio/regime normal de Santos permanece formalmente na **Expansão** (sem descarte de trabalho existente nem expansão fora da matriz).
- **Cajamar (`GAP-CAJ-01`, `GAP-CAJ-02`, `GAP-CAJ-03`) — Demonstração Técnica:** as evidências abaixo estão na `main` (`5430c180`, `c3c80feb`, `b129fe6e`, `b52ab1eb`, `0cdd034a`, `2c4a6d6b`):
  - `GAP-CAJ-01` (confirmação final de cancelamento incerto): `intent` durável, códigos incertos fail-closed e `ConsultaNfse` por nota original já conectados a Portal e arquivo; depende de contrato/prova autenticada do retorno municipal na homologação `H01`.
  - `GAP-CAJ-02` (substituição): revisão humana arquivada em `application/cajamar_substitution_review.py`; não há operação SOAP `SubstituirNfse` comprovada pela prefeitura (Expansão).
  - `GAP-CAJ-03` (PDF municipal oficial): indisponibilidade oficial em homologação documentada no Portal e recusa fail-closed em `_printable_authorized_xml` para não fabricar PDF fictício (Expansão).
- **27 IDs Históricos:** integralmente classificados na Seção 4 (9 Classe A, 11 Classe B, 2 Classe C: `NFV1-P11-T03` e `NFV1-P12-T04`, 5 Classe D), preservando `scripts/check_nfcore_plan.py` (`OK: 59 tarefa(s)`).

- **Santos R3.2 (expansão municipal):** o checkpoint não consta na main auditada nem foi localizado nas branches remotas por nome de Santos. Não confundir essa frente com o R3 comercial da seção 3 nem com a célula L1. Aceite da expansão depende do SHA e das evidências de consulta por faixa, por serviço prestado e Portal, incluindo PostgreSQL e Playwright. Não há aceite municipal novo nesta PR.
- **V3 (RTC e operações):** #706 integrada, com árvore idêntica à candidata `003a9ad8407f360d87ca9f366e995ab2781d09ff`. O ensaio de PITR local passou na CI; não comprova restauração externa, entrega real de alertas ou RPO operacional. #708 permanece em revisão: [CI integral](https://github.com/faabio3131/nf-core-v001/actions/runs/50342094077) aprovada no HEAD `66ab3f5bab80f8947fc530555fb022a7e2c42255`, mas T2 efetiva, reconciliação com a main atual e autoridade fiscal dos créditos presumidos ainda pendentes. Sem reclassificar IDs ou ativar operações.
- **Próximo gate operacional, R2/C5:** em ambiente isolado e autorizado, medir RPO sob a cadência normal usando apenas o backup remoto, com marcadores sintéticos datados e IDs dos snapshots de base e WAL. Exigir recuperação do último marcador a até 900 segundos da perda simulada. Registrar RTO e testar separadamente a janela anunciada de sete dias e a recusa quando falta um WAL necessário. O ensaio semanal padrão é prova de recuperação básica, não de RPO medido.
- **V4 (19/12/2026 — #708 e D1/#709):** patches conferidos nas bases publicadas
  e reconciliados localmente. Na #708, cCredPres/cClassTrib são consulta,
  cBenef GO é presença documental e o XSD 211122 não autoriza transmissão.
  O Windows não obteve os cinco artefatos do Portal NF-e (HTTP 302 repetido)
  nem os dois endereços da SEFAZ-RJ (DNS). A fonte da Portaria RFB 635/2025
  continua com divergência de integridade. Sem promoção de status da matriz,
  sem alteração da folha #707 ou dos estados dos 27 IDs, e sem CI desta V4.

### Auditoria suplementar dos 116 municípios — 23/12/2026

Base #742 `086f7d27e7357155989bd01f3b84248a37836db9`, pós-merge #4222 e governança #3618 PASS. Três blocos grandes (MG/ES 30, GO/MT/MS 48, CE/PE/AM/PA 38), 116/116 revisados nominalmente; 17 encerramentos anteriores declarados, 12 com escopo consultivo/pin histórico e cinco sem original recuperado; 99 outros pendentes. 106 pastas sem entradas visíveis; 15 binários municipais (14 únicos) e sete compartilhados recuperados. Nenhuma promoção nova; catálogo permanece 128/116/54 e 298/27/38. [Checkpoint](checkpoints/NFV1_NATIONAL_AUDIT_116_2026-12-23.md) e [matriz nominal](coverage/NFCORE_NATIONAL_AUDIT_116_2026-12-23.json). CI #4223, T2 #2145, merge e pós #4230 certificadas. Sem alterar runtime, ledger, bloqueios externos, deploy ou monitoramento automático.

### Respostas municipais — 23/12/2026

#744 integrada em `e9b930b325160560247c3774458fb73867a3685c`, CI #4223, governança #3619, T2 #2145, pós #4230 e governança #3623 PASS. Lote complementar: 24 IBGE da fila de 116; 32 mensagens examinadas; oito anexos conferidos (quatro novos hashes em relação à matriz). Nenhuma promoção: 128/116/54 e 298/27/38 preservados. A matriz de respostas não substitui a comprovação dos pacotes oficiais. [Checkpoint](checkpoints/NFV1_NATIONAL_MUNICIPAL_REPLIES_2026-12-23.md) e [matriz](coverage/NFCORE_NATIONAL_MUNICIPAL_REPLIES_2026-12-23.json). CI #4233, T2 #2153, merge e pós #4235 certificadas. Sem runtime, ativação, deploy ou monitoramento automático.

### Recuperação complementar de fontes oficiais — 23/12/2026

#746 integrada em `658b993c56773150a37fddf13c4f3ce275c351b8`, CI #4233, governança #3625, T2 #2153, pós #4235 e governança #3627 PASS. Revalidação das 116 pastas Drive: 106 sem entradas visíveis e dez com arquivos já conhecidos por nome. Recuperação de fontes oficiais em dez municípios de seis UFs, incluindo quatro originais do pacote oficial de Garanhuns, três artefatos selecionados para materialização. Nenhum município promovido: 298/27/38 e 128/116/54 permanecem. Consultar [checkpoint](checkpoints/NFV1_NATIONAL_OFFICIAL_SOURCE_RECOVERY_2026-12-23.md) e [matriz](coverage/NFCORE_NATIONAL_OFFICIAL_SOURCE_RECOVERY_2026-12-23.json). CI e T2 da candidata ainda pendentes; sem runtime, ledger, ativação, deploy ou monitoramento automático.

### Promoção documental por IBGE — 23/12/2026

Critério aprovado pelo proprietário: exclusividade vigente do Emissor Nacional, com fonte oficial e contrato Nacional já versionado, encerra a auditoria documental de emissão corrente, sem exigir ZIP local, RPS municipal ou evidências operacionais secundárias. Integração ao ADN, emissão restrita ao Simples e datas futuras não equivalem à exclusividade. Preservam-se competência histórica, exceções e bloqueios de autenticação, cancelamento/substituição, assinatura e homologação; nenhuma execução fiscal autorizada.

Candidata histórica da #748, dependente da #747 (HEAD `0f8d6bd32477b4a2df6e0dfc0d83749fafcd73f9`): 25 promoções nominais, placar efetivo **153 auditados / 91 pendentes / 54 rede BR**; 298 IBGEs, 27 UFs, 38 grupos. Baseline histórico 128/116/54 permanece íntegro; consumir `DocumentaryGroup.status_for(ibge)` para status efetivo e `document_status` somente para reconciliação histórica. O anexo de 21/12 é histórico, não uma segunda autoridade. Contrato Nacional 1.02 já arquivado (10 XSDs), somente documental. Sem alterar emissor, gateway, XML, ledger ou ativar provedores. CI/T2/merge próprios estavam pendentes naquele checkpoint; ver integração abaixo. [Checkpoint](checkpoints/NFV1_NATIONAL_DOCUMENTARY_PROMOTION_2026-12-23.md).

## Integração e pausa aprovada — 23/12/2026

- #747 (fontes oficiais de dez municípios e Garanhuns): merge `6c209edecb467e2f3dbcdf387aaa08bd1de67190`, CI #4236, governança #3628, T2 #2156; pós-merge #4238 e governança #3630 SUCCESS.
- #748 (25 promoções documentais): HEAD `3bc234b1b42c79b22f08168077248f83a015123a`, CI #4239, governança #3631, T2 efetiva #2158 SUCCESS (log confirma bloco completo). Merge `8c6a694838cdd0112c8301fd60e56c40d5cae994`, árvore idêntica `e08be864ad6bb36b7d806894440f0ab399d9a225`; governança pós-merge #3632 SUCCESS, CI integral #4240 SUCCESS, certificação pós-merge registrada.
- CURRENT integrado: 153 auditados / 91 pendentes / 54 rede BR, 298 IBGE / 27 UFs / 38 grupos. Pausa da expansão em massa aprovada pelo proprietário, documentada na #748; lote adicional de seis municípios preservado sem merge na branch `docs/nfcore-national-exclusive-promotions-lote2-20261223`.
- Próxima prioridade: primeira contabilidade piloto, começando pelo gate R2/C1 (NFV1-P05-T03), sem alterar ordem do ledger, sem deploy, ativação fiscal real ou monitoramento automático.

### Primeira contabilidade piloto — 23/12/2026

Preflight pontual corrigido: 10/10 checks Web, configuração fiscal plataforma positiva, sem homologação ou login real. Próximo gate R2/C1 NFV1-P05-T03, seguido dos gates existentes; não promover ledger. [Checkpoint do piloto](checkpoints/NFV1_ACCOUNTANT_PILOT_PREFLIGHT_2026-12-23.md).

## Checkpoint final certificado e pausa — 23/12/2026

- #748: pós-merge [CI #4240](https://github.com/faabio3131/nf-core-v001/actions/runs/51372597022) e governança #3632 SUCCESS; 25 promoções documentais certificadas.
- #749: preflight e transição documental, HEAD `9a38e03f7ccf6f1866fe861c0e6d5d360c6b7b75`, CI #4242 e #4243 tentativa 2 PASS, governança #3633, T2 efetiva #2162 PASS; merge `ac34c0dd7c0af69953b5bec83d5e939a5f0e669f`, árvore idêntica `f90922ed981853adf1fa64f473d5bb303ab03568`. [Pós-merge #4245](https://github.com/faabio3131/nf-core-v001/actions/runs/51391123656) quality e tenant-rls PASS, governança #3635 PASS. [Certificação final](https://github.com/faabio3131/nf-core-v001/pull/749#issuecomment-8003795332).
- Base observada em 23/12: main `4672a7eadac45d24cb52fe9eef94060d6d119105` após #750 da outra frente, fora desta certificação. Master v4.2 preservado. Nenhum novo ID do ledger promovido.
- **PAUSADO POR DECISÃO DO PROPRIETÁRIO:** 153 auditados / 91 pendentes / 54 rede BR, total de 298 IBGE / 27 UFs / 38 grupos. Retomar municípios específicos sob demanda, com fonte oficial e bloqueios preservados; seis promoções adicionais permanecem preservadas na branch `docs/nfcore-national-exclusive-promotions-lote2-20261223`, sem merge. Não confundir documentação auditada com homologação.
- Piloto contábil: responsabilidade transferida para outra frente. Não iniciar smoke autenticado, criar contas/ambientes, ativar provedor ou executar deploy ou monitoramento automático nesta frente. Próximo gate R2/C1 permanece no cronograma sob responsabilidade da outra frente.
