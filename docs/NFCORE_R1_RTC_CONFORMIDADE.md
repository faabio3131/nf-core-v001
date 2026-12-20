# NFCore V1 · R1-RTC · Relatório de conformidade à reforma tributária

**Data de corte da auditoria:** 17/12/2026 · **Base:** `main@10330c57b6c79394facbc438c8f7e11c73cfd436` · **Branch:** `feat/nfcore-r1-rtc-adequacao` (PR #708 em rascunho) · **Executor:** Claude (thread R1-RTC) · **Instrução:** `docs/prompts/NFCORE_R1_RTC_CLAUDE_CODE.md` (branch `docs/nfcore-r1-rtc-prompt`).

> **Parecer consolidado histórico: NO-GO interno.** Os seis achados da supervisão estão corrigidos com prova antes/depois. O Fundo de Compensação do ICMS tem triagem, alertas, dossiê e marcos em PostgreSQL real, e agora também a jornada completa na API e no Portal (B9). Devoluções e ajustes usam a competência do fato original (A5), e o ICMS-ST de 2029–2032 é reduzido pelo fator do ano (A10, parcial). Em 19/12/2026, com a V3 publicada em `b2fc8b5`, o indicador documentado era 34/40, incluindo demonstrações com ressalva; havia seis itens sem demonstração integral (ver seção 5 e a reconciliação no fim). Este relatório **não** declara conformidade irrestrita e **não** substitui validação fiscal profissional nem homologação externa.

Publicação: em 17/12/2026 o Fábio autorizou publicar a branch e abrir a PR em rascunho para a CI (PR #708). Não há merge, deploy, migration produtiva, transmissão a órgão público nem acesso a credencial real. Todos os dados de teste são sintéticos.

> **Candidata local de 19/12, base `e4826d8`:** as tabelas cCredPres 1.70 e cClassTrib/CST 1.71 foram recuperadas em XLSX oficiais e verificadas. A9/C2 avançaram no recorte de consulta, sem liberar apropriação governada, Portal ou transmissão. A13/A14 ganharam fontes primárias; A15 mantém guardas; D1 é reconciliação candidata. Ver [matriz normativa](rtc/MATRIZ_NORMATIVA_RTC_2026-12-19.md). **34/40** é a métrica histórica reproduzida das 40 linhas (inclui ressalvas), não um novo certificado em todos os itens.

## 1. Retomada e escopo

- **Estado conferido no GitHub em 17/12/2026:** `main` = `10330c5`; PRs #705 (R0, Master v4.2), #706 (R1 operação/monitoramento/backup) e #707 (folha) abertas e não integradas.
- **Branches de terceiros preservadas:** `docs/nfcore-v1-r0-master-v4-2`, `feat/nfcore-v1-r1-ops-monitoring-backup` e `feat/nfcore-payroll-completeness-v1` não foram tocadas.
- **Códigos RTC já ocupados:** RTC-00..RTC-12 em `docs/NFCORE_RTC_MASTER_EXECUTION_SCHEDULE_2026-10-30.md` foram mantidos sem renumeração. Este trabalho entra como frente **R1-RTC**, ligada a RTC-05 (coexistência e transição) e à Central de Economia Fiscal (T07/T08).
- **Recorte inicial:** motor de incentivos federais, estaduais e municipais já existentes; transição 2026–2033 dos tributos legados; Fundo de Compensação do ICMS; linha do tempo por empresa.
- **Expansão (fora deste recorte, registrada como lacuna):** documentos e eventos por modelo, códigos cClassTrib/cCredPres/cBenef em XML/XSD, ERP Universal, Portal, APIs, Sentinela, Core Cognitivo, Imposto Seletivo e regimes específicos. A decisão de NFC-e completa na expansão continua válida e não foi alterada.

## 2. Pesquisa normativa (corte 17/12/2026)

| Fonte | Tipo | URL | Uso | Situação |
|---|---|---|---|---|
| EC 132/2023, ADCT arts. 125–129 | Primária | https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc132.htm | Cronograma 2026–2033 (`tax/rtc_transition.py`) | Lida em 17/12/2026 |
| EC 132/2023, art. 12 (Fundo de Compensação de Benefícios do ICMS) | Primária | mesma URL | Requisitos §§ 3º, 4º I–II, 5º, 6º, 10 | Lida em 17/12/2026 |
| LC 224/2025, art. 4º §§ 1º, 4º (I–VII), 8º (I–XIII), art. 14 | Primária | https://legis.senado.leg.br/norma/41886467/publicacao/41889674 | Enquadramento por modalidade e exceção | Lida em 17/12/2026 |
| Material oficial do curso RTC da RFB, módulo 3 (FCBF) | Material oficial | gov.br (PDF citado em `tax/icms_compensation_fund.py`, `SOURCES["rfb_fcbf_material"]`) | Janela de habilitação 01/01/2026–31/12/2028 (LC 214, art. 388, parágrafo único), habilitação tácita a partir de 02/01/2029, ZFM/ALC fora | Lido; **não** é texto legal |
| Portaria RFB 635/2025 | Secundária | https://www.machadomeyer.com.br/pt/inteligencia-juridica/publicacoes-ij/tributario-ij/rfb-publica-portaria-sobre-a-habilitacao-dos-titulares-de-beneficios-de-icms | Procedimento de habilitação | Texto primário **não lido** (ressalva) |
| LC 214/2025, art. 106 (REIDI de IBS/CBS) e arts. 384–388 (Fundo) | Primária | https://www2.camara.leg.br/legin/fed/leicom/2025/leicomplementar-214-16-janeiro-2025-796905-normaatualizada-pl.html | Sucessor do REIDI; detalhamento do Fundo | Texto **não lido** nesta rodada (a coleta falhou); item fica `review_required` |
| LC 160/2017, art. 3º | Primária | referência citada | Registro e depósito do benefício | Não lida; marcada `primary_reference_not_read` |
| LC 227/2026, Decreto 12.808/2025, IN RFB 2.305/2025, Decreto 13.194/2026, Resolução CGIBS 23/2026, Ato Conjunto RFB/CGIBS 12/2026, NT 2025.002 | Primária/técnica | listadas no prompt | Regulamentos, documentos fiscais e leiaute | **Não coletadas com hash** nesta rodada; o uso dependente fica bloqueado (C2) |

**Distinções mantidas no código:** vigência legal (ADCT), produção de efeitos (LC 224, art. 14, como dado revisado), disponibilidade de leiaute (não tratada aqui) e ativação de rejeições (não tratada aqui). Nenhuma alíquota futura foi criada: para 2027 em diante a CBS de referência fica `None` com o motivo `reference_rate_not_published`.

## 3. Achados da supervisão: antes e depois

Prova reproduzível: `docs/evidence/r1-rtc/probe_script.py.txt` (script de sondagem guardado como texto), saída em `main@10330c5` (`probe_before.txt`) e no HEAD da branch (`probe_after.txt`). Testes: `tests/tax/test_r1_rtc_supervision_findings.py` (42 casos, inclusive A10).

| # | Cenário | Antes (`10330c5`) | Depois (branch) |
|---|---|---|---|
| F1 | REIDI ligado a PIS/Cofins sem data final | `potential` em 12/2026, 01/2027 e 2033 | 12/2026 `insufficient_basis` sem enquadramento LC 224; 2027 e 2033 `not_applicable` com revisão do sucessor (LC 214, art. 106, sem migração automática). Análise histórica preservada |
| F2 | RECAP e REINTEGRA com vigência aberta | `potential` em 2027 | Cada programa tem motivo próprio: RECAP `recap_successor_not_established_in_primary_source`; REINTEGRA `reintegra_pis_cofins_credit_basis_extinct`. IPI exportador `insufficient_basis` (IPI zero a partir de 2027, salvo ZFM) |
| F3 | ICMS de SP com ato até 2034; ISS | `potential` em 2029 e 2033; ISS orientativo em 2033 | ICMS 2029 `potential` com revisão da redução de 9/10; 2033 `not_applicable` (imposto extinto). ISS 2033 `not_applicable`; histórico consultável |
| F4 | Redução ICMS/ISS 2029–2032 | Motor calculava 18,0000% em 2029 e 2033 | Motor exige a etiqueta `adct128-AAAA-N/10` da redução do ano e recusa ICMS a partir de 2033. Proporções 9/10, 8/10, 7/10 e 6/10 testadas; dupla redução recusada |
| F5 | Ano fora da faixa | Simulação 2028: `unsupported quarterly period` | Mensagem útil explicando que o ano não tem parâmetro oficial publicado; competências antigas reproduzem o mesmo resultado |
| F6 | Benefício federal com e sem exceção à LC 224 | Campo `lc224` inexistente; desconto genérico possível | Bloco revisado com modalidade do art. 4º § 4º (I–VII), data de efeito do art. 14 ou exceção do § 8º (I–XIII); sem desconto linear; fonte oficial no resultado |

## 4. Construções

- **`tax/rtc_transition.py`:** cronograma versionado (`nfcore.rtc-transition/2026-12-17-v1`) para PIS/Cofins, IPI, ICMS e ISS, com fonte e etiqueta da redução por ano.
- **Guardas** em `tax/federal_benefits.py`, `tax/state_benefits.py`, `application/opportunity_radar.py`, `tax/engine.py`, `tax/nfe_calculation.py`, `documents/serialization.py`, `runtime/sale_facts.py`, `application/authorized_issuance.py` e `tax/quarterly_simulation.py`.
- **Fundo de Compensação do ICMS:**
  - `tax/icms_compensation_fund.py` faz a triagem, os alertas de prazo e o dossiê;
  - `application/icms_compensation_fund_service.py` registra os marcos em ordem estrita: requerimento, decisão, direito reconhecido, valor recebido e conciliação;
  - os registros são snapshots imutáveis na Central de Economia Fiscal (`fm_economy_snapshots`, com RLS).
  - Nenhum valor estimado é exibido como certo (`estimated_cents=None`), nada é transmitido e a revisão humana é obrigatória.
- **Fase 2 (após a publicação):**
  - **A5 — natureza do fato:** `TaxFactKind` separa fato novo, devolução, estorno e ajuste de período anterior. `TaxRuleContext` e `TaxDecision` guardam a origem e a competência do fato original; uma devolução em 2027 de venda de 2026 é calculada pelas regras de 2026 e a passagem de regime aparece em `transition_crossings`. `build_nfe_sale` recusa qualquer coisa que não seja fato novo, para não emitir devolução como venda.
  - **A10 — ICMS-ST em 2029–2032:** a regra informa a alíquota da lei (`st_rtc_law_rate`) e o motor exige que a alíquota de ST aplicada seja exatamente a da lei × fator do ADCT 128 do ano. FCP e DIFAL com alíquota positiva continuam recusados nesses anos, porque a aplicação do art. 128 a eles não foi confirmada em fonte primária (dúvidas na seção 6).
  - **B9 — jornada do Fundo:** `POST /v1/portal/cognitive/economy/icms-fund` com as ações `list`, `view`, `triage` e `milestone`, escopo da unidade autorizada e corpo exato. Triagem e marcos exigem contador designado, MFA disponível e confirmação recente de identidade (step-up). A aba "Fundo de Compensação do ICMS" na Central de Economia lista os registros, mostra situação, prazo, motivos, marcos e histórico, e tem os formulários de triagem e de próximo marco. Nada é transmitido e nenhum valor é estimado.
  - **A6 — regimes:** a linha do tempo ganhou o bloco `ibs_cbs_regime` por ano. Presumido e Real ficam no regime regular (LC 214, art. 41, § 1º). No Simples, 2026 sai sem efeito; de 2027 em diante o motor exige a prova da opção (`SimplesIbsCbsMode`: unificado no DAS ou regular separado) e, no unificado, registra que o optante não se credita (art. 47, § 9º, I). MEI nunca é presumido. A parcela de ICMS/ISS dentro do DAS em 2029–2032 sai como revisão obrigatória. A comparação anual recusa anos após 2026 com mensagem clara, em vez de erro de formato.
  - **C1 — NF-e de devolução:** `build_nfe_return` emite finNFe 4 com `NFref/refNFe` da nota original, tpNF 0 quando o emitente recebe a mercadoria de volta e 1 quando devolve ao fornecedor, CFOP x201, x202, x410 ou x411 no sentido certo e pagamento `tPag 90` (sem pagamento). Todas as linhas precisam ser devolução revisada (A5) com a mesma competência de origem, e o AAMM da chave original tem de ser essa competência. A devolução que atravessa a extinção do PIS/Cofins (venda de 2026 devolvida em 2027) é recusada até a regra de liquidação ser confirmada (dúvida A5). NFC-e não emite devolução. Notas de débito e crédito (finNFe 5/6), CC-e e eventos de IBS/CBS não foram construídos: o pacote oficial fixado não traz os schemas de evento nem a NT 2025.002 vigente (C2).
- **`tax/rtc_company_timeline.py`:** linha do tempo 2026–2033 por empresa, apenas com alíquotas constitucionais (IBS 0,1% e CBS 0,9% em 2026; IBS 0,05% + 0,05% em 2027–2028); o resto aparece como não publicado. Na primeira entrega o Simples retornava `insufficient_basis`; na fase 2 passou a ter a linha própria (A6).

## 5. Matriz de requisitos

Legenda de resultado: **D** demonstrado; **D\*** demonstrado com ressalva; **L** lacuna interna; **B** bloqueio normativo ou operacional. Responsável: **Eng** (engenharia NFCore), **Fiscal** (validação profissional), **Fábio** (decisão do proprietário).

| ID | Requisito | Fonte | Vigência | Aplicabilidade | Situação anterior | Mudança | Código | Teste | Resultado | Risco residual | Próxima ação |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | REIDI legado não sugerido após 2026 | ADCT 126 II; LC 214 art. 106 | 2027+ | Lucro Real/Presumido | Sugeria em 2027 e 2033 | Fecha PIS/Cofins; revisão do sucessor | `federal_benefits.py` | findings F1 | D | Art. 106 confirma suspensão condicionada; habilitação/projeto não inferidos | Fiscal |
| F2 | RECAP e REINTEGRA tratados um a um | ADCT 126 II | 2027+ | Exportadores/adquirentes | Vigência aberta | Motivos distintos; sem migração | `federal_benefits.py` | findings F2 | D\* | Regras de extinção confirmadas; saldos históricos e enquadramento futuro exigem revisão | Fiscal |
| F3 | ICMS/ISS bloqueados para fato novo a partir de 2033 | ADCT 129 | 2033+ | Todos | `potential` em 2033 | `not_applicable` | `state_benefits.py`, `opportunity_radar.py` | findings F3 | D | — | — |
| F4 | Redução 9/10..6/10 sem dupla aplicação | ADCT 128 e §1º | 2029–2032 | ICMS/ISS | Alíquota cheia | Etiqueta obrigatória por ano | `engine.py`, `rtc_transition.py` | findings F4 | D | ST/FCP/DIFAL fora (A10) | Eng |
| F5 | Ano sem parâmetro recusado com mensagem útil | ADCT 125–127 | 2027+ | Simulação | Erro genérico | Mensagem explicativa | `quarterly_simulation.py` | findings F5 | D\* | `annual_regime_comparison` e `simples_segregation` não reauditados | Eng |
| F6 | LC 224 por modalidade e exceção | LC 224 art. 4º, 14 | 2026+ | Benefícios federais | Sem enquadramento | Bloco revisado obrigatório | `federal_benefits.py` | findings F6, `test_federal_benefits.py` | D | Data do art. 14 é dado do revisor | Fiscal |
| A1 | Cadastro com fim aberto não prolonga direito extinto | ADCT 126 | 2027+ | Federal | Prolongava | Posição do tributo por competência | `rtc_transition.py` | findings | D | — | — |
| A2 | Benefício estadual reduzido em 2029–2032 | ADCT 128 §1º | 2029–2032 | ICMS | Integral | Revisão com fator do ano | `state_benefits.py` | findings | D | — | — |
| A3 | Benefício municipal (ISS) reduzido e extinto | ADCT 128–129 | 2029+ | ISS | Orientativo | `review_required`/`not_applicable` | `opportunity_radar.py` | findings | D | — | — |
| A4 | Motor sem cálculo de ICMS indevido | ADCT 128–129 | 2029+ | NF-e | 18% em 2033 | Recusa com motivo | `engine.py`, `nfe_calculation.py` | findings | D | — | — |
| A5 | Separar fato novo de devolução, estorno e ajuste de período anterior | Prompt §4A | 2027+ | Todos | Não separado | `TaxFactKind`; regra pela competência do fato original; cruzamento de regime registrado | `tax/models.py`, `tax/engine.py`, `nfe_calculation.py` | `test_r1_rtc_fact_kinds.py` (9) | D\* | Liquidação de PIS/Cofins da devolução em 2027 não confirmada (dúvida A5) | Fiscal |
| A6 | Reauditar Simples, MEI, Presumido e Real | LC 214 art. 41 e 47 §9; LC 123 | 2026–2033 | Todos os regimes | Feito na fase 2 | Timeline por regime: Presumido e Real no regime regular; Simples exige prova da opção (unificado ou regular separado) a partir de 2027; MEI nunca presumido | `tax/rtc_company_timeline.py`, `tax/annual_regime_comparison.py` | `test_rtc_company_timeline.py` (16), `test_annual_regime_comparison.py` (41) | D\* | Partilha do DAS em 2029–2032, regras do MEI e extensão do crédito do adquirente (art. 47 §9 II) sob revisão | Eng/Supervisor |
| A7 | IPI zero a partir de 2027, salvo ZFM | ADCT 126 III | 2027+ | IPI | Sugeria | `insufficient_basis` | `federal_benefits.py` | findings F2 | D | Declaração ZFM não modelada | Eng |
| A8 | Cesta básica e reduções de 30% e 60% | LC 214 anexos | 2027+ | IBS/CBS | Auditado na fase 2 (L) | V3 de 18/12: a redução só entra com `ReviewedRtcReductionAuthority` emitida no backend e selada por SHA-256 (sem booleano do cliente); cálculo e emissão aplicam alíquota × (100 − redução)/100 e recusam selo adulterado ou política divergente | `tax/rtc_reductions.py`, `nfe_calculation.py`, `nfe_builder.py` | `test_r1_rtc_a8_reductions.py` (4) | D\* | Sem a correspondência NCM → anexo em fonte oficial (C2), a elegibilidade vem só da revisão; o selo é um resumo, não uma assinatura; nenhuma rota pública emite a autoridade (recorte não habilitado) | Eng + Fiscal |
| A9 | Créditos presumidos (arts. 168–171) | LC 214 | 2027+ | IBS/CBS | Auditado na fase 2 (L) | V3 de 18/12: domínio puro e registro de apropriação e estorno sobre o `EconomyStore` (versões imutáveis, isolamento por tenant com RLS), sem SQLite paralelo; sem rota pública e sem transmissão | `tax/rtc_presumed_credits.py`, `application/rtc_presumed_credit_service.py` | `test_r1_rtc_a9_presumed_credits.py` (8), `test_rtc_presumed_credits_postgres.py` (1, PostgreSQL real) | B | Original cCredPres 1.70 recuperado. Desde 19/12 à noite o próprio registro confere a tabela (código, tributo, documento, canal NF ou evento e vigência) e grava versão e SHA-256; antes gravava código 02 em NF-e, competência 2026 e tabela sem versão oficial. Falta comprovação governada de pagamento/base/alíquota e integração Portal/motor; ledger não autoriza transmissão | Fiscal |
| A10 | ST, FCP e DIFAL com redução 2029–2032 | ADCT 128 | 2029–2032 | ICMS | Sem guarda | ST = alíquota da lei × fator do ano; FCP e DIFAL positivos recusados | `engine.py`, `serialization.py`, `sale_facts.py` | `test_r1_rtc_a10_st.py` (14), findings, XSD (2) | D\* | FCP, DIFAL e alíquota interestadual dependem das dúvidas A10 | Fiscal |
| A11 | Modalidade LC 224 sem desconto linear | LC 224 art. 4º § 4º | 2026+ | Federal | Inexistente | 7 mecanismos | `federal_benefits.py` | F6 | D | — | — |
| A12 | Data de efeito LC 224 (art. 14) | LC 224 art. 14 | 2026 | Federal | Inexistente | Duas datas aceitas, informadas pelo revisor | `rtc_transition.py` | F6 | D\* | Escolha da data não é inferida | Fiscal |
| A13 | Sucessor REIDI de IBS/CBS (art. 106) | LC 214 art. 106 | 2027+ | Infraestrutura | — | `review_required` | `federal_benefits.py` | F1 | B | Art. 106 e regulamentos art. 187 confirmados; falta comprovar habilitação/projeto, conversão e integração autorizada | Eng (coletar) + Fiscal |
| A14 | Sucessores de RECAP e REINTEGRA | LC 214 | 2027+ | Exportação | — | `not_established` | `federal_benefits.py` | F2 | B | RECAP revogado (art. 542); REINTEGRA, art. 28-A com condição dupla. Não converter saldos ou supor sucessor | Fiscal |
| A15 | Imposto Seletivo, monofásico, ZFM/ALC | LC 214 | 2027+ | Setores | Auditado na fase 2 (L) | V3 de 18/12: cálculo e emissão recusam IS e monofásico; prévia ad rem só com alíquota unitária e base normativa explícitas; ZFM/ALC exige `VerifiedSuframaStatus` do backend com validade na data e não aceita declaração do cliente; o XML ZFM/ALC segue recusado | `tax/rtc_special_regimes.py`, `nfe_calculation.py`, `nfe_builder.py` | `test_r1_rtc_a15_special_regimes.py` (3) | B | Fontes de IS e CBS monofásica publicadas. Faltam tabela/XSD/grupos aplicáveis e provas por operação, inclusive SUFRAMA/projeto quando exigido; guardas de emissão preservadas | Fiscal + Eng |
| B1 | Fundo só para ICMS, nunca ISS | EC 132 art. 12 | 2026–2032 | ICMS oneroso | Inexistente | `fund_covers_icms_only` | `icms_compensation_fund.py` | fund | D | — | — |
| B2 | Janela 2026–2028 e compensação 2029–2032 | EC 132 art. 12; LC 214 art. 388 (via RFB) | 2026–2032 | ICMS | Inexistente | Fases datadas | idem | fund | D\* | Art. 388 lido só no material RFB | Fiscal |
| B3 | Onerosidade, concessão até 31/05/2023, LC 160, §2-A, condições, migração (§10) | EC 132 art. 12 §§3–5, 10 | — | ICMS | Inexistente | Motivos com dispositivo | idem | fund | D | LC 160 art. 3º não lida | Fiscal |
| B4 | Alertas de prazo por risco | Material RFB | até 31/12/2028 | ICMS | Inexistente | info/atenção/urgente/crítico | idem | fund | D | — | — |
| B5 | Dossiê e documentos faltantes | EC 132 art. 12; RFB | — | ICMS | Inexistente | Itens bloqueantes e consultivos | idem | fund | D | Regularidade fiscal tratada como consultiva | Fiscal |
| B6 | Revisão humana, sem valor certo, sem transmissão | Prompt §4B | — | — | — | Flags fixas | idem | fund | D | — | — |
| B7 | Requerimento, decisão, direito, valor e conciliação separados | Prompt §4B | — | — | Inexistente | Marcos em ordem estrita | `icms_compensation_fund_service.py` | service (5) | D | — | — |
| B8 | Persistência imutável e isolada por tenant | Padrão NFCore | — | — | — | Snapshots com RLS | idem | `test_icms_compensation_fund_postgres.py` | D | — | — |
| B9 | Jornada do Fundo no Portal e API | Prompt §4B–C | — | — | Inexistente | Rota `economy/icms-fund` e aba na Central de Economia | `cognitive/icms_fund_api.py`, `cognitive/api.py`, `portal/app.js` | serviço (9), jornada PostgreSQL, e2e Portal | D | Playwright só roda na CI | Eng |
| C1 | Documentos e eventos (emissão, devolução, débito/crédito, cancelamento, retificação) por modelo | NT/Ato Conjunto 12/2026; leiaute PL_010g | 2026+ | NF-e/NFC-e/NFS-e | Auditado na fase 2 | Emissão (finNFe 1), cancelamento 110111 e eventos da NFS-e já existiam; construída a NF-e de devolução (finNFe 4) com NFref, CFOP de devolução, tPag 90 e recusa da devolução que atravessa a extinção do PIS/Cofins | `issuance/nfe_builder.py` (`build_nfe_return`) | `test_r1_rtc_nfe_return.py` (13, inclusive XSD oficial e assinatura) | D\* | Notas de débito e crédito (finNFe 5/6), CC-e e eventos de IBS/CBS dependem da NT 2025.002 e dos schemas de evento oficiais, que não estão no pacote fixado (C2) | Eng |
| C2 | cClassTrib, cCredPres, cBenef, XML e XSD oficiais | NT 2025.002; Ato Conjunto 12/2026 | 2026+ | Documentos | Parcial (RTC-04) | V3 de 18/12: catálogo com hash real do pacote PL_010i v1.02 (SVRS, 29 entradas, compilado sem trocar o schema de emissão) e da Resolução CGIBS 6/2026; cCredPres e cClassTrib/CST oficiais incorporados para consulta | `tax/rtc_official_artifacts.py` | `test_r1_rtc_a13_a14_c2_catalog.py` (6) | B | Não equivaler IT a NT nem trocar XSD ativo; faltam cBenef por UF, binários IS e prova de ativação oficial | Eng (coletar) |
| C3 | ERP Universal, APIs, Sentinela e Core Cognitivo | Prompt §4C | 2026+ | Todos | Auditado na fase 2 | A IA só produz hipótese e ação revisável; o guarda de saída passou a recusar ordem de mudar competência, finalidade, redutor, fato gerador ou data de origem e afirmação de redutor aplicado; simulações e o pipeline consultivo não importam persistência nem chamam escrita; a devolução vinda do ERP exige o registro e as linhas originais e não pode trazer alíquota, CST, cClassTrib nem valor de IBS/CBS | `cognitive/guardrails.py`, `integrations/erp_contract.py`, `integrations/erp_mapping.py` | `test_r1_rtc_c3_integrity.py` (28), `test_r1_rtc_c3_erp_return.py` (14), `tests/cognitive` (365 com C5) | D\* | O ERP é fronteira só de fatos por desenho: a devolução do ERP não vira NF-e de devolução sozinha, passa pela revisão e por `build_nfe_return` (C1). A calculadora oficial é comparada só em sombra (C6) e a Sentinela detecta mudança de norma por checksum, sem ler a norma nova | Eng |
| C4 | Cenários 2026–2033 por empresa sem alíquota inventada | ADCT 125–129 | 2026–2033 | Regime normal | Inexistente | Linha do tempo | `rtc_company_timeline.py` | timeline (7) | D | Simples sem base | Eng |
| C5 | Central de Economia no Portal mostra benefícios que mudam e próxima providência | Prompt §4C | 2026–2033 | Presumido, Real, Simples, MEI | Parcial | Rota somente leitura `economy/rtc-timeline` e aba “Linha do tempo da reforma”: por ano, IBS/CBS, PIS/Cofins, ICMS/ISS na fração do ADCT 128, janela do Fundo do ICMS e próximas providências (declaração federal ausente, opção do Simples, triagem do Fundo aberta). Regime pela declaração federal, com recuo ao CRT dito na tela; nenhum valor em reais | `cognitive/rtc_timeline_api.py`, `cognitive/api.py`, `runtime/api.py`, `portal/app.js` | `test_rtc_timeline_portal_postgres.py` (jornada PostgreSQL real, sem escrita), e2e Portal C5 | D\* | Playwright só roda na CI; sem valores porque as alíquotas de referência de 2027+ não foram publicadas; MEI e regras do Simples na RTC ficam como revisão (dúvidas no documento do supervisor) | Eng |
| C6 | Comparação com calculadoras oficiais | Prompt §4C | — | — | Não feita | Já existia (RTC-RFB-06): comparação sombra com a calculadora oficial da RFB, versão fixada, base V0073 | `tax/rfb_regime_regular_calculator.py` | `test_rtc_official_shadow.py`, `test_rfb_live_fixtures.py` | D\* | Só sombra; a base V0073 não está montada neste ambiente | Eng |
| E1 | Ruff e Mypy limpos | CI do projeto | — | — | — | — | — | `ruff check .`, `mypy` | D | — | — |
| E2 | Regressão integral com PostgreSQL 16 isolado | CI do projeto | — | — | — | — | — | ver §7 | D | CI do GitHub é conferida à mão na PR #708 | Fábio |
| E3 | XSD oficial, build e Playwright | CI do projeto | — | — | — | XSD oficial PL_010g e build do Portal executados aqui; Playwright executado na CI | — | `test_r1_rtc_official_schema.py` (9), `npm run build:frontend`, [CI em b2fc8b5](https://github.com/faabio3131/nf-core-v001/actions/runs/50380958652) (Playwright 143 aprovados) | D | — | — |
| D1 | Ledger, cronogramas e Master atualizados | Prompt §6 | — | — | — | Entradas prontas no §9 | — | `check_nfcore_plan.py` | B | #705, #706 e #707 já foram mescladas; a reconciliação do ledger e da Master está na PR #709, aberta. Anexo local para integração posterior, sem alterar o Ledger da #709 nem elevar aceite | Fábio |

### Cobertura

- **Denominador:** 40 requisitos internos aplicáveis ao recorte (nenhum pendente foi retirado da contagem).
- **Numerador (D + D\*):** **34/40** (85%), reconciliado em 19/12/2026 com o HEAD `b2fc8b5`. Na primeira entrega eram 24/40; na fase 2 chegou a 33/40 (A5, A6, A10, B9, C1, C3, C5, C6 e E3); a V3 de 18/12 acrescentou A8.
- **Lacunas internas nesta candidata:** os recortes A9/A15 não passam a concluídos só porque foi obtida fonte. A integração governada, o cálculo e o XML aplicável ainda requerem trabalho e testes; a disponibilidade normativa e a homologação têm gates separados.
- **Bloqueios (B):** 6 — A9 (integração governada), A13, A14, A15 e C2 (normativos, de artefato ou integração) e D1 (operacional).

### Fora do escopo, com justificativa

- **Homologação em SEFAZ, SVRS, NFS-e Nacional e e-CAC:** exige ambiente e credenciais externas reais, que este trabalho não pode usar; é etapa RTC-12.
- **Cálculo do valor a receber do Fundo:** não há fórmula oficial publicada que tenha sido lida; mostrar valor seria inventar.
- **Alíquotas de referência de CBS e IBS a partir de 2027:** ainda não publicadas na data de corte.

## 6. Parecer por módulo

| Módulo | Parecer | Motivo |
|---|---|---|
| Achados da supervisão (F1–F6) | **GO interno com ressalvas** | Todos corrigidos e provados; ressalvas: sucessores federais (A13, A14) e F5 nos caminhos anuais e do Simples |
| A. Motor e incentivos | **NO-GO** | A5, A6, A8 e A10 entregues com ressalva; sem lacuna interna; bloqueios A9, A13, A14 e A15 |
| B. Fundo de Compensação do ICMS (completo) | **GO interno com ressalvas** | B1–B9 demonstrados (Playwright do B9 só na CI); art. 388 e Portaria 635 lidos só em material oficial ou secundário |
| C. Documentos, integrações e Portal | **NO-GO** | C3, C4, C5 e C6 demonstrados (C3, C5 e C6 com ressalva); C1 com ressalva (débito/crédito e eventos dependem de C2); C2 bloqueado |
| **Consolidado** | **NO-GO interno** | Sem lacuna interna de engenharia em 19/12/2026; seis requisitos dependem de dado, norma ou decisão externa (A9, A13, A14, A15, C2, D1). O GO interno é decisão do Fábio |

### Listas separadas

- **Validações profissionais (contador ou tributarista):**
  - enquadramento LC 224 de cada benefício federal e a data do art. 14;
  - sucessores de REIDI, RECAP e REINTEGRA;
  - elegibilidade ao Fundo de cada ato concessivo (onerosidade, LC 160, §2-A);
  - leitura do art. 388 da LC 214 e da Portaria RFB 635/2025 no texto oficial.
- **Bloqueios e dúvidas para o supervisor (pesquisa complementar):** ver `docs/NFCORE_R1_RTC_BLOQUEIOS_SUPERVISOR.md`. São os quatro bloqueios (A13, A14, C2, D1) e as dúvidas de A5 e A10, cada um com uma pergunta objetiva.
- **Homologações externas:** habilitação do Fundo no e-CAC; XML/XSD nas SEFAZ, na SVRS e na NFS-e Nacional.
- **Expansão:** bloco C completo, Imposto Seletivo, regimes específicos e NFC-e completa.
- **Decisão de lançamento:** é do Fábio, depois do GO interno e das validações acima.

## 7. Comandos e resultados

Ambiente: Linux, Python do venv do projeto (extras de desenvolvimento), PostgreSQL 16 local isolado (`postgresql://nfcore:***@127.0.0.1:5432/nfcore_test`, banco descartável). SHA da regressão integral: `c025fb3` (worktree limpa).

| Comando | SHA | Resultado |
|---|---|---|
| `ruff check .` | HEAD | Sem problemas |
| `mypy` (configuração do projeto, `src/`) | HEAD | Sem problemas em 589 arquivos |
| `pytest` completo sem PostgreSQL | `4d18723` | 8169 aprovados, 1257 pulados (a maioria por falta de `NFCORE_TEST_POSTGRES_DSN`), 0 falhas |
| `pytest` direcionado R1-RTC (achados com A10, Fundo, serviço, linha do tempo) | HEAD | 42 + 24 + 5 + 7 aprovados |
| `pytest` PostgreSQL do Fundo e do esquema T08 | HEAD | 2 aprovados |
| `pytest` completo com PostgreSQL 16 | `c025fb3` | **9459 aprovados, 4 pulados, 0 falhas** em 19min54s. Mesmos 4 pulos da linha abaixo |
| `pytest` completo com PostgreSQL 16 | `77855b3` (com A10) | **9470 aprovados, 4 pulados, 0 falhas** em 19min02s. Pulos: 2 por falta do pacote `opentelemetry.sdk` no ambiente; 1 por banco V0073 não montado (`test_rtc_group_indicators`); 1 porque a composição de produção em `test_p02_t02_fiscal_surfaces` pede configuração de PostgreSQL além do DSN de teste. Nenhum pulo envolve código R1-RTC |
| `python3 scripts/check_nfcore_plan.py` | HEAD | OK: 59 tarefas, plano em execução (ledger e Master não alterados) |
| `pytest` fase 2: A5 (9), A10 (14), XSD oficial PL_010g (9), achados (42), serviço do Fundo (9), calculadora oficial RFB (19 + 2 pulados) | `b281d60` | Aprovados |
| `pytest` PostgreSQL do Fundo e da jornada do Portal (`test_icms_fund_portal_postgres.py`) | `b281d60` | Aprovados |
| `pytest` A6: linha do tempo por regime (16) e comparação anual (41) | `8c389f3` | Aprovados |
| `pytest` C1: NF-e de devolução (13, com XSD oficial PL_010g e assinatura) e 22 arquivos que usam o construtor de NF-e (600 testes, com PostgreSQL) | HEAD | Aprovados |
| `npm run lint:frontend`, `typecheck:frontend`, `test:frontend`, `build:frontend` | `b281d60` | Aprovados |
| `pytest` completo com PostgreSQL 16 | `b281d60` | **9506 aprovados, 4 pulados, 0 falhas** em 19min41s. Não cobre A6, C1, C3 e C5, que vieram depois e têm as linhas próprias abaixo |
| `pytest` completo com PostgreSQL 16 | `3dcc258` (com A6, C1, C3 e C5) | **9573 aprovados, 4 pulados, 0 falhas** em 20min22s. Mesmos 4 pulos já explicados |
| `pytest` C3: integridade da IA e das simulações (28), devolução do ERP (14) | `dee6030` | Aprovados |
| `pytest` C5: `tests/cognitive` inteiro e jornada PostgreSQL da linha do tempo | `b75734f` | 365 aprovados |
| `npm run lint:frontend`, `typecheck:frontend`, `test:frontend`, `build:frontend` com a aba C5 | `b75734f` | Aprovados |
| CI integral da PR #708 (Python com PostgreSQL, Playwright, build) | `b2fc8b5` | [Execução 50380958652](https://github.com/faabio3131/nf-core-v001/actions/runs/50380958652): **9924 Python aprovados, 7 pulados; Playwright 143 aprovados, 0 falhas** (inclui T21, B9 e C5, corrigidos em `34cd6ad`) |
| `pytest` A8 (4), A9 (1 + 1 PostgreSQL), A15 (3), A13/A14/C2 (6) e regime do C5 (10) | reconciliação de 19/12 | 25 aprovados com PostgreSQL 16 local |
| `pytest` completo com PostgreSQL 16 | reconciliação de 19/12 (sobre `b2fc8b5`) | **9931 aprovados, 10 pulados, 0 falhas** em 17min31s. Pulos: 2 sem `opentelemetry.sdk`, 1 composição de produção, 1 banco V0073 e 6 testes da folha sem o pacote XSD oficial do eSocial neste ambiente (a CI os executa) |
| Playwright (`tests/e2e/portal.spec.js`, inclusive os testes B9 e C5) | — | **Não executado aqui**: o download do navegador é bloqueado neste ambiente. Fica com a CI da PR #708 |

**CI:** a branch está publicada na PR #708. A CI não é monitorada automaticamente; o resultado deve ser conferido à mão em https://github.com/faabio3131/nf-core-v001/pull/708 no SHA correspondente. Nenhum sucesso de CI é declarado aqui.

**Teste existente alterado:** `tests/persistence/test_economy_schema_postgres.py` (`_certify_t08_federal`) passou a declarar o bloco `lc224` da política. Sem ele, a certificação T08 continuaria aceitando benefício federal sem enquadramento, que é justamente o achado F6. O validador não foi enfraquecido; o dado de teste foi completado.

## 8. Riscos principais

1. **Devolução e ajuste de período anterior (A5):** a regra agora segue a competência do fato original, mas a forma de liquidar PIS/Cofins de uma devolução em 2027 de venda de 2026 precisa de confirmação.
2. **FCP e DIFAL em 2029–2032 (A10):** o ICMS-ST já é reduzido pelo fator do ano; FCP e DIFAL positivos continuam recusados até a dúvida normativa ser respondida.
3. **Sucessores federais (A13, A14):** sem o texto primário, o sistema só abre revisão; não aponta caminho.
4. **Documentos e XML (C1, C2):** sem os artefatos oficiais com hash, nada de leiaute novo foi validado.
5. **Fundo:** o prazo de habilitação termina em 31/12/2028. A jornada está no Portal e o teste de navegador passou na CI em `b2fc8b5`.
6. **Créditos presumidos e regimes específicos (A9, A15):** a tabela cCredPres oficial foi recuperada, mas integração da apropriação/Portal, evidência por operação e artefatos técnicos do IS seguem pendentes; os testes de comportamento não são autorização fiscal.

## 9. Registro de conflito e entradas prontas para ledger e Master

O ledger (`docs/NFCORE_V1_EXECUTION_LEDGER.md`), o cronograma central da Economia Fiscal e a Master de conclusão (`docs/NFCORE_V1_COMPLETION_MASTER_EXECUTION_SCHEDULE_2026-10-05.md`) eram alterados pelas PRs #705 e #706, abertas na época. Em 18/12 a #705, a #706 e a #707 foram mescladas; a reconciliação do ledger e da Master v4.2 está agora na PR #709, aberta. Editá-los nesta PR criaria conflito com a #709. Por isso, nesta branch, apenas `docs/NFCORE_RTC_MASTER_EXECUTION_SCHEDULE_2026-10-30.md` (que nenhuma PR aberta toca) recebeu a seção R1-RTC. As entradas abaixo devem ser aplicadas depois que a #709 for decidida.

**Entrada para o ledger:**

```
| R1-RTC | Adequação à reforma tributária (achados F1–F6, Fundo do ICMS com Portal, devoluções, ST 2029–2032, linha do tempo 2026–2033) | PR #708 | IMPLEMENTED_NOT_CERTIFIED | NO-GO interno consolidado; ver docs/NFCORE_R1_RTC_CONFORMIDADE.md |
```

**Entrada para a Master (seção R1):**

```
- R1-RTC (18/12/2026, PR #708): F1–F6 corrigidos com prova; Fundo do ICMS completo (triagem, prazos, dossiê, marcos em PostgreSQL, API e Portal); devolução/estorno/ajuste pela competência original; ICMS-ST 2029–2032 reduzido. Linha do tempo por regime (A6). NF-e de devolução finNFe 4 (C1). IA e ERP sem decidir tributo da reforma (C3). Linha do tempo da reforma por empresa na Central de Economia (C5). Reduções com autoridade revisada (A8); créditos presumidos, IS, monofásico e ZFM com parte interna em falha segura (A9, A15). Cobertura 34/40, sem lacuna interna. Parecer NO-GO interno: bloqueios A9, A13, A14, A15, C2 e D1. Próximo: tabela cCredPres oficial com hash, respostas normativas e decisão de GO.
```

## 10. Próximo passo

1. Fábio confere a CI à mão na PR #708, no SHA mais recente.
2. Concluir integração fiscal governada de A9/A15; consolidar fontes restantes e revalidar D1 após decisão da #709.
3. O supervisor pesquisa as dúvidas de `docs/NFCORE_R1_RTC_BLOQUEIOS_SUPERVISOR.md`, e a validação fiscal profissional revisa as listas da seção 6.

## Atualizacao V3 — Consolidacao e Certificacao Tecnica Interna (2026-12-18)

- **A13/A14 (Beneficios Federais):** `src/kordena_fiscal/tax/federal_benefits.py` preservou contratos existentes (`legal_act` do REIDI e `status` do REINTEGRA) adicionando referencias regulatorias (Decreto 12.955/2026 e Resolucao CGIBS n. 6/2026) e disposicao transitoria sem migracao automatica (`automatic_migration: false`).
- **C2 (Artefatos Oficiais — `src/kordena_fiscal/tax/rtc_official_artifacts.py`):**
  - `Resolucao_CGIBS_06_2026.pdf`: baixado e verificado em 2026-12-18 (`2.896.452` bytes, SHA-256 `9ed7032ef9c25bbee51bdb5e90f60e1ad01a2bf56cb41a28221c3db7f61d419a`).
  - `PL_010i_v1.02.zip` (SVRS): baixado e verificado em 2026-12-18 (`74.509` bytes, 29 entradas, `NFe/nfe_v4.00.xsd` e 20 XSDs de eventos RTC compilados em `lxml.etree.XMLSchema`, SHA-256 `47816c411efac8b585e98d2f7526e9ccf30c96aa4824599f3684270adaf5f25b`).
  - `Tabela cCredPres NF-e`: mantida em **fail-closed** (`external_unavailable`) devido a HTTP 503 no Portal Nacional NF-e em 2026-12-18.
- **A8 (Cesta Basica 100% e Reducoes 30%/60% — `src/kordena_fiscal/tax/rtc_reductions.py`):** elegibilidade selada no backend via `ReviewedRtcReductionAuthority` (SHA-256 `authority_seal`, eliminando booleano autodeclaravel) e integrada verticalmente a `nfe_calculation.py` e `nfe_builder.py`.
- **A9 (Creditos Presumidos IBS/CBS):** eliminado qualquer SQLite paralelo (`sqlite3.connect` removido). Dominio puro em `src/kordena_fiscal/tax/rtc_presumed_credits.py` e persistencia canonica em `src/kordena_fiscal/application/rtc_presumed_credit_service.py` sobre `EconomyStore` (`fm_economy_snapshots`, PostgreSQL RLS por `host_namespace, tenant_id, unit_id, environment`, versoes imutaveis, unicidade de apropriacao e controle cumulativo de estorno).
- **A15 (IS, Monofasico e ZFM/ALC — `src/kordena_fiscal/tax/rtc_special_regimes.py`):** integrado verticalmente a `nfe_calculation.py` e `nfe_builder.py`; ZFM/ALC exige `VerifiedSuframaStatus` emitido por autoridade de backend com validade ativa; IS, Monofasico e emissao XML ZFM/ALC permanecem em **fail-closed** ate regulamentacao/homologacao XSD.
- **Status de GO:** **PENDENTE DE CI REMOTA (PostgreSQL RLS + Playwright E2E) E CAPTURA OFICIAL DA TABELA cCredPres.** Nenhum GO interno prematuro declarado.

## Reconciliação de 19/12/2026

Autorização do Fábio em 19/12/2026: reconciliar este relatório com o trabalho publicado em 18/12, num commit sobre `b2fc8b5`.

- **Estado conferido no GitHub:** main `c17c987` com #705, #706 e #707 mescladas; PR #708 em `b2fc8b5`; PR #709 (ledger e Master) aberta; nenhum commit posterior.
- **V3 do Drive:** o patch A está inteiro em `b2fc8b5`, e três arquivos estão lá numa versão revisada; não há nada a reaplicar.
- **Linhas corrigidas:** a cobertura passou de 33/40 para 34/40 (A8 com ressalva). A9 e A15 passaram de lacuna para bloqueio, porque a parte interna existe e o que falta é externo. E3 passou a D com o Playwright da CI. C2 e D1 tiveram o motivo atualizado. O parecer de cada módulo e o consolidado continuam NO-GO interno.
- **Teste acrescentado:** `tests/cognitive/test_r1_rtc_c5_regime_source.py` (10), que passa o regime da linha do tempo pelo verificador canônico e confere o rótulo da fonte no Portal.
- **A seção “Atualização V3” acima** é o texto do patch A, preservado como estava. Onde ela diz “PENDENTE DE CI REMOTA”, a CI de `b2fc8b5` já aprovou PostgreSQL e Playwright; a tabela cCredPres continuava pendente naquele snapshot, mas foi recuperada na candidata de 19/12.

## Correção do registro A9 (19/12/2026, noite)

Autorização do Fábio em 19/12/2026, 20h09: PR em rascunho sobre `168dd77`, sem merge e sem deploy.

- **Antes:** `record_presumed_credit_appropriation` não consultava a tabela oficial. Os testes da main gravavam o código 02 (que a tabela cCredPres v1.70 não admite em NF-e) com a tabela "fixture-ledger-v1" na competência 12/2026, embora os arts. 168 a 171 da LC 214/2025 só produzam efeitos a partir de 01/01/2027 (art. 544, III).
- **Depois:** o registro chama `check_presumed_credit_metadata` (a mesma consulta da revisão somente leitura, sem segundo leitor) com a versão exata informada, o modelo da chave de acesso, o canal de apropriação (novo campo obrigatório; regra UB122-12 da NT 2025.002 v1.61) e a competência. Grava a versão e o SHA-256 da tabela, o canal e a marca de declaração de pagamento.
- **Prova:** os 7 testes novos falham com o serviço da main (os seis lançamentos indevidos eram gravados) e passam com a correção. Os testes A9 e PostgreSQL foram movidos para 2027, código 01, canal evento.
- **D1:** a #709 foi integrada, mas o ledger e o Master ainda descrevem a #708 como aberta; a atualização desses arquivos compartilhados fica fora desta PR. D1 continua B.
- **Placar:** 22 D, 12 D\*, 6 B (A9, A13, A14, A15, C2, D1), nenhuma lacuna interna. Parecer NO-GO interno mantido.

## Tabela cBenef do RJ (20/12/2026)

Autorização do Fábio em 20/12/2026: pôr a tabela cBenef do RJ no catálogo, numa PR em rascunho, sem merge e sem deploy.

- **Fonte:** "Tabela código de benefício x CST" da SEFAZ-RJ, com o cabeçalho "Tabela atualizada em 04 de dezembro de 2026". PDF de 23 páginas, 705.649 bytes, SHA-256 `f52bd42c90fa5d7d68de99cc36f31c76380d9303605ab29b72afb11f7f864aa0`. O Fábio baixou o arquivo no Chrome dele, na página de Benefícios Fiscais da SEFAZ-RJ (`https://portal.fazenda.rj.gov.br/dfe/beneficios-fiscais/`). O PDF não traz esse endereço, então a origem é a declaração dele. Daqui, o download direto pelo portal cai numa página de bloqueio de IP, e o artefato `sefaz_rj_cbenef` continua `external_unavailable` por esse motivo.
- **O que entrou:** o PDF original em `tax/official/rtc_tables/cBenef_RJ_20261204.pdf` (artefato `sefaz_rj_cbenef_20261204`) e um índice derivado em `tax/official/cbenef_rj_20261204.json`. São 652 linhas e 650 códigos distintos; RJ818367 e RJ822367 aparecem duas vezes, cada um com uma linha encerrada em 30/04/2019 e outra sem fim. O teste refaz a lista a partir do PDF e exige que ela seja igual ao índice.
- **RJ805216:** a linha da fonte traz data de fim 31/02/2021, que não existe. O código fica no índice com o motivo em `review_blocked`, mas `load_official_cbenef_codes("RJ")` não o devolve e `validate_cbenef_for_uf` o recusa até alguém revisar. A data não foi corrigida por inferência.
- **Códigos só da Portaria SUCIEF 65/2019:** RJ801468, RJ801469, RJ805460, RJ805461, RJ805462, RJ805463, RJ808466, RJ818468 e RJ818469 constam da portaria (tabela 5.2 da EFD) e não constam da tabela de 04/12/2026. Ficam fora do índice e são recusados como "não consta". A portaria fala da EFD, não da NF-e, e não entrou no código.
- **Alcance:** o índice confere só a presença do código. Ele não confere CST nem vigência; essa matriz existe para ES e RS (planilhas), e para o RJ exigiria ler as colunas do PDF por posição, o que não foi feito. Nenhum caminho de emissão consome este índice, e o artefato segue com `transmission_ready=False`.
- **Testes:** `tests/tax/test_r1_rtc_rj_cbenef_catalog.py` (19 casos). Com o código da main, 18 deles falham. Também foram ajustados dois testes antigos: o que esperava o RJ fechado agora confere que uma UF sem índice segue fechada, e a lista de artefatos ganhou `sefaz_rj_cbenef_20261204`.
- **Placar:** sem mudança (22 D, 12 D\*, 6 B). A15 e C2 continuam B, porque a matriz CST × vigência do RJ, os binários do IS e a prova de ativação oficial seguem pendentes. O parecer consolidado continua NO-GO interno.
