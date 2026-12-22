> **CURRENT — Reconciliação V4 (19/12/2026):** R0 integrado pela #705; folha #707 integrada
> em `b65753a414ff3b316141c74c6db19e694ca2015a` com CI e governança pós-merge
> aprovadas (runs 50306406330 e 50306406282). Os 27 IDs mantêm os estados e
> gates da [Master v4.2](NFCORE_V1_MASTER_V4_2_2026-12-17.md). #706 integrada
> em `c17c9871b26f00a08f3358d11f148fc47dec9cc9`; [CI pós-merge](https://github.com/faabio3131/nf-core-v001/actions/runs/50373881457) e [governança](https://github.com/faabio3131/nf-core-v001/actions/runs/50373881464) aprovadas. O RPO de 15 min e a restauração externa ainda precisam de evidência R2/C5.
> #708 (HEAD `e4826d8e` + candidata V4) incorpora provas primárias oficiais (SVRS `cCredPres`, Planalto LC 214/Decreto 12.955/Lei 15.588, SEFAZ-GO `cBenef`), mantendo fail-closed para downloads pendentes do Portal NF-e e da SEFAZ-RJ; aguarda CI integral no HEAD final, T2 efetiva e autorização de merge.
> Não há nova certificação de IDs nem de Santos R3.2; homologações externas permanecem separadas.

> **HISTÓRICO — 17/12/2026 — T33 DONE_CERTIFIED_INTERNAL • Master 51/51 • Master v4.2 adotada • R0 em PR de rascunho • matriz aprovada • R1 autorizado (construção).** [PR #704](https://github.com/faabio3131/nf-core-v001/pull/704) feat/nfcore-t33 em e6b0dfa97d3012fc82ce615fd31de55515c9ab44 → main 10330c57b6c79394facbc438c8f7e11c73cfd436, árvore idêntica ecb699c4e43c32ab9bb762baf9efb239a16eb55c. Na candidata, [CI #4094](https://github.com/faabio3131/nf-core-v001/actions/runs/49935381772), governança #3495, PR Block Completeness #1976 e evidência XSD T28 #18 aprovadas. [CI pós-merge #4095](https://github.com/faabio3131/nf-core-v001/actions/runs/49948159257) e [governança #3496](https://github.com/faabio3131/nf-core-v001/actions/runs/49948159705) aprovadas na main. Master 51/51 (100%), ERP 18/18; auditoria independente de 17/12 sem achado crítico. O proprietário adotou a **Master v4.2** como cronograma único e oficial: `docs/NFCORE_V1_MASTER_V4_2_2026-12-17.md`. Blocos: I (51/51 fechado), R0 documentação, R1 engenharia (monitoramento externo sem assinatura paga e correção do backup, RPO confirmado no repositório), R2 certificação operacional interna, R3 certificação comercial real, H01–H06 inalteradas. Os 27 IDs sem aceite do plano de 59 estão reconciliados em `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md` (A 9, B 11, C 2, D 5); nenhum foi marcado concluído fora da ordem do ledger. Matriz de lançamento aprovada pelo proprietário em 17/12/2026 em `docs/coverage/NFCORE_V1_LAUNCH_MATRIX_PROPOSAL_2026-12-17.md` (NFC-e completa na expansão como prioridade 1; Cajamar na matriz inicial com limitações de substituição e PDF municipal registradas; Santos, Salto e Louveira preservados), aguardando aprovação. Verificações de Contabo, Cakto e FM Command pendentes, somente leitura. **Certificação comercial definitiva não declarada.** NFCore sem clientes ativos; branch production em a489cfb090f52ac40ecaa0a8da47ed697c6db8ff (06/12) preservada, 355 commits atrás da main; plano de atualização da produção vem depois do R0 e exige autorização específica. XLSX v4.1 na Biblioteca do proprietário a reconciliar com a v4.2. Sem merge do R0, deploy, compra real, transmissão fiscal ou monitoramento automático.

> **HISTÓRICO — 16/12/2026 — T32 DONE_CERTIFIED_INTERNAL • T33 IMPLEMENTED_NOT_CERTIFIED.** [PR #703](https://github.com/faabio3131/nf-core-v001/pull/703) feat/nfcore-t32 em 3b73d08ad23c2b80934391c8e13ec59ba66ed819 → main 8b1938fb56800a19c803d3e2d26bb3c9b132b5a5, base 241fb0c93eb2841b6be063f5fa2b681ad9e1a36b. Árvore idêntica à candidata. [CI #4092](https://github.com/faabio3131/nf-core-v001/actions/runs/49902487487) aprovada na segunda tentativa após falha do Docker Hub, governança #3493 e T2 #1975 aprovadas. Na candidata, Python 9.392 aprovados e 1 skip por dependência de PostgreSQL na composição produtiva, Playwright 139 aprovados. [CI pós-merge #4093](https://github.com/faabio3131/nf-core-v001/actions/runs/49925577834) e [governança #3494](https://github.com/faabio3131/nf-core-v001/actions/runs/49925577714) aprovadas na main com os mesmos totais. Master 50/51 (98,04%), ERP 18/18. T33 em feat/nfcore-t33 a partir de 8b1938fb. Ver docs/NFCORE_T33_FOLHA.md. Próximos passos incluem CI, XSD, governança, T2 efetiva e autorização específica de merge. Sem monitoramento automático, deploy ou operações reais.

> **HISTÓRICO — 16/12/2026 — T31 DONE_CERTIFIED_INTERNAL • T32 IMPLEMENTED_NOT_CERTIFIED.** [PR #702](https://github.com/faabio3131/nf-core-v001/pull/702) feat/nfcore-t31 em 4e41d93ec89018429290d332f65fd0e7da73625a → main 241fb0c93eb2841b6be063f5fa2b681ad9e1a36b, sem diferenças de arquivos. CI #4090, governança #3491 e T2 efetiva #1974 aprovadas na candidata. Python 9.385 aprovados e 1 skip por dependência de PostgreSQL na composição produtiva, Playwright 138 aprovados. [CI pós-merge #4091](https://github.com/faabio3131/nf-core-v001/actions/runs/49885141074) e [governança #3492](https://github.com/faabio3131/nf-core-v001/actions/runs/49885141195) aprovadas na main. Mesmos totais de testes da candidata. Master 49/51 (96,08%), ERP 18/18. T32 em feat/nfcore-t32, base 241fb0c9. Auditoria da CPP e RAT/FAP da folha ordinária de 2026, atualização SELIC, ledger simulado e dossiê contábil. Ver docs/NFCORE_T32_AUDITORIA_INSS.md. Exigir CI, governança, T2 efetiva e autorização específica antes do merge. T33 bloqueada. Sem monitoramento automático, deploy, transmissão ou pagamento.

> **HISTÓRICO — 16/12/2026 — T31 IMPLEMENTED_NOT_CERTIFIED.** **T30 DONE_CERTIFIED_INTERNAL · 16/12/2026.** [#701](https://github.com/faabio3131/nf-core-v001/pull/701) ca49feacd252d8170150b77d0f0bd505e77e63c6 → 69fa95a989303b82e4b0b88f34fe7302e7e05e91, sem diferenças de arquivos. CI #4088, governança #3489, T2 #1973 e XSD #17 aprovados. [Pós #4089](https://github.com/faabio3131/nf-core-v001/actions/runs/49870080887) e [governança #3490](https://github.com/faabio3131/nf-core-v001/actions/runs/49870080756) PASS. Python 9.376 aprovados e 1 skip, Playwright 138 aprovados. Master 48/51 (94,12%), ERP 18/18. T31 em feat/nfcore-t31, auditoria consultiva da prévia mensal e AFD. Ver docs/NFCORE_T31_AUDITORIA.md. Conferir CI, governança e T2 efetiva antes de solicitar merge. T32 e H01 bloqueadas. Sem monitoramento automático de testes ou CI, deploy, transmissão ou pagamento.

> **HISTÓRICO — 16/12/2026 — T29 DONE_CERTIFIED_INTERNAL • T30 IMPLEMENTED_NOT_CERTIFIED.** [#700](https://github.com/faabio3131/nf-core-v001/pull/700) e8818fb5dfa44779341307d0ffdef5136f8395bc → 48f3c1f5f1eea627a830e62f1fc860aa99f99ce5 sem diferenças. CI #4082, governança #3483, T2 #1963, [pós #4083](https://github.com/faabio3131/nf-core-v001/actions/runs/49824056895) e [governança #3484](https://github.com/faabio3131/nf-core-v001/actions/runs/49824056904) PASS. 9.338 Python aprovados, 1 skip e 136 Playwright aprovados. Master 47/51 (92,16%), ERP 18/18. T30 [#701](https://github.com/faabio3131/nf-core-v001/pull/701) em feat/nfcore-t30, perfil interno AFD 004 REP-A/P e lotes FEBRABAN 240 de crédito e Pix simulados. Local 278 Python, 32 frontend e 6 E2E PASS. Revalidar CI, governança, XSD e T2 efetiva antes do merge, ver docs/NFCORE_T30_FOLHA.md. T31 e H01 bloqueadas. Sem merge da T30, deploy, transmissão ou pagamento. Não monitorar CI automaticamente.

> **HISTÓRICO — 16/12/2026 — T28 DONE_CERTIFIED_INTERNAL • T29 IMPLEMENTED_NOT_CERTIFIED.** #699 f19c864ae658b4d0caca11853a3d9027d77aa32c → 365358c1ca61135610a6f196b5817cbe7f4a2bec, sem diferenças. CI #4078, governança #3479, XSD #13, T2 #1960, pós #4079 e governança #3480 PASS. Python 9.329 PASS e 1 skip, Playwright 135 PASS. Master 46/51 (90,20%), ERP 18/18. T29 em feat/nfcore-t29, ver docs/NFCORE_T29_OBRIGACOES.md. Conferir CI, governança e T2 no HEAD da PR antes da aprovação de merge. T30 e H01 bloqueadas. Sem deploy, transmissão ou pagamento.

> **HISTÓRICO — 16/12/2026 — T27 DONE_CERTIFIED_INTERNAL • T28 IMPLEMENTED_NOT_CERTIFIED.** [PR #699](https://github.com/faabio3131/nf-core-v001/pull/699), feat/nfcore-t28, base main 84e456249384228e4fc66d9c5f6a9d4c1d933fa8. Prévia anterior fd2572085ba47b04a57c891c079ad0ce48d35c18 teve CI #4077, governança #3478 e XSD #12 PASS, T2 não aplicada em Draft. Nova candidata com demonstrativos, recuperação e E2E. Ver docs/NFCORE_T28_ESOCIAL.md. Verificar CI, governança, XSD e T2 fora de Draft pelo HEAD da PR antes da autorização específica de merge. Master 45/51, ERP 18/18. Sem deploy ou transmissão. T29 e H01 bloqueadas.

> **HISTÓRICO — 16/12/2026 — T27 DONE_CERTIFIED_INTERNAL • T28 IN_PROGRESS.** [PR #699](https://github.com/faabio3131/nf-core-v001/pull/699) em Draft, feat/nfcore-t28. Último HEAD verificado antes deste incremento d4721b31005a0e7eebbd26ec3f8e58e6b2124ba1, CI #4076, governança #3477 e XSD #11 PASS, #1956 não aplicou T2 em Draft. Dez projeções em recortes sintéticos e fila simulada em base isolada. Ver docs/NFCORE_T28_ESOCIAL.md para evidências, limites e nova CI obrigatória. Master 45/51 (88,24%), ERP 18/18. T29 e H01 bloqueadas. Sem merge, deploy ou transmissão.

> **HISTÓRICO — 15/12/2026 — T27 DONE_CERTIFIED_INTERNAL • T28 EM PREPARAÇÃO.** #698 `ffb84f0a3021ce5b2107cb9e73e54ba37439876c` → `84e456249384228e4fc66d9c5f6a9d4c1d933fa8`, sem diferença de arquivos. CI #4064, governança #3465, completude #1945 PASS. [Pós #4065](https://github.com/faabio3131/nf-core-v001/actions/runs/49645050570) e [governança #3466](https://github.com/faabio3131/nf-core-v001/actions/runs/49645050508) PASS. Python 9.287 PASS/1 skip; Playwright 133 PASS; Mypy 569 fontes. Master 45/51 (88,24%), ERP 18/18; XLSX ainda a reconciliar. T28 — Motor eSocial (XSD + Sandbox), branch `feat/nfcore-t28`, autorizada após T27; implementação ainda não comprovada. T29 e H01 bloqueadas. Homologação contábil/fiscal externa e auditoria independente integral pendentes. Sem deploy.

> **HISTÓRICO — 15/12/2026 — T26 DONE_CERTIFIED_INTERNAL • T27 IMPLEMENTED_NOT_CERTIFIED.** #697 26033b0015736f9449a91b95b9abced4b927dbac → 6f0a916004d1c9dcf2528758dc55e2cc4f444654 sem diferença de arquivos. CI #4062, governança #3463, T2 #1944 PASS. [Pós #4063](https://github.com/faabio3131/nf-core-v001/actions/runs/49630230903) e governança #3464 PASS. 9.430 aprovados, 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 44/51 (86,27%). T27 em feat/nfcore-t27-provisions, ver docs/NFCORE_T27_PAYROLL_PROVISIONS.md. T28 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — T25 DONE_CERTIFIED_INTERNAL • T26 IMPLEMENTED_NOT_CERTIFIED.** #696 5a018b72cf0309fa3f7863da3a21afe4eb66092c → 79cf27dd7eab0ccdcbc465ec262a11219bd8581c sem diferença de arquivos. CI #4060, governança #3461, T2 #1943 PASS. [Pós #4061](https://github.com/faabio3131/nf-core-v001/actions/runs/49619802672) e governança #3462 PASS. 9.407 aprovados, 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 43/51 (84,31%). T26 em feat/nfcore-t26-cct-retro, ver docs/NFCORE_T26_COLLECTIVE_PAYROLL.md. T27 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — T24 DONE_CERTIFIED_INTERNAL • T25 IMPLEMENTED_NOT_CERTIFIED.** #695 114600afc1e875fb97dda4f156d330561770ea71 → 8b58d452f7cec253b519d51f3c3c8d232bdb9856 sem diferença de arquivos. CI #4056, governança #3457, T2 #1937 PASS. [Pós #4057](https://github.com/faabio3131/nf-core-v001/actions/runs/49584498398) e governança #3458 PASS. 9.351 aprovados e 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 42/51 (82,35%). P2 de quitação de dezembro em janeiro corrigido na candidata T25, ainda fora da main. Seguir docs/NFCORE_T25_PAYROLL_EVENTS.md em feat/nfcore-t25-payroll-events. T26 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — T23 DONE_CERTIFIED_INTERNAL • T24 IMPLEMENTED_NOT_CERTIFIED.** #694 3d738e5259ba0fc3b60425806803fde89077698d → 2bbc8bdb329686136a0eecda4371f1d873e8ec44 sem diferença de arquivos. CI #4054, governança #3455, T2 #1934 PASS. [Pós #4055](https://github.com/faabio3131/nf-core-v001/actions/runs/49571329540) e governança #3456 PASS. 9.295 aprovados e 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 41/51 (80,39%), ERP 18/18. Seguir docs/NFCORE_T24_MONTHLY_PAYROLL.md em feat/nfcore-t24-monthly-payroll. T25 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — ERP-15 DONE_CERTIFIED_INTERNAL • T23 IMPLEMENTED_NOT_CERTIFIED.** [#694](https://github.com/faabio3131/nf-core-v001/pull/694) com cadastro DP, RLS e Tabela 03 em revisão. Evidência de CI vinculada ao HEAD na PR. Sem merge da T23. #693 ac32d852ac5548cc5acc87a7c87512bdbc172778 → c4819ff5c8282e66de0eeffabc01b25f0461fa29, sem diferença de arquivos. CI #4051, governança #3452 e T2 #1929 PASS. [Pós #4052](https://github.com/faabio3131/nf-core-v001/actions/runs/49453683593) e governança #3453 PASS. 9.263 aprovados, 1 skip prévio em test_p02_t02_fiscal_surfaces.py:397. ERP 18/18, Master 40/51 (78,43%). T22 #672 e ERP-15 liberam T23. Seguir docs/NFCORE_T23_PAYROLL_HANDOFF.md em feat/nfcore-t23-payroll-foundation. T24 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 14/12/2026 — ERP-14 DONE_CERTIFIED_INTERNAL • ERP-15 IN_PROGRESS.** #692 7d40bb61abc74f49a96b21fd047e87a823685a5a → d010d0d0ae9e96c1d9926348684b00c7de89892c, árvore 649a08c88d16b3e4d2e3bce8bc4fc64aaa40bd0e. CI #4049, governança #3450, T2 #1926 PASS. [Pós #4050](https://github.com/faabio3131/nf-core-v001/actions/runs/49446778564) e governança #3451 PASS. 9.257 testes aprovados e um skip prévio em test_p02_t02_fiscal_surfaces.py:397. Quotas por processo. Master 39/51 (76,47%), ERP 17/18. Seguir docs/NFCORE_ERP15_HANDOFF.md na branch feat/nfcore-erp15-integrated-certification. Sem liberação de T23, homologação ou deploy.

> **HISTÓRICO — 14/12/2026 — ERP-13 DONE_CERTIFIED_INTERNAL • ERP-14 IN_PROGRESS.** #691 72884beed1e9cb73b6854431ac63b8eb5c6e3610 → 0181b2a22a785b715eff164cacff47284ebf5f0b, árvore 4c725bc08104ed90e991a4e1f53868cae3003eb7. CI #4047, governança #3448, T2 #1923 PASS. [Pós #4048](https://github.com/faabio3131/nf-core-v001/actions/runs/49399902642) e governança #3449 PASS. Python 9.081, frontend 32, SDK 3 e Playwright 130 (9.246 PASS, um skip preexistente em test_p02_t02_fiscal_surfaces.py:397). Portal Bling operacional no recorte interno, demais contratos consultivos. Master 38/51 (74,51%), ERP 16/18. Seguir feat/nfcore-erp14-resilience. ERP-15 bloqueada. Sem deploy.

> **HISTÓRICO — 14/12/2026 — ERP-16 DONE_CERTIFIED_INTERNAL • ERP-13 IN_PROGRESS.** #690 9a54e5ef1907e58a9d613191b73c6be928e7b406 → 2283efa8deaa3c422684f41bc5df1c3cc4349324, mesma árvore 7d1f8c7dd09ac623d29e235d90f7cb79d82afab5. CI #4044, governança #3445 e T2 #1919 PASS. [Pós #4045](https://github.com/faabio3131/nf-core-v001/actions/runs/49376059730) e governança #3446 PASS. Python 9.077, Portal 32, SDK 3 e Playwright 128 (9.240 PASS, 1 skip preexistente em test_p02_t02_fiscal_surfaces.py:397). Modelos comerciais e importação externa pendentes. Master 37/51 (72,55%), ERP 15/18. Seguir feat/nfcore-erp13-integration-center. ERP-14 bloqueada. Sem deploy.

> **HISTÓRICO — 14/12/2026 — ERP-12C DONE_CERTIFIED_INTERNAL • ERP-16 IN_PROGRESS.** SAP Business One #688 03725c9be00afb0ca4db7be29506ee06130f3295 → a90af88b005195734cbcfd6d27dfd0e1148cc3c9. CI #4038, governança #3441, T2 #1914, [pós #4040](https://github.com/faabio3131/nf-core-v001/actions/runs/49355288246) e governança #3443 PASS (9.145 testes). S/4HANA #689 4a687afe29738bfc69bab8c655bdb2d309e9b76d → 72ebecfa90e287e721b0277730ef5d7cbb16c6b4. CI #4039, governança #3442, T2 #1916, [revalidação #4042](https://github.com/faabio3131/nf-core-v001/actions/runs/49355492796) e [pós #4043](https://github.com/faabio3131/nf-core-v001/actions/runs/49363578412) com árvore fbf718dd6899fad159a100a9549531a1a86c6dfb e governança #3444 PASS (9.197 testes). Em ambos, um skip preexistente em test_p02_t02_fiscal_surfaces.py:397. Sandbox SAP de parceiros e pedidos com retorno simulado. Homologação externa pendente. Master 36/51 (70,59%), ERP 14/18. Seguir feat/nfcore-erp16-accounting-export antes da ERP-13, conforme v4.1 e decisão do proprietário. Sem deploy.

> **HISTÓRICO — 14/12/2026 — ERP-12B DONE_CERTIFIED_INTERNAL • ERP-12C IN_PROGRESS.** Protheus #686 e4186f0ee507f198c2bb4f433361981af99e7b75 → e001566215ca075dc66be5cae6008d9a148ad30a. CI #4033, governança #3437, T2 #1910, [pós #4035](https://github.com/faabio3131/nf-core-v001/actions/runs/49332597601) e governança #3439 PASS (9.035 testes). WinThor #687 a7d74d41ceb324f4deee8c2c513a481c9b46cfee → 7bee172e5901679bb08d46e2250cab92d7471f03. CI #4034, governança #3438, T2 #1909, revalidação #4036 sobre e0015662 e [pós #4037](https://github.com/faabio3131/nf-core-v001/actions/runs/49338273371) com árvore idêntica b01cb71100609ac0cb8494634f23bb3d1c362354 e governança #3440 PASS (9.095 testes). Um skip preexistente por execução. Recorte TOTVS de clientes e retorno de alias simulado. Sem pedidos reais ou deploy. Master 35/51 (68,63%), ERP 13/18. Validar separadamente feat/nfcore-erp12c-business-one e feat/nfcore-erp12c-s4hana antes de fechar SAP.

> **HISTÓRICO — 14/12/2026 — ERP-12A DONE_CERTIFIED_INTERNAL • ERP-12B IN_PROGRESS.** [#685](https://github.com/faabio3131/nf-core-v001/pull/685) integrada em `ce8dd011ca0fa39465a9cfd674c454d5fe5035ac`, candidata `af44269072270a48336d80f4b976aeaf6bf61bb0`, mesma árvore `2daa8789c4d2ffb5dbc2277f71d1ee13723b6ba5`. CI #4031, governança #3435 e T2 #1904 PASS. [CI pós #4032](https://github.com/faabio3131/nf-core-v001/actions/runs/49319927081) e governança #3436 PASS. Python 8.818 PASS, 1 skip preexistente fora do Odoo, frontend 32, SDK 3, Playwright 128 (8.981 PASS). Imagens, segurança, restore e readiness PASS. Master 34/51 (66,67%), ERP 12/18. Odoo limitado ao sandbox. ERP-12B em duas PRs independentes, branches `feat/nfcore-erp12b-protheus` e `feat/nfcore-erp12b-winthor`. Acompanhar os dois HEADs. ERP-12C bloqueada. Sem deploy.

> **HISTÓRICO — 14/12/2026 — ERP-11 DONE_CERTIFIED_INTERNAL • ERP-12A Odoo IN_PROGRESS.** [#684](https://github.com/faabio3131/nf-core-v001/pull/684) integrada na main `41f65c463e23cb72dfe1d1db81a6da1c34e17161` a partir de `ba0cf0035c5e89ba70b0510f026c0517c92c67b5`, árvore idêntica `bc73a599d01370dd6f763f7ae3d92195760c0d0a`. CI #4029, governança #3433 e T2 efetiva #1901 PASS. [CI pós #4030](https://github.com/faabio3131/nf-core-v001/actions/runs/49308420650) e governança #3434 SUCCESS. Python 8.771 PASS e 1 skip preexistente fora da Conta Azul, frontend 32, SDK 3 e Playwright 128 (8.934 PASS). Segurança, imagens, restore e readiness PASS. Master 33/51 (64,71%), ERP 11/18. Conta Azul limitada ao escopo documentado, homologação externa pendente. Branch `feat/nfcore-erp12a-odoo19`. Sem deploy. ERP-12B bloqueada.

> **HISTÓRICO — 14/12/2026 — ERP-10 DONE_CERTIFIED_INTERNAL • ERP-11 Conta Azul IN_PROGRESS.** [#683](https://github.com/faabio3131/nf-core-v001/pull/683) integrada na main `e4071a7a342e0c000405a086df5f020ff55c380b`, sem diferença de arquivos contra `a55ad9113a6ae6d1fa808dc0bbcc5f6746222299`. CI #4025, governança #3429 e T2 efetiva #1896 PASS após #1895. [CI pós #4026](https://github.com/faabio3131/nf-core-v001/actions/runs/49207215809) e governança #3430 PASS. Python 8.703 PASS e 1 skip preexistente, frontend 32, SDK TS 3 e Playwright 128 = 8.866 PASS. Mypy 544 fontes, segurança, imagens, restauração, readiness e ensaio v21→v23 PASS. Master 32/51 (62,75%), ERP 10/18. Omie EXTERNAL_BLOCKED. Sem deploy, credenciais reais ou efeitos fiscais. Próxima entrega em `feat/nfcore-erp11-conta-azul-v1`. ERP-12A bloqueada.

> **HISTÓRICO — 13/12/2026 — ERP-09 DONE_CERTIFIED_INTERNAL; ERP-10 Omie em execução.** PR #682 MERGED em `8af59254f15acc5ebdcca2201257a166734a3a2c`, HEAD autorizado `0fe656b245d419f8c2464c8d657a4015ddd3b4d0`, árvore `9c22027252d9eeef977833a7e46ef232b980b8e1` idêntica; CI pré #4008, gov #3412, T2 efetiva #1872, [CI pós-merge #4009](https://github.com/faabio3131/nf-core-v001/actions/runs/49163005222) e gov #3413 SUCCESS. 8.557 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS = 8.720 PASS; Mypy 536 fontes, segurança, containers, restore/readiness PASS. Master 31/51 (60,78%), ERP 9/18 (50%), Central 22/22, externas 0/6, zero violações; `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-12-13_ERP09_CERTIFICADA.xlsx`, SHA-256 `29286ad0ac7f5496bc311081d531a1ba416426055afa02edc1bbc3ec95bb40da`, biblioteca `libfile_68f1374b376c8191b33fc37e16ebf0a4`; sete abas/277 fórmulas preservadas, fonte anterior intacta. [Certificação](https://github.com/faabio3131/nf-core-v001/issues/620#issuecomment-7680738703) e [Master](https://github.com/faabio3131/nf-core-v001/issues/620#issuecomment-7680792498). ERP-09 certificada no recorte sandbox; OLIST-G01–G15, identidade real/contratos externos e riscos cofre produtivo/limpeza/quota distribuída permanecem registrados, nenhum live. ERP-10 autorizada, única frente `feat/nfcore-erp10-omie-v1-universal`, primeira fatia interna: contrato revisado Omie v1, codec POST JSON de leitura de produtos, paginação e projeção validada, manifesto sandbox e ingresso ERP-06, testes escritos; nenhuma execução local alegada, CI própria obrigatória. Autenticação governada da dupla de credenciais, identidade, coleta/replay, demais mapeamentos e retorno permanecem pendentes. ERP-11 bloqueada. Preservar 51 internas/18 ERP/59 IDs, ERP-16 antes ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. Auditoria independente global Claude Code ao final V1. Production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada; sem merge de ERP-10, deploy ou chamadas reais. CI #4010 SUCCESS na primeira fatia `4f5b6d57734d0d8e4e1b718a0af7bad2f1ea4971`, árvore `bd123c353bf7e5a7a4619a3560a1629d58dcadd5` idêntica ao checkout `e30ac528a91f948f61061ed5a5672298b1a5d1a0`; gov #3414 e Draft #1873 SUCCESS; 8.575 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS = 8.738 PASS, Mypy 538 fontes. Segunda fatia candidata: método OMIE_APP_PAIR no gateway ERP-04, par JSON fechado no vault existente, pin de provider/produto/versão/operação/URL/escopo interno products.read, corpo redigido com duração explícita e sem header genérico, revalidação das autoridades e egress existentes. Testes novos escritos para segregação, material inválido, revogação, DNS, rotação e fechamento de buffers. Não afirmar prova de identidade real, transporte ou consentimento persistido Omie; ainda pendentes, juntamente com limites, cursor/captura, demais fatos e retorno. Nova CI integral obrigatória. Sem chamada real, alteração de main/production ou deploy. Master 31/51, ERP 9/18 e ERP-11 bloqueada. CI #4011 SUCCESS no HEAD b6cfcbe8f2141cb7c5900962f1d5c33376f892a1: 8.754 PASS/1 skip preexistente, Mypy 538, gov #3415 e Draft #1875. Nova candidata: extração de autoridade persistida e captura comuns sem alterar chaves/schema/producer Olist; consentimento Omie e grant pinado na mesma receipt, CAS/MFA/CSRF; revalidação explícita de credencial após preparação. Testes de persistência, pausa e revogação escritos; nova CI necessária. Transporte, orçamento, composição do pull Omie, demais fatos e retorno ainda em construção. Sem merge/deploy, Master 31/51 e ERP 9/18, ERP-11 bloqueada. Continuação terceira fatia B: composição autenticada do catálogo com prova independente injetada vinculada a revisão/versionamento de credencial, POST fixo e redigido, revalidação de grant/egress antes e após dispatch e replay, orçamento conservador por App Key e método no processo, cooldown/denial, paginação 1-based e captura durável ERP-06, regressões de replay/rescan/pausa/prova ausente/425 SQLite/PostgreSQL e limites escritas. Sem fábrica de conexão default ou ligação live; identidade real, TLS produtivo, quota distribuída e outros fatos/retorno ainda não certificados. Nova CI obrigatória; não declarar DONE. Master 31/51, ERP 9/18 e ERP-11 bloqueada. Quarta fatia: mapeamentos de empresa, parceiro, pedido faturado/autorizado e recebimento conciliado implementados via ERP-02/06 em-processo, com provas de relação, moeda, vínculo e timestamp quando necessários. Manifesto revisão 1.1.0 e extrato revisado pinados (011e7c674941f26e1190873ea4105c3939e55471e82e443a0c49debf7f0abf87; 81edda15d7670109f2a6b4101138182c5826c3d4b71951bedac5c2c58fe27514); testes de contrato, negação e ingresso SQLite/PostgreSQL escritos. Não há transporte autenticado destas quatro operações, incremental completo, espelho fiscal ou homologação de retorno. A declaração de relacionamento de cliente não deriva do endpoint e contas a receber/parcelas não viram pagamentos. CI #4013 no HEAD anterior passou Ruff/Mypy; nova CI obrigatória. Master 31/51, ERP 9/18, ERP-11 bloqueada; sem merge/deploy/chamadas reais. CI #4017 FAILURE: sete testes PostgreSQL colidiram binding/host sintéticos; fixture corrigida sem alterar autoridade ou testes. CI #4019 Ruff PASS/Mypy FAILURE por tipo opcional em parser de alteração; corrigido. Candidata: janelas autenticadas de clientes/vendas, filtro inclusão/alteração documentado, cursor ERP-06 com limite/total/último ID, detalhe revalidado, testes de duas páginas/replay/drift SQLite/PostgreSQL; plano offline de retorno NF-e autorizado via ERP-06/arquivo/grant, listagem de reconciliação sem provar digest externo, fábrica TLS pinada comum, testes de contrato/negação e TLS sintético. Não afirmar cobertura incremental integral, efeitos externos, retorno escrito, identidade real ou quota distribuída; ERP-14 governa quota e observabilidade. Nova CI integral obrigatória. Master 31/51, ERP 9/18, ERP-11 bloqueada; sem merge/deploy/chamadas reais. CI #4022 SUCCESS no HEAD e573800d61b83f8f0fbe7d804247006c29f2defc, Ruff/Mypy 544 fontes/Pytest 8.687 PASS e 1 skip preexistente, gov #3426/completude #1888/#1889 PASS. Nova candidata: reconciliação de duas varreduras completas de uma mesma janela por captura imutável e checkpoint ERP-06, comparação identidade/versão/digest sem apagar fatos nem avançar watermark; retorna ausentes, novos e alterados. Retorno offline: ObterNfe via porta interna de leitura, compara XML UTF-8 recuperado com SHA-256 do arquivo e revalida aprovação; sem escrita, sem afirmar contrato de publicação atômica ou transporte real autenticado. Testes SQLite/PostgreSQL escritos. Fonte https://app.omie.com.br/api/v1/produtos/dfedocs/. Nova CI obrigatória; ERP-10 IN_PROGRESS, ERP-11 bloqueada, Master 31/51 e ERP 9/18. Sem merge/deploy.

> **HISTÓRICO — 13/12/2026 — ERP-08 DONE_CERTIFIED_INTERNAL; ERP-09 em fechamento técnico, ERP-10 bloqueada.** Main `7ea8634a7e2447dd15fe035fa5a19fa4b57714d2` (#681, CI pós-merge #3998/gov #3402 SUCCESS); production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada. Única frente: PR #682 OPEN/DRAFT, branch `feat/nfcore-erp09-olist-v3-universal`. Candidata de código `0492bcc17315286f5f0ef47e0d44c97889fc5a75`: [CI #4006](https://github.com/faabio3131/nf-core-v001/actions/runs/49126257326) SUCCESS, governança #3410 e completude em Draft #1865/#1866 SUCCESS; 8.553 Python PASS, 1 skip preexistente fora dos cenários Olist (tests/runtime/test_p02_t02_fiscal_surfaces.py:397), 128 Playwright, 32 frontend, 3 SDK TS = 8.716 PASS; Ruff/Mypy 536 fontes, segurança, containers, restore e readiness PASS. Checkout sintético `3b5093ead6d1eb3ef9d27cc444d85ed89d673c33`, árvore `234f4ab8c5b498943b55cfffda526889bb19bd8b` idêntica à candidata testada. Composição autenticada interna, vault local OAuth versionado, captura/replay, revalidação de consentimento, mapeamentos complementares e limite por conta no processo implementados/testados no recorte sandbox; sem alegar quota distribuída, cofre produtivo, contrato externo integral ou homologação real. Reconciliação Markdown posterior altera somente documentação: novo HEAD requer CI/governança próprias, revisão de engenharia conclusiva, T2 efetiva, autorização específica de merge, árvore integrada e CI pós-merge. Não promover ERP-09 a DONE_CERTIFIED_INTERNAL antes desses gates. Auditoria independente global pelo Claude Code reservada ao final de toda construção V1. Master permanece 30/51 (58,82%), ERP 8/18 (44,44%), Central 22/22, externas 0/6; XLSX certificado ERP-08 preservado: `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-12-12_ERP08_CERTIFICADA.xlsx`, SHA-256 `63d8760f82988ff5c4642c446c4705d6ccc93eeb692a6f3bbba711041564708a`, biblioteca `libfile_49ebed9386d88191b28194369887b5c7`. Preservar 7 abas/277 fórmulas quando reconciliar XLSX, OLIST-G01–G15, 51 internas/18 ERP/59 IDs históricos, ERP-16 antes ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. Sem merge, deploy, chamadas reais ou ativação externa. [Decisão e checkpoint](https://github.com/faabio3131/nf-core-v001/issues/620#issuecomment-7675699372). CI #4007 SUCCESS no HEAD documental d0f483b25b7b2e2a798bb07b325bd145fd498954, árvore ff71766af864c7e6a9ce4f8f06ab08de14191478 idêntica ao checkout 8a13661bb33037c0173454ee83bc61f12359a13f; gov #3411 e Draft #1868 SUCCESS, 8.716 PASS/1 skip preexistente, Mypy 536. Revisão conclusiva identificou duas lacunas internas não exercitadas na CI: assinatura de coleta lenta comparada ao relógio inicial e conflito semântico da mesma versão em nova varredura por mudança do timestamp de captura. Correção cirúrgica candidata: relógio confiável de recebimento após coleta, sem ampliar janela HMAC, e recibo mínimo imutável de primeira captura por chave semântica na inbox existente, com precedência/conferência do fato canônico já consumido; sem segundo checkpoint ou store. Regressões slow-page (135s) e rescan em SQLite/PostgreSQL escritas. Não provar incremental/ordenação externa ou cotas distribuídas. Nova CI integral necessária; manter ERP-09 IN_PROGRESS e ERP-10 bloqueada, contadores e XLSX certificado preservados.

> **Decisão vigente do proprietário — 13/12/2026: auditoria independente global ao final da construção interna integral da V1, pelo Claude Code.** [Registro](https://github.com/faabio3131/nf-core-v001/issues/620#issuecomment-7675699372). A auditoria independente de encerramento da V1 é obrigatória antes da aprovação comercial final (Go/No-Go), não um gate independente repetido a cada PR, ERP ou T. Por bloco permanecem obrigatórios: DoD, revisão técnica de engenharia do diff/contratos/segurança, testes focais/integrados/adversariais e E2E aplicável, CI integral e governança no HEAD exato, T2 efetiva, autorização específica de merge, conferência da árvore, CI pós-merge e reconciliação documental. Corrigir todos os bloqueadores internos conhecidos antes de avançar; rastrear riscos e achados anteriores sem apagá-los ou declarar parecer inexistente aprovado. Na etapa final, auditoria adversarial independente de toda a V1 integrada, incluindo regressão e revisão dos achados acumulados, remediação integral e revalidação das correções; nenhum Go/No-Go positivo com bloqueadores abertos. Esta decisão não adia teste, revisão técnica, evidência fiscal/contábil, controle de segurança, homologação externa nem autorização humana exigíveis. Não confundir auditoria de software com prova independente de identidade, validação normativa, curadoria fiscal ou auditoria de dados. Os registros anteriores de Gemini/EGM por PR permanecem históricos, e sua exigência processual de auditoria de software por bloco fica superada somente quanto à periodicidade. Não altera travas, IDs, ordem de entregas, código, testes, produção ou permissões.

> **HISTÓRICO — 12/12/2026 — ERP-08 DONE_CERTIFIED_INTERNAL; ERP-09 em execução.** PR #681 MERGED na main `7ea8634a7e2447dd15fe035fa5a19fa4b57714d2`, HEAD autorizado `beadbac4b13860fcf904f428eb12ab0717096bbe`, árvore idêntica `69aebd948425434977b1231cd7a96f903b6a405e`. CI pré #3997, gov #3401, T2 efetiva #1853, [CI pós-merge #3998](https://github.com/faabio3131/nf-core-v001/actions/runs/48997639584) e gov #3402 SUCCESS. 8.479 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS = 8.642 PASS; Mypy 529; segurança, containers e restore PASS. Master 30/51 (58,82%), ERP 8/18 (44,44%), Central 22/22, externas 0/6. Master certificado `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-12-12_ERP08_CERTIFICADA.xlsx`, SHA-256 `63d8760f82988ff5c4642c446c4705d6ccc93eeb692a6f3bbba711041564708a`, 45.734 bytes, biblioteca `libfile_49ebed9386d88191b28194369887b5c7`; 7 abas/277 fórmulas preservadas, validação estrutural, não visual. [Checkpoint de certificação](https://github.com/faabio3131/nf-core-v001/issues/620#issuecomment-7657271807) e [Master](https://github.com/faabio3131/nf-core-v001/issues/620#issuecomment-7657306089). ERP-09 autorizada e única frente ativa na branch `feat/nfcore-erp09-olist-v3-universal`: extrato oficial revisado Olist v3 pinado localmente (não OpenAPI bruto), cliente read-only TLS e OAuth wire, projeção ERP-02, registry/ingress sandbox ERP-03/06 e testes escritos. Candidata parcial, IN_PROGRESS; identidade externa conta/filial e persistência/renovação de tokens pendentes; polling/recovery interno e autoridade de consentimento/state escritos, nenhuma ativação real. Preservar OLIST-G01–G15, 51 internas/18 ERP/59 IDs, ERP-16 antes ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. ERP-10 bloqueada; production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada. PR #682: CI #4000 falhou somente no Mypy (tipo do parceiro); Ruff, governança #3404 e Draft #1856 PASS. Correção de tipagem, status comercial/origem explícitos, proteção de timeout OAuth e clock, autoridade interna persistida via binding/configuration receipts/CAS/RBAC/CSRF/MFA/audit e state OAuth de uso único escritos. Testes SQLite/PostgreSQL adicionados; nova CI obrigatória. Sem token store, OAuth live, webhook, escrita XML ou homologação real. Revisão da composição: criação reserva a chave canônica antes de lock histórico; autoridade persistida usa a mesma UoW de ingresso/revisão para evitar transação SQLite aninhada e serializar consentimento por revisão; teste integrado escrito em ambos bancos. CI #4002 SUCCESS em 12/12/2026 19h54 BRT, HEAD 90c0fc1c, árvore 1e2e9541 idêntica ao checkout d43ba182; 8.522 Python/PG PASS, 128 Playwright, 32 frontend, 3 SDK TS = 8.685 PASS/1 skip preexistente, Mypy 534, gov #3406 e Draft #1859 SUCCESS. Nova fatia: ciclo OAuth interno, vault AES-GCM versionado reaproveitado, lease/CAS de recibos sem tokens, verificação independente de identidade/permissões e pausa/revisão fail-closed; testes escritos SQLite/PostgreSQL, nova CI necessária. Sem prova do fornecedor real, sem composição produtiva.

> **HISTÓRICO — 12/12/2026 — ERP-07 DONE_CERTIFIED_INTERNAL; ERP-08 em execução.** #680 MERGED na main `989da84ba58ee7244609a9ddff971efea29d6660`, candidata `a03a5b31ec272202e0b07fcea153765c6b180a12`, identidade de conteúdo confirmada. CI pré-merge #3990, gov #3394, T2 efetiva #1842, [CI pós-merge #3991](https://github.com/faabio3131/nf-core-v001/actions/runs/48920870403) e gov #3395 SUCCESS. 8.455 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS (8.618 PASS), Mypy 528, 48 passos PASS/1 skip RFB cache HIT; auditorias de dependências verdes. Master 29/51 (56,86%), ERP 7/18, Central 22/22, externas 0/6. ERP-08 autorizada e única frente ativa na branch `feat/nfcore-erp08-bling-universal`: fatia nativa inicial, manifesto Bling v3 pinado e registry fechado, projeção da instalação canônica, gates de webhook/worker/OAuth ativo, provas SQLite/PostgreSQL escritas. CI inicial #3992 FAILURE em `057c1b1a7f800ebf1b912ca22a72222bac052e0d`: 8.462 Python PASS, 1 FAIL (ADR-UIR-001 por comparação literal de namespace no novo adaptador), 1 skip preexistente; Ruff/Mypy PASS. Correção na candidata: derivar namespace do binding canônico da instalação, preservar resolução exata/revisão e adicionar regressão de binding ausente/divergente; baseline e gates intactos. CI #3993, gov #3397 e completude Draft #1844 SUCCESS em `3e52a20866dc786ae81e7b9dd9858c4a76c0b815` (8.463 Python PASS/1 skip, 128 Playwright, Mypy 529). Nova fatia candidata: bootstrap OAuth e revalidação da instalação/revisão na recuperação, S2S de resultado ligado ao modo multi-instalação pela rota existente; testes escritos, nova CI exigida. Terceira fatia: state OAuth vinculado à revisão, CAS de refresh/revogação, revalidação do receipt de retorno, gates de manifesto no legacy, host S2S exato e fixture versionada; nova CI cumulativa e revisão de evidências necessárias. Não promover a certificação ou contadores. Auditoria completa de composições/ciclo/capacidades, T2, autorização e pós-merge pendentes. Pin OpenAPI histórico preservado; drift externo não comprovado nesta sessão. ERP-09 bloqueada. Master XLSX corrente (ERP-08 EM VALIDAÇÃO): `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-12-12_ERP08_EM_VALIDACAO.xlsx` SHA-256 `0b7158aa3ea7515f8e960f76b66b0a4965b71aa40d607c7a5d3234befbced89f`, 45.728 bytes, biblioteca `libfile_74737cab6b64819186b95ed6b4f97225`; referência à candidata técnica `483d5db0d5eb867b3e7d7f31ee4579e1a1856bf9` e CI #3995, sem promoção de estado. Base certificada anterior `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-12-12_ERP07_CERTIFICADA.xlsx` SHA-256 `b09831666e7532f7d631a18eaf69f3ed10a8276d2102dd347b7b16f6f9855730` preservada. 7 abas, 277 fórmulas preservadas, 0 violações de trava; auditoria estrutural, sem inspeção visual no Excel. [Checkpoint documental](https://github.com/faabio3131/nf-core-v001/issues/620#issuecomment-7652223915). Preservar OLIST-G01–G15, 51 internas, 18 ERP, 59 IDs históricos, ERP-16 antes ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. Production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada. Sem deploy. CI #3996 SUCCESS em `a89820ed4d924eba910bfd40045b3145885abc77` (8.473 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS = 8.636 PASS; 529 fontes Mypy; árvore testada idêntica à candidata; gov #3400 e completude Draft #1849 PASS). Auditoria do caminho multi-instalação identificou lacuna: a prova positiva antiga substitui scoped_factory e não verifica toda a composição; após GET, BlingProcessingHandler não revalidava antes de persistir snapshot ou despachar emissão. Correção mínima: revalidar binding existente após GET no intake e imediatamente antes do despacho fiscal; teste real da composição com OAuth/HMAC/Portal/RBAC/CSRF/outbox/GET/PATCH, transportes externos simulados e pausa durante GET de intake e de emissão, em SQLite/PostgreSQL. Nova CI e revisão obrigatórias; não promover T2 nem contadores.

> **HISTÓRICO — 11/12/2026 — ERP-06 DONE_CERTIFIED_INTERNAL; ERP-07 em execução.** #679 MERGED na main `5e830f0e1f8d26defd2782eee2982fa143fd5523`, candidata `62cabe0b8194a7faae1a452e3666f6ec9bd1efab`, identidade de conteúdo confirmada. CI pré-merge #3971, gov #3375, T2 efetiva #1821, [CI pós-merge #3972](https://github.com/faabio3131/nf-core-v001/actions/runs/48887774695) e gov #3376 SUCCESS. 8.440 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS (8.603 PASS), Mypy 525, 48 etapas PASS/1 skip RFB cache HIT. Master 28/51 (54,90%), ERP 6/18, Central 22/22, externas 0/6. ERP-07 autorizada e única frente ativa na branch `feat/nfcore-erp07-sdk-certification-sandbox`: SDK offline e CLI de candidatos declarativos, comparação de versões, template/fixture versionados, mapping ERP-05 pinado, transportes simulados de pull e mirror, provas escritas de onboarding/upgrade/credenciais ERP-04/HTTP/dedupe/worker/recuperação em SQLite/PostgreSQL e guia reproduzível. CANDIDATE_UNCERTIFIED: CI #3973 inicial passou Ruff/Mypy, governança #3377 e completude Draft #1822, cancelada durante ampliação; CI integral, revisão de evidências, T2 efetiva, autorização e pós-merge pendentes. ERP-08 bloqueada. Preservar OLIST-G01–G15, 51 internas, 18 ERP, 59 IDs históricos, ERP-16 antes ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. Production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada. Sem deploy.

> **HISTÓRICO — 11/12/2026 — ERP-05 DONE_CERTIFIED_INTERNAL; ERP-06 em execução.** Main `88332a233073fb1066c8419b4dfa7acd0268a97e`, #678 MERGED com identidade da candidata, CI pré-merge #3939/gov #3343, T2 efetiva #1785, [CI pós-merge #3940](https://github.com/faabio3131/nf-core-v001/actions/runs/48701316002)/gov #3344 SUCCESS. 8.389 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS (8.552 PASS), Mypy 519, auditorias de dependências verdes. Master 27/51 (52,94%), ERP 5/18, Central 22/22, externas 0/6. ERP-06 em candidata #679: ingresso HTTP autenticado opt-in, mapping ERP-05, dedupe e evidência histórica, páginas/checkpoint/pull, worker de revisão com retry/DLQ e espelho fiscal arquivado, capability outbound separada; testes SQLite/PostgreSQL/E2E escritos. Fundação CI #3941 SUCCESS (8.567 PASS); ampliação CI #3952 falhou no Ruff, correções publicadas, novo SHA ainda não certificado. CANDIDATE_UNCERTIFIED: verificar provas integrais e lacunas de composição das autoridades antes do fechamento; sem presumir compatibilidade real. Limites e gates conforme [handoff](NFCORE_ERP06_SYNC_INGRESS_HANDOFF.md). ERP-07 bloqueada. Preservar OLIST-G01–G15, 18 ERP, 51 internas, 59 IDs históricos, ERP-16 antes ERP-13, T23 após ERP-15 e N2 SALES. XLSX ERP05_CERTIFICADA atualizado: 27/51, ERP-06 EM EXECUÇÃO. Production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada. Sem deploy.

> **HISTÓRICO — ERP-04 DONE_CERTIFIED_INTERNAL; ERP-05 em candidata.** Main `0c2ef837e0a650344ba3a993e54ef52785a92d79`, #677 MERGED, conteúdo idêntico à candidata; CI pré-merge #3937, gov #3341, T2 #1779, [CI pós-merge #3938](https://github.com/faabio3131/nf-core-v001/actions/runs/48676367837) e gov #3342 SUCCESS. 8.307 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS (8.470 PASS), Mypy 518; 48 passos PASS/1 skip condicional RFB HIT. Master 26/51 (50,98%), ERP 4/18, Central 22/22, 0/6 externas. ERP-05 autorizada: mapping fechado v1, pin de bytes/manifesto/contrato/configuração e operação, transformação estrutural reversível, precisão, proveniência, revisão redigida de incompletos/drift, validação ERP-02 e autoridade ERP-03, sem inferência/cálculo fiscal. Testes escritos com dois ERPs sintéticos; execução local não comprovada. IMPLEMENTED_NOT_CERTIFIED até CI integral, governança, T2 efetiva, autorização específica e pós-merge. ERP-06 bloqueada. Preservar OLIST-G01–G15, 18 ERP, 51 internas, 59 IDs históricos, ERP-16 antes de ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. XLSX certificado ERP-04 26/51; não promover antes da certificação ERP-05. Production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada. Sem deploy.

> **HISTÓRICO — 10/12/2026 — ERP-03 DONE_CERTIFIED_INTERNAL; ERP-04 em candidata.** Main `0f4c23d63cccf94e2d87a299c7556631d32005c6`, árvore `fc0de6fbb9a060a396aa759257fb8c3a28de9b4b`; #676 MERGED por autorização expressa. CI #3935, gov #3339, T2 #1776 e [CI pós-merge #3936](https://github.com/faabio3131/nf-core-v001/actions/runs/48628888318)/gov #3340 SUCCESS. 8.238 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS (8.401 PASS), Mypy 517, 48 passos PASS/1 skip condicional, RFB HIT; auditorias base/extra verdes. Master 25/51 (49,02%), ERP 3/18, Central 22/22, 0/6 externas. ERP-04 autorizada e em candidata: ports OAuth2/JWT, API key/mTLS, grant de consentimento escopado, vault e secret bindings existentes (pin/revisão), egress governado, S2S, administração de rotação/revogação com sessão/RBAC/MFA/CSRF/CAS, testes sintéticos e persistência SQLite/PostgreSQL. Desativado por padrão, apenas sandbox test/dev e homologation; nenhum transporte real ou novo cadastro/autoridade. IMPLEMENTED_NOT_CERTIFIED até CI, T2, merge específico e pós-merge; ERP-05 bloqueada. Provedores concretos, credenciais, transporte e homologação externos depois conforme etapas; não presumir compatibilidade. Preservar OLIST-G01–G15, 18 ERP, 51 internas, 59 IDs históricos, ERP-16 antes de ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. Atualizar XLSX somente conforme evidência. Sem deploy.

> **HISTÓRICO — 10/12/2026 — ERP-02 DONE_CERTIFIED_INTERNAL; ERP-03 em candidata de implementação.** Main `592eae0967a410e418592d32c3691efda01a37cf`, árvore `8153668b63753733cf2c4f7675a5861e0fb18f86`, #675 MERGED por autorização expressa, CI pré-merge #3933/T2 #1773/gov #3337 e [CI pós-merge #3934](https://github.com/faabio3131/nf-core-v001/actions/runs/48532192666)/gov #3338 SUCCESS. 8.190 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS, 8.353 PASS, 47 passos PASS/1 skip condicional, Mypy 516 fontes, RFB HIT. Master 24/51 (47,06%), ERP 2/18, Central 22/22, 0/6 externas. ERP-01 #673 e complemento #674 certificados, OLIST-G01–G15 preservadas. ERP-03 autorizada: manifesto versionado, catálogo imutável por provider/product/version, resolução de instalação via port da autoridade canônica, runtime sintético declarativo (somente validação de fatos ERP-02, desativado por padrão e vedado em ambiente fiscal production), Bling referência pinada sem despacho; extra erp nas imagens API/Worker e auditoria adicional sem remover gate base. IMPLEMENTED_NOT_CERTIFIED: CI, T2, merge específico e pós-merge pendentes; ERP-04 bloqueada. Sem segundo cadastro de instalação, auth, banco, API de emissão, motor fiscal ou transportes. Dependências externas registradas para depois de toda construção, contratos por capacidade fail-closed, auditoria independente final. Preservar 18 ERP, 51 internas, 59 IDs históricos, ERP-16 antes de ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. XLSX 24/51, ERP-03 em execução, não promover antes de certificação. Sem deploy.

> **HISTÓRICO — 10/12/2026 — ERP-01 DONE_CERTIFIED_INTERNAL; complemento Olist #674 integrado e certificado; ERP-02 em candidata de implementação.** Main `ad0f3e1795d82595769dabb47f27a5f33011d028`, árvore `eacfb9f03f652e4d6afe0ab765db9c0312157c49`, #674 MERGED, [CI pós-merge #3930](https://github.com/faabio3131/nf-core-v001/actions/runs/48461373915) SUCCESS, gov #3334 SUCCESS (8.127 Python, 128 Playwright, 32 frontend, 3 SDK TS; 8.290 PASS/1 skip preexistente; 47 passos PASS/1 skip cache RFB HIT, Mypy 515 fontes). ERP-01 #673 certificada por CI #3928 e gov #3332, T22 #672 por CI #3926; Central 22/22, Master 23/51 (45,10%), ERP 1/18, 0/6 externas. #674 preserva OLIST-G01–G15 e não é entrega extra. ERP-02 autorizada: contrato facts v1, schemas fechados, validador executável, vínculo canônico, 14 fixtures e provas negativas de contrato; sem endpoints ou efeitos novos, sem duplicar Bridge v2.0.0 (/v1/). IMPLEMENTED_NOT_CERTIFIED: testes remotos, T2, autorização específica e pós-merge pendentes; ERP-03 bloqueada. As dependências de homologação, credenciais e conexões reais ficam registradas para após toda a construção; lacunas de contrato específicas continuam fail-closed. Preservar 18 ERP, 51 internas, 59 IDs históricos, ERP-16 antes de ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. XLSX referência do Dot de 10/12, ERP-01 entregue e ERP-02 em execução quando candidata publicada; não promover percentuais até certificação. Sem deploy, migrações, clientes ou efeitos fiscais.

> **HISTÓRICO — 09/12/2026 — T22 DONE_CERTIFIED_INTERNAL; ERP-01 em candidata de auditoria arquitetural.** Main `80156b3e7186ed0b2cc8ba6d426902ce0115272c`, árvore `fce4b904e187db5b2e1d029b975af689989bcd18`, #672 MERGED. [CI pós-merge #3926](https://github.com/faabio3131/nf-core-v001/actions/runs/48416230818) SUCCESS (8.127 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS; 47 etapas PASS/1 skip cache RFB HIT; Mypy 515 fontes), gov #3330 SUCCESS. Central T01–T22 22/22 no escopo interno; Master 22/51 (43,14%), não prontidão comercial. T22 comprovada por testes HTTP/PostgreSQL reais e Playwright com transporte simulado, não homologação externa. ERP-01 autorizada pelo proprietário: inventário CURRENT, ADR-ERP-001, fronteiras, matriz por produto/versão, threat model, critérios de escala propostos. Bridge contrato v2.0.0 em URL /v1/, v1 superseded; reutilizar control plane, packs, vault, Bling, UoW, inbox/outbox e Core; nenhuma duplicação. ERP-01 IMPLEMENTED_NOT_CERTIFIED (artefatos de design), CI/T2/merge específico/pós-merge pendentes; ERP-02 bloqueada. Preservar 18 entregas ERP, sequência ERP-16 antes de ERP-13, T23 após ERP-15, 59 IDs históricos, 51 internas, 6 externas, #613/#616/#593 e N2 SALES. XLSX: registrar T22 ENTREGUE com CI, ERP-01 EM EXECUÇÃO, sem antecipar certificação. Auditoria independente consolidada final. Sem deploy, alteração de código de produção, DDL, credenciais ou efeito fiscal real.

> **HISTÓRICO — 09/12/2026 — T21 DONE_CERTIFIED_INTERNAL; T22 em validação integrada por reaproveitamento.** Main `6b8d25fae49a7c052bb824f35ff7181cda3cc902`, árvore `6c488138756861bfe4e289d055d4aefd1da61a95`, #639 MERGED, [CI pós-merge #3923](https://github.com/faabio3131/nf-core-v001/actions/runs/48355080762) SUCCESS (8.127 Python, 1 skip, 128 Playwright, 32 frontend, 3 SDK; 47 etapas PASS/1 skip cache); governança #3327 SUCCESS. T16–T19 e #625-01..05 já integradas e certificadas; não reconstruir. T22 é validação dos seis blocos, não novo motor ou nova UI. Reutilizar os testes existentes e acrescentar somente provas das lacunas de composição HTTP/PostgreSQL. T22 IMPLEMENTED_NOT_CERTIFIED na candidata, CI própria, T2 efetiva, merge específico autorizado e pós-merge obrigatórios; ERP-01 bloqueada até esse fechamento. Master 21/51 calculado após T21, XLSX ainda sem sincronização neste commit; não alterar IDs, fórmulas, gates ou B13/B14 por inferência. #613/#616/#593 e N2 SALES preservadas. Sem alteração de código de produção, migrations, workflows, flags produtivas, deploy ou efeito fiscal real. Auditoria independente global ao final da V1. [Checkpoint e auditoria](https://github.com/faabio3131/nf-core-v001/issues/447#issuecomment-7560800899).

> **HISTÓRICO — 09/12/2026 — #641 DONE_CERTIFIED_INTERNAL; T21 única candidata ativa (#639).** Main `a25c87aa57d0f33d7c9bc9505db031d28123180f`, árvore `0d5bcb652fcec5b99be80895b6c0fa5be6b2c31e`, [CI pós-merge #3921](https://github.com/faabio3131/nf-core-v001/actions/runs/48333204014) SUCCESS (8.126 Python PASS/1 skip, 127 Playwright, 31 frontend, 3 SDK; 47 etapas aprovadas), governança #3325 SUCCESS. #664 consolidada, #653/#642 absorvidas; #641 encerrada no escopo reconciliado. SALES permanece NF-e/NFC-e conforme ADR-UIR-002, novo caso de serviço exige N2 própria. #625 CLOSED, B13 liberada para registro pelo proprietário; #639 atualizada sobre main certificada, histórico `673e81218ed1f9de1bca4440a133ca774447fb7b` preservado. Central única no Portal, recuperação em homologação interna, biblioteca T20 imutável com exclusão lógica, filtros de unidade/competência e APIs canônicas. Causa #3797: teste do assistente abrangia todo o sufixo do JS e confundia leitura de permissões da Central com autoridade enviada; delimitar assistente/renderizador, manter as asserções e guarda de markup, adicionar prova T21. [Handoff T21](NFCORE_T21_ECONOMY_PORTAL_HANDOFF.md). T21 IMPLEMENTED_NOT_CERTIFIED até CI própria, T2, autorização e pós-merge; T22 bloqueada. Master 20/51 neste checkpoint histórico da Central; XLSX não alterada. Uma frente ativa, auditoria independente final, produção `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada, sem deploy ou efeito fiscal. Os registros anteriores abaixo são históricos nos fatos superados.

> **HISTÓRICO — 09/12/2026 — #664 DONE_CERTIFIED_INTERNAL; #641 reconciliação final em candidata.** Main `2212f820b9f5b5247dff1fd846b2482a39391a65`, [CI pós-merge #3919](https://github.com/faabio3131/nf-core-v001/actions/runs/48293498531) SUCCESS (8.124 Python, 1 skip, 127 E2E, 31 frontend, 3 SDK), governança #3323 e Contabo #378 aprovadas. Consolidação documental encerrada; somente #641 e #639 abertas. Retomar a #641 na própria branch sobre esta base, preservar HEAD histórico e absorver seletivamente os 16 deltas: motor neutro #665–#669 e guardas #670/#671 já integrados; candidato remanescente de gateway classifica recusa certa de schema antes do A1/I/O e adiciona duas regressões duráveis. [Mapa integral e contrato de entrega](NFCORE_ATENDEVENDEIA_FISCAL_CLOSURE_HANDOFF.md) contém escopo, provas e pendências. CI do novo HEAD, T2, merge autorizado e pós-merge ainda obrigatórios. SALES continua NF-e/NFC-e conforme ADR-UIR-002; caso de serviço novo exige N2 declarativa, sem promover readiness. #639/T21 é a próxima frente após fechamento 1E; T22 permanece bloqueada pela T21. Production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` intacta; publicação anteriormente autorizada depende dos gates do host. Auditoria independente apenas ao final da V1. Snapshots abaixo históricos quanto aos fatos supervenientes; sem mudar percentuais, checkboxes, IDs, flags ou ordem canônica.

> **HISTÓRICO EXECUTIVO — 09/12/2026 — reconciliação única de PRs e documentação.** Main `aa852ea75df5a409f47fb5bb4f4b0c3dcaca29a1`: #671 integrada, árvore idêntica à candidata; [CI pós-merge #3917](https://github.com/faabio3131/nf-core-v001/actions/runs/48235278836) SUCCESS (8.124 Python, 1 skip, 127 Playwright, 31 frontend, 3 SDK TS), governança #3321 SUCCESS. As duas primeiras fatias de 1E (#670/#671) estão integradas e com CI pós-merge aprovada; o fechamento cumulativo 1E ainda depende da reconciliação da #641. Production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff`: promoção autorizada, ainda não executada, requer gates do host e publicação cumulativa. #625 encerrada, #638 certificada, T21 liberada desde 30/11, mas #639 ainda não integrada (CI frontend reprovada). Não promover percentuais nem checkboxes sem evidência. Fonte única da fila e dos deltas: [ledger de reconciliação CURRENT](audit/NFCORE_PR_RECONCILIATION_LEDGER_CURRENT.md) e [issue #447](https://github.com/faabio3131/nf-core-v001/issues/447). Os snapshots abaixo são históricos para os fatos substituídos por esta nota.

> **Disciplina de execução aprovada pelo proprietário:** uma frente interna ativa por vez; concluir bloco, testes integrais, governança, T2, autorização específica de merge, CI pós-merge e atualização de AGENTS/cronograma/ledger/handoff antes de iniciar outra. A #664 consolida a documentação das #653/#642 e o fechamento comprovado da #671; depois reconciliar #641 seletivamente (sem portar arquitetura antiga), então retomar #639/T21 e a ordem canônica subsequente. Curadoria externa #593 e publicação governada não autorizam atalhos nem bloqueiam a construção independente. Sem novas auditorias independentes por PR; auditoria adversarial global de toda a construção V1 pelo Claude Code, obrigatória antes do Go/No-Go comercial; decisão reafirmada em 13/12/2026. Não tratar CI verde como homologação ou aprovação comercial.

> **HISTÓRICO OPERACIONAL — 06/12/2026 13:35:05 BRT — #663 publicada; WEB_CERTIFICATION_PASS / OWNER_ACCEPTED; CRON_RELEASE_PASS.** Base de engenharia: main `6c054146875cfdc401026905396db87702970f91`; production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff`; árvore comum `ab9777cf6ed7f1acbea7f9cac6517facf6d92603`. [CI production #47659020906](https://github.com/faabio3131/nf-core-v001/actions/runs/47659020906) SUCCESS, 7.592 Python (1 skip preexistente), 31 frontend, 127 Playwright; [#654](https://github.com/faabio3131/nf-core-v001/issues/654#issuecomment-7459937406) 92/92 Web e aceite formal. Causa do preflight anterior: consulta Compose sem overlays/perfil/referência da identidade montada; configuração efetiva 3/3 hashes iguais, rollback 3/3, saúde 4/4, schema READ_ONLY CURRENT e checksum do dump 243 entradas PASS. Freeze retirado sob lock às 13:33:41 BRT. Ciclo natural 13:35 observado cron→sh→flock→deploy.sh, FETCH_HEAD atualizado, marker/HEAD e containers invariantes, log sem delta, smoke/HTTPS PASS; sem publicação, restart ou DDL. Consulta independente exit 0 confirmou cron ativo e freeze ausente. [Prova operacional #447](https://github.com/faabio3131/nf-core-v001/issues/447#issuecomment-7460862237); detalhes e limites no [handoff #654](NFCORE_654_WEB_CLOSURE_HANDOFF.md). Próximo bloco: **UIR-001 1C-2b-1**, somente admissão PREPARE/extension, packs, preflight, schema/queryCapabilities e testes, sem rota ou antecipação das fatias 2b-2..5; [ADR-UIR-002 #649](https://github.com/faabio3131/nf-core-v001/pull/649) N2 e pós-merge certificados. Preservar #639/#641/#642/#653, #661/#662, SISTEM, A1, fiscal v23, Cakto v3 e flags. Sem Etapa B/v24–26, emissão real ou deploy por este bloco; auditoria integral independente Claude Code ao final. Este CURRENT prevalece apenas na frente Web/operacional e não altera estados/IDs/ordem/percentuais/checkboxes das demais trilhas.

> **HISTÓRICO — 29/11/2026 — T20 DONE_CERTIFIED_INTERNAL; #625-01/02/03 certificadas; #625-04 em validação.** #632 pós-merge CI #46163053756/gov #46163053849 SUCCESS; #633 integrada em `863d9300c66e2610f08d5cb7d9fe84c2fc8744f4`, CI #46187557927 44/44 e gov #46187557905 6/6 SUCCESS. [PR #637](https://github.com/faabio3131/nf-core-v001/pull/637) Draft. R1 reprovou 2408aa6a; remediação P1/P2 em `23f925431c71d61b22e91afa440d5de82b2f8401` aprovada nas CI PR #46278775989 e push #46278769704 (44/44, 7434 Python, 30 frontend, 90 E2E, Mypy 494, um skip preexistente). R2 preparatória: 16/30 partes, 85/96 arquivos, 88/107 segmentos lidos integralmente sem truncamento; restante de logs/SBOM/referências pendente. R1-P3-01/02a/02b, metadata PEP 639 de P3-03 e testes de ausência de lote fechado por recibo/hash R2-P3-05 publicados em `dce1f456be7c5c9f33ac2c8a5e11e5f71572e8d3`; CI #46305016684 e #46305011768 em validação na consulta; esta revisão adiciona cobertura do leitor histórico, compatibilidade de prazo terminal e falha explícita se reaparecer aviso Pydantic tenant_id na concorrência. Causa do aviso intermitente ainda não certificada; não ocultar warnings nem presumir nova licença. R2-P2-DOC: HEAD/árvore desta revisão identificados por Git e registrados na PR/issue após o commit, sem SHA autorreferencial. XLSX de validação deve manter 20/51, B13=PENDENTE, B14 vazia e zero violações. Novo HEAD exige sua própria CI e revisão R2 final. UX/artefatos Push devem ter inventários e evidências originais separadas, sem ZIP entregue ao auditor. #625-05 e exclusão do dossiê dos agregados obrigatórias pré-T21; T2 efetiva, autorização específica, merge e pós-merge pendentes. [Issue #625](https://github.com/faabio3131/nf-core-v001/issues/625) fonte canônica do estado atual. Nenhuma dependência externa bloqueia construção; sem merge/deploy/efeito fiscal real.

> **HISTÓRICO — 29/11/2026 — T20 DONE_CERTIFIED_INTERNAL; #625-01/02/03 certificadas; #625-04 em validação.** #632 CI pós-merge #46163053756 e gov #46163053849 SUCCESS; #633 integrada em `863d9300c66e2610f08d5cb7d9fe84c2fc8744f4`, CI #46187557927 44/44 e gov #46187557905 6/6 SUCCESS. A [PR #637](https://github.com/faabio3131/nf-core-v001/pull/637) continua Draft. Candidata histórica `39be91b2c240b112b94bc682ab4065cea07e6230`: CI PR #46219949756 e push #46219945348 SUCCESS, 7.421 Python, 30 frontend, 90 Playwright, 1 skip preexistente. Regressões PG de partições incompatíveis ±1 publicadas em 789057dc; restauração parcial com proveniência por liquidação e múltiplos componentes em 8e4969e1; Mypy identificou colisão de variável em #46265800981, corrigida no código `4336881853ab011c11d7ae4d485af843c4e1e43e`. Nova CI desse código #46266056082 em execução na consulta, gov #46266056057 SUCCESS; não reutilizar CI histórica como certificação. Esta reconciliação documental cria um novo HEAD, sujeito à própria CI e revisão segregada. XLSX R2 versionado em Biblioteca /NFCore  Commercial Launch/NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-11-29_625_04_validacao_R2.xlsx; SHA-256 6d07d7ed8b33552b3f69708d98bd4a813fea2305ae0e7184228505c339d34a0c, 277 fórmulas e caches preservados, B13=PENDENTE, B14 vazia, 20/51 e zero violações. Este CURRENT prevalece sobre checkpoints datados anteriores. #625-04 exige CI final, revisão segregada, T2 efetiva, autorização específica, merge e pós-merge; #625-05 e exclusão do dossiê dos agregados obrigatórias pré-T21. Preparação técnica permitida sem integração fora de ordem. [Issue #625](https://github.com/faabio3131/nf-core-v001/issues/625) governa evidências atuais. Nenhuma dependência externa bloqueia construção interna; sem homologação, efeito fiscal real ou deploy.

> **HISTÓRICO — 28/11/2026 — T20 DONE_CERTIFIED_INTERNAL; #625-01/02 certificadas; #632 MERGED_PENDING_POST_MERGE_CERTIFICATION; #625-03 em validação.** T20 #628/#629 certificadas, #626 CLOSED. #625-01 #630 e #625-02 #631 tecnicamente certificadas; evidências completas no snapshot anterior e [issue #625](https://github.com/faabio3131/nf-core-v001/issues/625). Reconciliação [#632](https://github.com/faabio3131/nf-core-v001/pull/632) integrada por autorização expressa no HEAD `b9bba7486694584c81a36c9aa286298f5667dfad`, main `356fa7157b13491d5bf223ec0adecdeb8f2162f0`, árvore idêntica `3f671e58021f8fc90f243f23aff2b4e184df1eb4`, pré-merge CI #46094707374, gov #46094707417, T2 efetiva #46142710543 SUCCESS (44/44, 7.372 Python, 30 frontend, 90 Playwright). [CI pós-merge #46163053756](https://github.com/faabio3131/nf-core-v001/actions/runs/46163053756) e [gov #46163053849](https://github.com/faabio3131/nf-core-v001/actions/runs/46163053849) iniciadas; verificar conclusão real no GitHub antes de certificar. [#633](https://github.com/faabio3131/nf-core-v001/pull/633) Draft, #625-03 pré-CI #46096435573 SUCCESS no HEAD histórico `31fb598fa45721afab280e949d343a1db5626b37`, 44/44, 7.383 Python, 1 skip fora do escopo, 30 frontend, 90 Playwright, governança #46096435620 SUCCESS. Candidata atual incorpora a base documental e correção da memória de taxas: T17 quantiza, T18 conserva, T19 rejeita reserva incompatível, diagnóstico usa memória autenticada da valoração de origem e confere o valor original; ausência/inconsistência não vira zero. Não redistribuir centavos, não alterar histórico, não revalorar por mês corrente; revisão de replay histórico dependente da tabela e transições de revaloração em #625-04. Nova CI, revisão segregada, T2, autorização específica e pós-merge obrigatórios; conferir HEAD/base na issue. **ORDEM DO PROPRIETÁRIO (27/11): 100% da construção V1 sem dependência externa.** Nenhuma resposta, contador, autoridade fiscal, certificado, credencial, homologação ou serviço de terceiros pode bloquear desenvolvimento, integração, testes ou certificação interna. Implementar adaptadores reais e validar contratos versionados, fixtures, simuladores e cenários sintéticos, incluindo falhas e recuperação; não inventar contratos nem substituir implementação por mocks. Registrar validações externas como EXTERNAL_BLOCKED com escopo e responsável, apenas gates de operação real aplicáveis. Revisão técnica independente/segregada e qualidade internas não dispensadas; não depender exclusivamente de fornecedor externo de IA, reconciliar gates específicos formalmente, sem presumir aprovação. A diretriz prevalece sobre snapshots que exigiam decisão contábil/fiscal profissional antes de implementar #625-03/04. #625-04/05 internos pendentes; preservar benchmark/locks, política de saturação/estornos, escrita multi-tenant, limites menores T19, replays e regressões residuais #625-01; Node 20 e limitações documentais rastreados. Exclusão comprovada de `nfcore.accounting-dossier/v1` dos agregados antes de T21. #625 aberta; Master 20/51 (39,2%), 59 IDs históricos, 51 internos, 18 ERP, BLD-00–08, DoD v4.1, #613/#616/#593 preservados. XLSX `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-11-28_632_633.xlsx`, 44.994 bytes, SHA-256 `c9ec911864e942994e18288db64e73a813bda0dbd67a72edc593f15d54db1016`, Biblioteca `libfile_3c493fd03d708191bb63684075dec1bc`; cinco textos, 277 fórmulas/caches, estilos e B13=PENDENTE/B14 vazia preservados, áreas alteradas conferidas. T21/T22/ERP bloqueados pelos requisitos INTERNOS restantes, não por dependências externas. Sem deploy, homologação externa, reconhecimento ou efeito fiscal real. Os snapshots anteriores são históricos.

> **HISTÓRICO — 27/11/2026 — T20 DONE_CERTIFIED_INTERNAL; #625-01 e #625-02 tecnicamente certificadas.** T20 #628 e reconciliação #629 certificadas, #626 CLOSED. #625-01 [PR #630](https://github.com/faabio3131/nf-core-v001/pull/630) integrada em `7464b350c1cc6e7b9b69067d6ac5b076f392defe`, CI pós-merge #46021885188 e governança #46021885090 SUCCESS. #625-02 [PR #631](https://github.com/faabio3131/nf-core-v001/pull/631) MERGED em `98e10ed6158a4d8e2c5b61175c48171297b0ae84`, HEAD auditado/autorizado `f71d160803fa2a179a3cbc154532ea4f5d7d9969`, árvore idêntica `50a79e6ea775beccb4a9de75eb51342c33fd5f25`. Gemini R1 APROVADO PARA SOLICITAR MERGE (0 P0/P1/P2, 4 P3); auditoria com limitações de hashes brutos, leitura parcial de dependências/documentos e CI não reexecutada pelo auditor. CI pré-merge #46066797486, gov #46066797559, T2 efetiva #46092639017 SUCCESS; autorização expressa do proprietário. [CI pós-merge #46092670577](https://github.com/faabio3131/nf-core-v001/actions/runs/46092670577) e [governança #46092670576](https://github.com/faabio3131/nf-core-v001/actions/runs/46092670576) SUCCESS no SHA real, 44/44 etapas, 7.372 Python PASS, 1 skip fora T18/T19/T20 (`tests/runtime/test_p02_t02_fiscal_surfaces.py:389`), 30 frontend PASS, 90 Playwright PASS, zero falhas; Ruff, Mypy 492 fontes, PostgreSQL, segurança, containers e recuperação aprovados. CI concluída 22h36 BRT; aviso Node 20 não bloqueante. Pin oficial RFB V0073 preservado; hash do banco gerado neste run difere do anterior, verificação do manifesto gerado PASS, sem alegação de reprodutibilidade byte a byte. Reconciliação documental #625-01 integrada pela #631; este snapshot documental #625-02 tem seus próprios gates CI/T2/autorização/merge/pós-merge, não declarar integrado antecipadamente. [Issue #625](https://github.com/faabio3131/nf-core-v001/issues/625) é CURRENT mutável, conferir GitHub antes de retomar. #625-03/04 exigem decisão fiscal/contábil explícita (arredondamento/resíduo SELIC e revaloração mensal), sem implementação monetária antes da decisão. #625-05: benchmark/locks, política de capacidade/estornos na saturação, escrita simultânea multi-tenant, limites menores T19, replays redundantes, testes residuais órfão intercompetência/versão booleana; P3-04 limitações documentais/Node 20 rastreadas. Exclusão comprovada da oportunidade documental `nfcore.accounting-dossier/v1` dos agregados obrigatória pré-T21. #625 ABERTA, T21 bloqueada, T22/ERP (18 etapas), T23–T33 e H01–H06 preservam sequência. T01–T20 certificadas internamente, Master 20/51, 39,2%, não prontidão comercial. XLSX versionado `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-11-27_625_02.xlsx`, 44.979 bytes, SHA-256 `80a1cc9e4cb0bec03d18371adedc18c159eaa63f75ffa9a82826fb2897a1a83d`, Biblioteca `libfile_18e4be582abc8191ab72c5d969b0056c`, 4 células textuais, 277 fórmulas/caches, estilos e trava B13=PENDENTE/B14 vazia preservados. Preservar 59 IDs históricos, 51 internos, BLD-00–08, DoD Master v4.1, #613/#616/#593. Escopo sandbox opt-in; sem homologação externa, crédito reconhecido, produção, efeito fiscal real ou deploy. Snapshots datados anteriores são históricos.

> **HISTÓRICO — 27/11/2026 — T20 DONE_CERTIFIED_INTERNAL; #625-01 tecnicamente certificada.** T20 #628 integrada em `943ca9d90b44a57a7869942b9397f2b542e04cfd`, CI #45916210955 e governança #45916210883 SUCCESS; documentação #629 integrada em `e33d889f3a23daed24713339ed3daa6391ab6a12`, CI #45925035769 e governança #45925035720 SUCCESS; #626 CLOSED. #625-01 [PR #630](https://github.com/faabio3131/nf-core-v001/pull/630) MERGED em `7464b350c1cc6e7b9b69067d6ac5b076f392defe`, HEAD auditado `8589cb2811a12ba5421f7a9420e7beb83dd56679`, árvore idêntica `41fc7263a291e56522f540745dadb32448b68d8c`. [Gemini R2](https://drive.google.com/file/d/17OrFbniCNhqjLX-JjNsETCIl7IjDI6lf/view) aprovado para solicitar merge (0 P0/P1/P2, 3 P3 residuais), CI pré-merge #46010146476, gov #46010146496, T2 efetiva #46020660461 SUCCESS. [CI pós-merge #46021885188](https://github.com/faabio3131/nf-core-v001/actions/runs/46021885188) e [governança #46021885090](https://github.com/faabio3131/nf-core-v001/actions/runs/46021885090) SUCCESS no SHA integrado: 44/44 etapas, 7.342 Python PASS, 1 skip fora T19/T20 (`tests/runtime/test_p02_t02_fiscal_surfaces.py:389`), 30 frontend PASS, 90 Playwright PASS, zero falhas; Ruff, Mypy 492 fontes, PostgreSQL, segurança, containers e recuperação aprovados. CI concluída 27/11 às 12h21 BRT. Auditor não recalculou hashes nem executou CI independente; integridade/CI confirmadas pela engenharia, benchmark de concorrência ainda não realizado. Próximo trabalho #625-02 — capacidade prospectiva T18/T19, candidata em revisão, sem certificação. Atualização documental #625-01 nesta mesma PR candidata em commit separado; somente integrada após seus gates, sem nova autorização de merge presumida. [Issue #625](https://github.com/faabio3131/nf-core-v001/issues/625) é o CURRENT mutável, conferir GitHub antes de retomar. #625-03/04 exigem decisão fiscal/contábil explícita; #625-05 (contenção/benchmark e replays redundantes), regressões residuais intercompetência/versão booleana, Node 20 e exclusão da oportunidade documental `nfcore.accounting-dossier/v1` dos totais permanecem rastreados. T21 bloqueada até todos os cinco refinamentos certificados e exclusão comprovada; T22, ERP (18 etapas), T23–T33 e H01–H06 preservam sequência. T01–T20 certificadas internamente; Master 20/51, 39,2%, não prontidão comercial. XLSX versionado `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-11-27_625_01.xlsx`, 45.008 bytes, SHA-256 `7d5d2acab3c404a8cad4cf03f2e26f0abb5639804e2e9b11ee7114dfd9ab9cbb`, Biblioteca `libfile_c32ac8a48b3881918c4fc884068e8b72`: somente 4 textos atualizados, fórmulas, caches, estilos e trava B13=PENDENTE/B14 vazia preservados. Preservar 59 IDs históricos, 51 internos, BLD-00–08, DoD Master v4.1, #613/#616/#593. Escopo sandbox opt-in; sem homologação externa, crédito reconhecido, produção, efeito fiscal real ou deploy. Snapshots datados anteriores são históricos.

> **HISTÓRICO — 26/11/2026 — T20 DONE_CERTIFIED_INTERNAL (escopo interno/sandbox); fechamento documental em revisão na #629.** [PR #628](https://github.com/faabio3131/nf-core-v001/pull/628) MERGED em `943ca9d90b44a57a7869942b9397f2b542e04cfd`, HEAD auditado/autorizado `32e805f356d778bd41f59249daf46af627a39e38`, árvore idêntica `b9b98b769bb2d7c4c8e2811cfaa5d2810d7cbe14`. [Gemini R2](https://drive.google.com/file/d/1SNQGoDVU_55QVMYk-NGkwoAAtWmvYsSx/view) APROVADO PARA SOLICITAR MERGE (0 P0/P1/P2, 3 P3 novos não bloqueantes). CI pré-merge #45912018413, governança #45912018406 e T2 efetiva fora de Draft #45916142009 SUCCESS. [CI pós-merge #45916210955](https://github.com/faabio3131/nf-core-v001/actions/runs/45916210955) e [governança #45916210883](https://github.com/faabio3131/nf-core-v001/actions/runs/45916210883) SUCCESS no SHA real, evento push/main: 44/44 etapas, 7.277 Python PASS, 1 SKIP fora T20, 30 frontend PASS, 90 Playwright PASS, zero falhas; Ruff/Mypy (491 fontes), segurança, containers, SBOM, backup/restore e readiness aprovados. Skip `tests/runtime/test_p02_t02_fiscal_surfaces.py:389` (runtime production composition requires PostgreSQL); aviso Node 20 não bloqueante. CI concluída 21h42 BRT. T01–T20 tecnicamente certificadas no escopo implementado (20/51 entregas internas, 33 T + 18 ERP; não é prontidão comercial). A próxima tarefa é o gate interno obrigatório [#625](https://github.com/faabio3131/nf-core-v001/issues/625), cinco refinamentos T18/T19; executar após integração e CI própria desta reconciliação. T21 bloqueada até #625 resolvida e certificada; também provar exclusão da oportunidade documental `nfcore.accounting-dossier/v1` de totais econômicos. T22 bloqueada; ERP somente após T22, folha T23–T33 após ERP-15 e H01–H06 após fechamento interno. Preservar 59 IDs históricos, BLD-00–08, 18 etapas ERP, #613/#616, #593 e DoD literal Master v4.1. O snapshot XLSX versionado `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-11-26_T20.xlsx` foi salvo na Biblioteca do proprietário e reaberto para conferência: SHA-256 `302243d4d61a6f0f17e405070a77313175fc5873baf12c6a61d1cdefbdbf25b2`, 44.930 bytes; T20 ENTREGUE, T21 BLOQUEADA (#625), 20/51. Originais históricos preservados. A única sincronização residual desse snapshot é registrar o merge e a CI pós-merge da [PR documental #629](https://github.com/faabio3131/nf-core-v001/pull/629) quando efetivamente concluídos; o gate #625 permanece PENDENTE. [Issue #626](https://github.com/faabio3131/nf-core-v001/issues/626) preserva evidências e será encerrada somente após CI/governança pós-merge documental. Limites T20: apenas sandbox opt-in, sem assinatura automática, reconhecimento de crédito, homologação externa, efeito fiscal real ou validação visual Microsoft Excel; browser E2E usa transporte simulado e HTTP/PG reais são testados separadamente. Sem deploy ou alteração de produção. Os registros datados anteriores são históricos, não CURRENT.

> **CONTINUIDADE CENTRAL — histórico T19 (26/11/2026):** T19 #624 integrada em `75542dd18d7a1521a33017f80395e24285c39fe4` e certificada no escopo interno; [CI pós-merge #45746332104](https://github.com/faabio3131/nf-core-v001/actions/runs/45746332104) e governança #45746332101 SUCCESS. T20 #626 foi integrada e certificada no escopo interno pela PR #628; a próxima tarefa é #625 após fechamento documental. Consulte o [cronograma da Central](NFCORE_CENTRAL_ECONOMIA_FISCAL_EXECUTION_SCHEDULE.md), [handoff T19](NFCORE_T19_RECOVERY_LIFECYCLE_HANDOFF.md) e [handoff T20](NFCORE_T20_ACCOUNTING_DOSSIER_HANDOFF.md). #625 permanece gate interno obrigatório pré-T21; #613/#616 preservadas. Os checkpoints antigos abaixo não mudam esse CURRENT. Os 59 IDs/checkboxes, critérios do mestre, gates BUILD/produção e Master v4.1 permanecem inalterados.

> **Entrega incremental 19/11/2026 — REC-03:** verificação OCSP offline complementar à LCR, CertID exato, resposta GOOD válida, assinatura da AC emissora ou responder delegado com EKU e revogação verificadas, mount existente opt-in. Nenhum endpoint externo ativado; materiais oficiais/identidade, LTV e certificação permanecem abertos. Código/testes no mesmo commit sobre `8cc67ababe091db76cf85b04d9636995aebf0f62`, sem execução de testes, nova CI, PR ou deploy. Fonte: RFC 6960. Dossiê `docs/operations/NFCORE_NATIONAL_RECEIPT_TRUST_SIGNER_PINS.md`.

> **Entrega incremental 19/11/2026 — REC-03:** verificação criptográfica do DPS antes de POST, vínculo com fingerprint do A1 do Vault e verificação do arquivo histórico usando seu instante de observação somente para a assinatura DPS. Signatário oficial da NFS-e continua sujeito à confiança atual; não equivale a LTV/OCSP. Mudança e testes no mesmo commit desta nota sobre `22a0c7da9d2f8b334d61ed606882cbbd64e764a1`, testes não executados. Sem nova CI, PR, promoção ou deploy. Dossiê: `docs/operations/NFCORE_NATIONAL_DPS_DISPATCH_EVIDENCE.md`.

> **Entrega incremental 19/11/2026 — REC-04:** contrato de deduções ampliado às espécies NFSeMun, NFNFS, nDocFisc e nDoc do XSD de fevereiro e docFiscalOutro/docOutro do NT009, com identificação de fornecedor, escolha por perfil, fingerprint/archive e reserva por identidade e hash contra alias na mesma unidade/emitente. Código e testes no mesmo commit desta nota, sobre `04305538178a097fdccd56273201c5257b39aea8`; testes não executados por ordem de construção. Política revisada e legitimidade dos comprovantes originais continuam obrigatórias; não promover REC-04/SP22/MG20 ou homologação a DONE. Detalhes em `docs/operations/NFCORE_REVIEWED_DOCUMENTARY_DEDUCTIONS.md`. Próxima dependência: integridade criptográfica e legado, lacunas municipais e gates de aceitação. Sem nova CI, PR, deploy ou expansão.

> **HISTÓRICO (CURRENT da data registrada) complementar — 19/11/2026:** branch `work/nfcore-closeout-20261119`, HEAD de engenharia `2224b3d0d6fca49029afa4fd41b194f65ac6562a`. As dez entregas registradas por commit em [cronograma executivo REC](audit/NFCORE_RECONCILIATION_CLOSEOUT_SCHEDULE_2026-11-17.md), [pendências CURRENT](audit/NFCORE_PENDING_REGISTER_CURRENT_2026-11-17.md) e [ledger de PRs](audit/NFCORE_PR_RECONCILIATION_LEDGER_CURRENT.md) reconciliam os avanços fiscais/municipais/Web/IRON desde 17/11. Incluem deduções documentais, reserva durável de comprovantes, DPS histórico, correção GISS, PKI e composição de release. Seis PRs Draft; zero runs na branch consolidada. Sem novo teste executado, EGM, promoção main/production, deploy ou aceite fiscal. Preservados os 59 IDs e seus checkboxes, critérios, ordem e independência dos gates BUILD/produção. As notas anteriores são históricas; não reutilizar CI de outro SHA. Não considerar SP22/MG20 completos.

---

> **CONTINUIDADE HISTÓRICA — 17/11/2026:** os 59 IDs, sua ordem e respectivos estados de aceite permanecem governados neste ledger e no cronograma mestre; nenhum estado foi alterado. Para o fechamento da reconciliação fiscal/Web em novembro, consultar [cronograma complementar REC-20261117](audit/NFCORE_RECONCILIATION_CLOSEOUT_SCHEDULE_2026-11-17.md) e [registro único de pendências](audit/NFCORE_PENDING_REGISTER_CURRENT_2026-11-17.md). Esse anexo é mapa de execução e não cria tarefas numeradas paralelas aos 59 IDs, não transforma BUILD em homologação e não certifica produção. Conferir sempre HEAD/CI/ambiente antes de atualizar progresso.

# FM NFCORE V1 — LEDGER CANÔNICO DE EXECUÇÃO

> **HISTÓRICO — #625-05 (29/11/2026 BRT):** #625-04 certificada internamente após merge #637, main `5e91fea033adf0946e91a4ee5eb2e3aeda33a67d`, CI `46339462243` (44/44) e governança `46339462242`. #625-05 em implementação na PR #638 (Draft); #625 aberta, T21 bloqueada, Master 20/51. A decisão do proprietário transfere a auditoria independente abrangente com Claude Code para o fim da construção V1, antes do Go/No-Go comercial; referências históricas a Gemini por PR não são gates vigentes. Testes integrais, revisão de engenharia, governança, T2 efetiva, merge autorizado e CI pós-merge continuam obrigatórios. Ver [handoff #625-05](NFCORE_625_05_RECOVERY_SCALABILITY_HANDOFF.md) e issue #625. Não implica aprovação de produção ou homologação externa.

> **Decisão de escopo 25/11/2026 — issue #620:** [Trilha ERP (18 etapas, gate ERP-15)](NFCORE_V1_UNIVERSAL_ERP_INTEGRATION_EXECUTION_SCHEDULE.md) é parte obrigatória da construção V1; ERP (18 etapas, gate ERP-15) estão PROGRAMADAS / NÃO INICIADAS, com execução após T22 certificada e antes da folha T23–T33. As evidências e travas próprias estão no anexo, sem alterar os IDs/estados históricos deste ledger. Nenhuma homologação externa presumida, nenhuma conclusão, merge ou deploy implícito.

> Revisão v4.1 (25/11/2026, parecer técnico): 18 entregas ERP internas (ERP-12 substituída por ERP-12A/B/C; ERP-16 exportação contábil obrigatória). ERP-12 permanece agrupador histórico, não conta como tarefa adicional. Ordem: ERP-01–11 → ERP-12A → ERP-12B → ERP-12C → ERP-16 → ERP-13 → ERP-14 → ERP-15. Marketplace incorporado ao ERP-02. T01–T18 certificadas tecnicamente no escopo interno da Central; T18 #619 integrada em `e8ded78f3b3c5bd484b8d35b1904f0db7c61f317`, HEAD auditado `b2d682da66f62fcbe50c8b2465f1e5e1e8182c0a`, CI pós-merge #45696838699 SUCCESS (7.215 Python PASS, 1 skip, 87 E2E, 44/44 etapas) e governança #45696838637 SUCCESS. Atualização factual de 26/11/2026: #621 integrada e certificada; T19 #624 integrada em `75542dd18d7a1521a33017f80395e24285c39fe4`, árvore idêntica ao HEAD auditado `970701f600574a86e143ef01ebede8e7cc611488`, CI pós-merge #45746332104 e governança #45746332101 SUCCESS. T19 certificada no escopo interno; T20 #626 foi integrada e certificada no escopo interno pela PR #628; fechamento documental e #625 precedem T21. #625 permanece aberta como gate interno obrigatório pré-T21/Portal/produção; #613/#616 preservadas. Não rebaixar status certificados. T22 continua gate de início da implementação ERP; durante T18–T22 só preparação não invasiva (inventário documental, leitura de contratos, desenho de fixtures), sem iniciar tarefa formal, modificar branches concorrentes ou integrar código. Desde ERP-01–07, usar Bling como referência prática e testes de contrato desde o início; ERP-08 mantém seu gate formal após ERP-07. T23 exige T22 e ERP-15; H01 exige T33 e ERP-15. 51 entregas internas (33 T + 18 ERP) e 6 externas na planilha, sem renumerar os 59 IDs históricos de outro escopo mestre.

## HISTÓRICO — snapshot superior — mapa de aceite 59 IDs por dimensão (23/11/2026)

**Este registro não altera nenhuma das 59 caixas históricas nem o validador.** 32/59 constam marcadas com aceite histórico; 27/59 ainda sem aceite formal individual. Os **149 caminhos referenciados** nos 59 IDs estão na árvore da #592, o que prova existência de arquivos, **não implementação completa de uma tarefa**. `#45273717614` = SUCCESS somente no HEAD `c083595b`; a candidata final e eventual merge exigem gates próprios. `PRODUCTION_APPROVED=NO` em todos os 59 IDs (nenhum Go/No-Go). [Mapa Git/PRs](audit/NFCORE_7PRS_ZERO_LOSS_CANDIDATE_20261123.md) e [manifesto de arquivos](audit/NFCORE_7PRS_ZERO_LOSS_149_PATHS_20261123.json).

| ID | CODE_IMPLEMENTED | INTEGRATED | CERTIFIED_INTERNAL | BLOCKED_EXTERNAL | PRODUCTION_APPROVED |
|---|---|---|---|---|---|
| NFV1-P00-T01 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P00-T02 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P00-T03 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P01-T01 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P01-T02 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P01-T03 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P01-T04 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P02-T01 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P02-T02 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P02-T03 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P02-T04 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P02-T05 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P02-T06 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P02-T07 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P03-T01 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P03-T02 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P03-T03 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P03-T04 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P03-T05 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P04-T01 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P04-T02 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P04-T03 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P04-T04 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P06-T01 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P06-T02 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P06-T03 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P06-T04 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P09-T01 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P09-T02 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P09-T03 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P05-T01 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P05-T02 | CODE_IMPLEMENTED_HISTORIC | IN_MAIN_HISTORIC | CERTIFIED_INTERNAL_HISTORIC | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P05-T03 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P05-T04 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P05-T05 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P07-T01 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P07-T02 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P07-T03 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P07-T04 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P08-T01 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | EXTERNAL_PREREQUISITES | NO |
| NFV1-P08-T02 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | EXTERNAL_PREREQUISITES | NO |
| NFV1-P08-T03 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | EXTERNAL_PREREQUISITES | NO |
| NFV1-P08-T04 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | EXTERNAL_PREREQUISITES | NO |
| NFV1-P09-T04 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P09-T05 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P10-T01 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | EXTERNAL_PREREQUISITES | NO |
| NFV1-P10-T02 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | EXTERNAL_PREREQUISITES | NO |
| NFV1-P10-T03 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | EXTERNAL_PREREQUISITES | NO |
| NFV1-P10-T04 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | EXTERNAL_PREREQUISITES | NO |
| NFV1-P11-T01 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | EXTERNAL_PREREQUISITES | NO |
| NFV1-P11-T02 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | EXTERNAL_PREREQUISITES | NO |
| NFV1-P11-T03 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | EXTERNAL_PREREQUISITES | NO |
| NFV1-P11-T04 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | EXTERNAL_PREREQUISITES | NO |
| NFV1-P12-T01 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P12-T02 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P12-T03 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P12-T04 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |
| NFV1-P12-T05 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | EXTERNAL_PREREQUISITES | NO |
| NFV1-P12-T06 | CODE_PRESENT_PARTIAL_NOT_ACCEPTED | NOT_INTEGRATED_AS_COMPLETE_TASK | NOT_CERTIFIED_TASK_COMPLETE | NO_EXTERNAL_PRECONDITION_ASSUMED | NO |

**Interpretação obrigatória:** `IN_MAIN_HISTORIC` refere-se somente à **tarefa original** certificada na época; não certifica correções novas em branch, ambiente atual ou produto comercial. `CODE_PRESENT_PARTIAL_NOT_ACCEPTED` significa que há caminhos de código, mas os requisitos completos da tarefa não estão aceitos. `EXTERNAL_PREREQUISITES` não exime lacunas internas. As 59 tarefas não são a mesma numeração da Central de Economia T01–T22: não converter a CI da Economia em fechamento operacional P05–P12. T10 de Economia continua travada até merge autorizado na `main` e aceite T01–T09.


> Este arquivo registra **estado e prova** das tarefas definidas em `docs/NFCORE_V1_COMPLETION_MASTER_EXECUTION_SCHEDULE_2026-10-05.md`. Ele não redefine escopo. O cronograma continua sendo a autoridade de escopo, dependências, critérios e gates. O validador exige correspondência exata de IDs e ordem.

> **Trilha BUILD-ONLY aprovada em 18/10/2026:** para terminar construção e integração **antes** de homologação externa, usar o anexo `docs/NFCORE_V1_BUILD_INTEGRATION_EXECUTION_2026-10-18.md` e o ledger subordinado `docs/NFCORE_V1_BUILD_INTEGRATION_LEDGER.md`. Este ledger original **não é promovido por reflexo** de CI, PR de BUILD, backup/restore histórico ou teste sintético; seus 59 IDs e estados permanecem estáveis até satisfação independente dos próprios critérios. A autonomia de merge verde definida em `AGENTS.md` restringe-se à trilha BUILD-ONLY.


## Cabeçalho

- **Objetivo:** executar integralmente o cronograma mestre de conclusão do FM NFCORE V1 sem pular tarefas e sem marcar conclusão sem prova.
- **Dono / aprovador:** dono do projeto — padrão aprovado por instrução explícita em 2026-10-05.
- **Estado:** EM EXECUCAO
- **Fora de escopo:** alterar o conteúdo técnico das tarefas sem atualização prévia do cronograma; merge/deploy/produção não autorizados; criação de segunda autoridade.
- **Pode fazer sem perguntar:** auditoria read-only, implementação e testes estritamente dentro da tarefa ativa, criação de branch/PR Draft e atualização de evidência documental.
- **Deve parar e perguntar:** preço/produto, segurança nova, dado pessoal, gasto, conta real, secret/certificado real, outro repositório, mudança de visibilidade, merge quando não autorizado, deploy, migration produtiva, DNS, fiscal real/produção, operação irreversível.

## Reconciliação CURRENT auditada — 2026-10-17 (T01/T02 fechadas, T03 pendente)

- **GitHub:** PR #211 MERGED em `main=eef54e79310ef813a5ef62633f8dbbc5b0c68774`; CI #1012 SUCCESS e Governança #433 SUCCESS no SHA exato.
- **P05-T01/T02:** certificadas por migrations SQL, backup/restore históricos, rollback baseline e deployments de API/Worker/Portal no mesmo SHA. Checkpoint `docs/checkpoints/NFV1_P05_T01_T02_VERIFIED_CLOSEOUT_2026-10-17.md`. Sem repetir backups/migrations/deploy nesta reconciliação.
- **P05-T03/T04/T05:** não certificadas; liveness/readiness e 401 anônimo são evidências parciais, não smoke autenticado com login, recovery, onboarding, E2E Web nem ensaio de rollback. Testes externos e homologações ficam para fase final conforme proprietário, sem dispensar Go/No-Go.
- **PR #204:** guarda registros históricos pré-Cakto e requer reconciliação antes de eventual integração.
- **Próxima tarefa formal:** NFV1-P05-T03; evidências não são automaticamente transferidas às tarefas posteriores.

## Reconciliação CURRENT auditada — 2026-10-16 (não altera checkbox)

- **MAIN auditada:** `d46cc517ae8a3a201e3e915a6d4fe00dd178306d`; CI `#38836914869` SUCCESS; Governance `#38836914884` SUCCESS. **27/59 [x]**, 32 não concluídas. Este SHA é snapshot datado, deve ser revalidado em toda retomada.
- **P02-T07 permanece concluída internamente**, sem regressão comprovada; não reiniciar. **P09-T01 [ ] em execução** tem PRs #172 e #187 integradas, mas evidência de aceite/staging ainda não reconciliada. **P09-T02 [ ] pendente formalmente, IMPLEMENTED_NOT_CERTIFIED parcialmente** nas PRs integradas #193–#200. **#201 OPEN/DRAFT**, CI/Governança verdes na leitura, sem merge certificado. Não escrever novamente instrumentação existente.
- **P05 recuperação operacional de Worker/GSM CONCLUÍDA em 15/10**: JSON sealed reconfigurado, migration 17 e bindings GSM ativos, Worker 1/1 conectado, API/Portal/Postgres online e smoke HTTP do staging aprovado historicamente. **NÃO REPETIR** configuração, migration ou deploy sem regressão demonstrada. O [ ] formal P05-T01 reflete ausência de closeout de todos os critérios e E2E autenticado/paridade comercial-fiscal ainda não certificada, **não** Worker desconectado. Railway staging API/Portal/Worker em deployment SUCCESS no SHA `2f3689838cfbec1c6d2ffac614cb0eb364d91633`, anterior ao main. Réplica 1 e deploy SUCCESS não são prova de readiness/E2E, schema, GSM ou comercialização.
- **PRs legadas abertas:** #165, #182, #188 e #189; classificar por diff contra main antes de prosseguir. **Próxima ação de governança:** matriz de aceite por requisito e prova da P09-T01/T02 e blockers operacionais da P05, não antecipar [x].
- **Protocolo obrigatório dos agentes e evidência detalhada:** `docs/checkpoints/NFV1_CURRENT_RECONCILIATION_ANTI_REWORK_2026-10-16.md`. Atestação de CI somente por código local é insuficiente; consultar GitHub no SHA exato e Railway quando aplicável.

## Itens — ordem obrigatória, um por vez

CURRENT superior 2026-10-10: P06-T03 DONE_CERTIFIED interno após PR #157 MERGED, main `1f5ec590104c5819173196b7d6dc56e58a2f3a53`, CI main #744 (41/41) e Governance #165 SUCCESS; 26/59 tarefas concluídas. Primeira pendente NFV1-P06-T04. Fechamento documental em PR separada, não integra nem inicia T04. P6-T01-B02 externo, staging drift/Worker 0/1 (última leitura), PRODUCTION_APPROVED=NO; COMMERCIAL_LIVE=NO.

Antecipação P6 antes de P5 aprovada em 2026-10-09 (“Autorizado”), conforme checkpoint P05-T01. Mesmos59 IDs, índices renumerados,23 concluídos,zero checkbox promovida. Validador inalterado. Próxima tarefa depois de integrar/certificar o registro: NFV1-P06-T01. P05-T01 permanece bloqueada.

### 1. NFV1-P00-T01 — Reconciliar documentação CURRENT

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P00-T01 do cronograma mestre, sem ampliar escopo.
- **Depende de:** nada
- **Entregar:** tudo que o cronograma exige para NFV1-P00-T01, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P00-T01 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PR #101; CI #581; merge SHA 824842f2ed5586351a75cd57fc765c716899bb9e; Plan Governance #10.

### 2. NFV1-P00-T02 — Congelar matriz de capacidades

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P00-T02 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P00-T01 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P00-T02, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P00-T02 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PR #103; CI #586; merge SHA 09dd77798122202ba1b7e548818b879556bec0ae; Plan Governance #15.

### 3. NFV1-P00-T03 — Registrar staging drift

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P00-T03 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P00-T02 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P00-T03, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P00-T03 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** staging permanece em drift; isso foi registrado como blocker com ownership formal e não foi mascarado como resolvido.
- **Decisões do dono pendentes:** nenhuma para o fechamento do P0.
- **Prova:** PR #105; CI #597; merge SHA 3837d1e6b5a3c38e3aa2ceb032fb952fab700a4c; Plan Governance #26; staging drift register STG-B01..STG-B08.

### 4. NFV1-P01-T01 — Identificar composição canônica

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P01-T01 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P00-T03 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P01-T01, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P01-T01 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** T01 identificou e congelou a composição canônica, mas não implementou o composition root; `BridgeSecurityBoundary`, `BridgeRequestExecutor` e `PortalOperationExecutor` produtivos continuam pendentes para P01-T02. Provider transport real e ExternalSecretClient concreto permanecem fora de P1 e fail-closed.
- **Decisões do dono pendentes:** nenhuma para o fechamento da T01.
- **Prova:** PR #107; CI #603; merge SHA 4f896762674508498e3261aaf2d36480f284dfa2; Plan Governance #32; checkpoint `docs/checkpoints/NFV1_P01_T01_CLOSEOUT_2026-10-06.md`.

### 5. NFV1-P01-T02 — Implementar composition root

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P01-T02 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P01-T01 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P01-T02, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P01-T02 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** provider transport real, ExternalSecretClient concreto, credenciais S2S reais e produção fiscal permanecem ausentes e fail-closed; staging continua em drift conhecido e pertence às fases próprias.
- **Decisões do dono pendentes:** nenhuma para o fechamento da T02. T03 continua bloqueada até este closeout entrar em main.
- **Prova:** PR #109; CI #607; merge SHA a051af1b0b958e36669b3aea90c0430217b9b21f; Plan Governance #36; checkpoint `docs/checkpoints/NFV1_P01_T02_CLOSEOUT_2026-10-06.md`.

### 6. NFV1-P01-T03 — Certificar autoridade

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P01-T03 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P01-T02 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** certificar tenant spoofing, unit spoofing, cross-tenant, cross-unit, RBAC, sessão, S2S e idempotência no caminho fiscal composto.
- **Não fazer:** não antecipar T04; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar deploy, produção ou ação externa não autorizada.
- **Critério de aceite:** todas as autoridades permanecem server-side/fail-closed; escopo S2S exige binding durável exato; browser não define tenant/role/permission; mutações exigem e propagam idempotency key; nenhum gate transversal violado.
- **Verificação:** testes dirigidos de autoridade + suíte existente + `python3 scripts/check_nfcore_plan.py` certificados em PR e pós-merge.
- **Riscos / não confirmado:** provider transport real, secret backend real e produção fiscal permanecem fora do escopo; staging continua em drift conhecido. A T03 certifica autoridade interna, não homologação externa nem API fiscal completa.
- **Decisões do dono pendentes:** nenhuma para o fechamento da T03. T04 permanece bloqueada até este closeout entrar em main.
- **Prova:** PR #111; head certificado `41f8b92afbaae589b36f0a4f96322f8372776640`; merge SHA `400aef6c7ac8914c76bfa914ac4586dc77181daf`; Plan Governance #40 e pós-merge #41; CI #611 e pós-merge #612; checkpoint `docs/checkpoints/NFV1_P01_T03_CLOSEOUT_2026-10-06.md`.

### 7. NFV1-P01-T04 — Certificar API fiscal

- [x] **Estado:** concluído
- **Objetivo:** certificar emissão, consulta, cancelamento, inutilização, reconciliação, capabilities e archive reference sobre o runtime fiscal canônico, sem ampliar escopo.
- **Depende de:** NFV1-P01-T03 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** matriz integrada das sete rotas Bridge do launch-scope, status/operation IDs, idempotência, scope interno, fail-closed sem dependência e readiness sem overclaim.
- **Não fazer:** não antecipar P2/P6/P7; não criar provider/secret/signer paralelo; não usar synthetic/fake como prova de integração externa real; não executar deploy, homologação ou produção.
- **Critério de aceite:** sete operações canônicas atravessam um único path quando dependências são explicitamente injetadas em teste; ausência de dependência real retorna FISCAL_RUNTIME_NOT_READY; mutações exigem idempotência; perfil declara provider/secret/signer externo como não configurados; nenhum gate transversal violado.
- **Verificação:** testes T04 + contratos Bridge + suíte completa + `python3 scripts/check_nfcore_plan.py` certificados na PR e novamente pós-merge.
- **Riscos / não confirmado:** esta tarefa certifica a API e integração interna; não prova FiscalProviderTransport real, ExternalSecretClient real, signing operacional externo, homologação oficial, staging CURRENT ou produção.
- **Decisões do dono pendentes:** nenhuma para o fechamento da T04. P02-T01 permanece bloqueada até este closeout entrar em main.
- **Prova:** PR #113; head certificado `d4062ac5be070519e80ca35286b9f1892f800405`; merge SHA `b589f1170d002ca8d248ceb889385a8c32b989d3`; Plan Governance #44 e pós-merge #45; CI #615 e pós-merge #616; checkpoint `docs/checkpoints/NFV1_P01_T04_CLOSEOUT_2026-10-06.md`.

### 8. NFV1-P02-T01 — Matriz frontend x backend

- [x] **Estado:** concluído
- **Objetivo:** registrar authority, endpoint, projection, mutações, RBAC, tenant/unit, estados e audit trail de todas as superfícies P2 e da navegação CURRENT.
- **Depende de:** NFV1-P01-T04 concluído e certificado; closeout PR #114 mergeado; main de entrada `0e5be77267a800384d111c03e30705d95bdb0d28`, CI #618 e Plan Governance #47 SUCCESS.
- **Entregar:** matriz `docs/NFCORE_V1_P02_FRONTEND_BACKEND_MATRIX_2026-10-06.md`, cobertura 24 itens de navegação + inutilização, gaps P2-G01..G18 com ownership e checkpoint T01.
- **Não fazer:** não implementar T02 ou posteriores; não criar autoridade paralela; não transformar mocks em integração real; não fazer deploy ou operação externa.
- **Critério de aceite:** 15 superfícies launch-scope e todas as surfaces CURRENT cobertas nos oito eixos; disponibilidade e integração separadas; mutações/gates identificados; gaps atribuídos; CI/Plan Governance verdes; merge/main/closeout antes de concluir.
- **Verificação:** cobertura frontend × permissões × executor × matriz; secret scan; migration policy; `python3 scripts/check_nfcore_plan.py`; CI completa remota no exact HEAD e pós-merge.
- **Riscos / não confirmado:** 14 projeções genéricas não compostas; audit sem filtro de unidade; seleção unit_id não propagada; UI não filtra todos os papéis; E2E mock não prova runtime; gaps e tarefas donas constam na matriz. Staging em drift; produção não aprovada.
- **Decisões do dono pendentes:** nenhuma para T01; política nova de segurança/usuários e qualquer deploy/secret/fiscal real seguem gates humanos específicos.
- **Prova:** PR #115; HEAD `46b92811d52ab03864dd35377f3f918c31e5f83b`; merge SHA `d38226b66b4a56bbd507b4b74ed20f9d6b94e0fb`; CI #620 (PR) e CI #621 (main) SUCCESS; Plan Governance #49 (PR) e #50 (main) SUCCESS; checkpoint `docs/checkpoints/NFV1_P02_T01_CLOSEOUT_2026-10-06.md`.

### 9. NFV1-P02-T02 — Superfícies fiscais

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P02-T02 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P02-T01 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** cinco projeções fiscais duráveis no Portal existente, filtros de unidade/ambiente, metadados sanitizados, readiness governado/bloqueado, reserva com escopo canônico, migração aditiva 13, UI/paginação/retry e testes dirigidos + E2E HTTP durável.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P02-T02 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** testes tenant/unit/host/environment, auth/RBAC/CSRF, colisão/replay/legado, paginação/erro, readiness; Python/PostgreSQL, frontend/Playwright, migration/secret policy, containers/smokes/audits/SBOM/backup-restore; CI PR/main e `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** lifecycle legado sem escopo recuperável não pode ser exposto; readiness/handlers externos ausentes; staging em drift. Consultar checkpoint T02 para tratamento e ownership.
- **Decisões do dono pendentes:** nenhuma para T02; política de configuração/usuários será revisada nas tarefas donas; deploy/secret/fiscal real seguem gates humanos.
- **Prova:** PR #117 MERGED; HEAD `06def0c237dcbc0856441e88c811443e902b7c34`; merge/main `f5bfbbb91ac7766a31a144c3626376f50b15646a`; CI #626 (PR) e #627 (main) SUCCESS; Plan Governance #55 (PR) e #56 (main) SUCCESS; 1149 Python/PostgreSQL PASS/zero SKIP, 10 Playwright PASS; closeout `docs/checkpoints/NFV1_P02_T02_CLOSEOUT_2026-10-06.md`, certificação documental condicionada ao merge/gates deste registro.

### 10. NFV1-P02-T03 — Configuração do cliente

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P02-T03 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P02-T02 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** cinco vistas de configuração no Portal existente; leituras duráveis sanitizadas e mutações governadas. Configuração governada interna e política aprovada implementadas; certificação condicionada ao closeout/main verdes.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P02-T03 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** configuração interna certificada pela PR/main; gates deste closeout pendentes; resolução operacional de Vault/providers e tráfego real não confirmados (P6/P7/P10); staging drift (P4/P5/P9/P11).
- **Decisões do dono pendentes:** T03-B01 RESOLVIDO: POLICY_APPROVED_FOR_INTERNAL_IMPLEMENTATION pelo dono em 2026-10-06; implementar exatamente a política aprovada, sem operação externa. Registro de aprovação substitui a pendência histórica de aprovar/ajustar a política sensível de destinos/egress em `docs/NFV1_P02_T03_WEBHOOK_SECURITY_POLICY_PROPOSAL_2026-10-06.md` (APROVADA PARA IMPLEMENTAÇÃO INTERNA), antes de cadastrar/ativar webhooks pelo Portal. AGENTS.md e padrão mestre §6 exigem decisão; nenhuma aprovação implícita. T04 somente após este closeout integrar main com gates completos verdes; não iniciada nesta entrega.
- **Prova:** PR #121 MERGED; HEAD `2e7333f02d3673196d18c25702b1ab39fbfb5eb8`; merge/main `1e9c102ab250b822c89cfbb5c3d185ba3c62d9ea`, árvore idêntica à certificada; CI #647 (PR, run 37514869023) e #648 (main, run 37516153619) SUCCESS; Plan Governance #68 (PR, run 37514868987) e #69 (main, run 37516153800) SUCCESS; 1277 Python/PostgreSQL PASS/zero SKIP, 12 frontend PASS e 18 Playwright PASS nas duas CIs; closeout `docs/checkpoints/NFV1_P02_T03_CLOSEOUT_2026-10-06.md`, certificação documental condicionada ao merge/gates deste registro. Política POLICY_APPROVED_FOR_INTERNAL_IMPLEMENTATION e T03-B01 resolvido; sem operação externa. Parcela histórica de consulta #119/#120 preservada nos checkpoints.

### 11. NFV1-P02-T04 — Usuários e RBAC

- [x] **Estado:** concluído
- **Objetivo:** administrar usuários pelo HumanAccount/RBAC canônico, sem segunda autenticação ou autoridade paralela.
- **Depende de:** NFV1-P02-T03 DONE_CERTIFIED; main de entrada `d8d958a33a7a2364e005cb5742baecae9ed1e341`, CI #650 e Plan Governance #71 SUCCESS.
- **Entregar:** superfície `users`, criação/alteração governadas, OWNER/ADMIN via `user.manage`, testes de OPERATOR/AUDITOR/BILLING/platform_admin, escopo tenant/unit, revogação de sessões, audit e UI.
- **Não fazer:** não permitir tenant/browser definir autoridade; não conceder/mutar `platform_admin`; não criar papéis/RBAC/auth paralelos; não iniciar T05; não fazer deploy/operação externa.
- **Critério de aceite:** papéis existentes e platform_admin certificados; grants seguem exatamente a matriz de delegação aprovada e nunca excedem tenant/unit scope do ator; cross-tenant/unit falha fechado; mutações têm CSRF/idempotência/versão/audit; sessões são revogadas; frontend e CI verdes.
- **Verificação:** Ruff, Mypy, Pytest/PostgreSQL, frontend lint/typecheck/test/build, Playwright, security/migration/secret gates, containers/SBOM/backup-restore e `python scripts/check_nfcore_plan.py` na PR e no closeout/main.
- **Riscos / não confirmado:** staging permanece em drift e fora desta tarefa; integração operacional externa/produção não foi executada. CI main #652 da implementação ficou presa em infraestrutura no Install Chromium após gates anteriores verdes e não é usada como evidência final; este closeout exige sua própria PR/main integral verde.
- **Decisões do dono pendentes:** nenhuma. Política T04 aprovada explicitamente como conjunto em 2026-10-07: OWNER administra todos os papéis do próprio tenant; ADMIN somente OPERATOR/AUDITOR/BILLING; demais papéis não administram usuários; tenant/unit permanecem server-side; platform_admin não é concedível pelo tenant; mudanças de autoridade revogam sessões; último OWNER ativo é protegido; criação usa o fluxo canônico de ativação/reset sem senha/token expostos. A reconciliação pós-merge confirmou que a PR #123 corresponde exatamente a esta política.
- **Prova:** PR #123 MERGED; HEAD `14e27b269344b9bec549d13dd96434e8a41ad8aa`; merge/main `459f7d1d4fd54997345d9458e1b365d49a50e31d`; CI #651 (PR) SUCCESS; Plan Governance #72 (PR) e #73 (main) SUCCESS; checkpoint `docs/checkpoints/NFV1_P02_T04_USERS_RBAC_2026-10-07.md`; closeout `docs/checkpoints/NFV1_P02_T04_CLOSEOUT_2026-10-07.md`, certificação final condicionada ao merge/gates completos deste registro.

### 12. NFV1-P02-T05 — Billing/Planos/Uso

- [x] **Estado:** concluído
- **Objetivo:** expor Billing, Planos e Uso a partir das autoridades comerciais canônicas, mantendo provider/gateway externo como adapter.
- **Depende de:** NFV1-P02-T04 DONE_CERTIFIED; main de entrada `acc8510f3df11fb284386f951e427dffdeeef242`, CI #654 e Plan Governance #75 SUCCESS.
- **Entregar:** projeções read-only `billing`, `plans` e `usage` no Portal existente, compostas com subscription durável e catálogo de pricing publicado; RBAC `billing.read`; testes tenant/RBAC/PostgreSQL/frontend.
- **Não fazer:** não inventar preço/plano/promoção; não alterar billing status/entitlement/usage pelo Portal; não transformar provider externo em autoridade; não iniciar T06; não fazer deploy/operação externa.
- **Critério de aceite:** assinatura/uso/plano vêm do estado canônico persistido; ausência retorna vazio sem fabricar estado; OWNER/ADMIN/AUDITOR/BILLING têm leitura e OPERATOR falha fechado; tenant vem da sessão; referências externas/provider não vazam; CI integral verde.
- **Verificação:** Ruff, Mypy, Pytest/PostgreSQL, frontend lint/typecheck/test/build, Playwright, secret/migration/container/SBOM/backup-restore e `python scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preço/plano/provider reais continuam decisões/configurações externas; P3/P8 ainda precisam certificar aquisição/cobrança operacional; staging permanece em drift.
- **Decisões do dono pendentes:** nenhuma para esta implementação read-only. Qualquer preço/plano/promoção/provider real exige decisão humana própria e não será inferido.
- **Prova:** PR #125 MERGED; HEAD `d0a81ca9cf641295498b3ef92db256d4b3f417c0`; merge/main `7332943467dd876c6c72c163d73a9c3454e05828`; CI #655 (PR) e #656 (main) SUCCESS; Plan Governance #76 (PR) e #77 (main) SUCCESS; checkpoint `docs/checkpoints/NFV1_P02_T05_BILLING_PLANS_USAGE_2026-10-07.md`; closeout `docs/checkpoints/NFV1_P02_T05_CLOSEOUT_2026-10-07.md`.

### 13. NFV1-P02-T06 — Inutilização

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P02-T06 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P02-T05 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** jornada própria de Inutilização no Portal existente, validação do contrato canônico, estado sanitizado da outbox e controles de ingresso/retry; sem operação externa.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P02-T06 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** provider/handler/secret real e homologação permanecem P6/P7/P10; staging drift P4/P5/P9/P11; checkpoint docs/checkpoints/NFV1_P02_T06_INUTILIZATION_2026-10-08.md.
- **Decisões do dono pendentes:** nenhuma nova decisão: reutilizar papéis/permissões/contratos existentes; operação fiscal real/deploy seguem gates humanos.
- **Prova:** PR #127 MERGED; HEAD `c92bcf5fe56df09ffa3f5bfd7101c9d6f7489abb`; merge/main `e03201bc01bc1f6acbeca6c161d02ea157512d43`; CI #659 (PR, 37727606308) e #660 (main, 37728314258) SUCCESS; Plan Governance #80 (PR) e #81 (main) SUCCESS; 1359 Python/PostgreSQL, 14 frontend e 21 Playwright PASS/zero SKIP; closeout `docs/checkpoints/NFV1_P02_T06_CLOSEOUT_2026-10-08.md`. DONE_CERTIFIED condicionado ao merge e gates verdes deste closeout; T07 não iniciada.

### 14. NFV1-P02-T07 — Premium UX

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P02-T07 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P02-T06 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** UX/mobile/acessibilidade/bloqueios reais e suporte sanitizado no Portal existente (#129); recuperação fiscal durável após reload/crash conforme política T07-B01 aprovada (#131). Certificação interna condicionada à integração/gates deste closeout.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P02-T07 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** SQLite/PostgreSQL, sessão/CSRF/RBAC/isolamento, expiração/epoch/permissão, concorrência/abas, resposta perdida/rollback/persistência indisponível; frontend/Playwright/visual320/390/1280px; gates integrais PR/main e `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** sem confirmação fiscal/handler/provider/secret real (P6/P7/P10); support não certifica SLA/atendimento/health externo (P9/P12); staging drift STG-B01..B08 (P4/P5/P9/P11). Gate P2 interno, sem deploy/homologação externa. Closeout condicionado aos próprios gates verdes.
- **Decisões do dono pendentes:** nenhuma para T07: política T07-B01 aprovada integralmente, implementação/publicação e integração/validação pós-merge autorizadas em 2026-10-08. Deploy/produção não autorizados. Commits anteriores indisponíveis não usados como prova desta reconstrução.
- **Prova:** PR #131 MERGED; HEAD `7518662a188aba98c3d1b615ccb5ba3408286e41`; main `3d7b4698629c312cdb5ee6b04791bf57d05e2179`, árvore idêntica `2aed4cb93b4eeb6a6af770af14035671013e7d1d`; CI #676 (PR,37791568289)/#677 (main,37803776151) e Governance #97 (37791567996)/#98 (37803776193) SUCCESS. PR/main:1413 Python/PostgreSQL,14 frontend,28 Playwright PASS/zero SKIP/zero FAIL; capturas320/390/1280px PR/main inspecionadas, digests conferidos. Parcela #129/#130 preservada. Closeout `docs/checkpoints/NFV1_P02_T07_CLOSEOUT_2026-10-08.md`; DONE_CERTIFIED e gate P2 interno condicionados ao merge/gates completos deste registro.

### 15. NFV1-P03-T01 — First-party acquisition

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P03-T01 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P02-T07 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** composição existente da aquisição autenticada no runtime, bloqueio da oferta sem serviço/starter/security, provas de persistência e replay PostgreSQL, rate limit e activation readiness.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P03-T01 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** runtime HTTP/PostgreSQL, assinatura/rate limit/payload, falta de dependências, replay/restart, conflito/expiração, falha de escrita/perda de resposta, ausência de provisioning; CI integral PR/main e plan validator PASS.
- **Riscos / não confirmado:** checkout, assinatura e entrega sintéticos nos testes internos; integração operacional de provider/secret/delivery e staging não confirmada. T02..T05 não antecipadas; nenhum deploy ou cobrança real.
- **Decisões do dono pendentes:** nenhuma para T01; implementação/publicação e integração/validação pós-merge/fechamento autorizados em 2026-10-08. Sem deploy ou transação real.
- **Prova:** PR #133 MERGED; HEAD `0a1397328db3aa315433389c0aad858a2d097caa`; merge/main `e13dd86c1782f759f66d9369493735467496b8f7`, árvore idêntica `adafe68060a96de9950063f497a7d8b99d0e058c`; CI #681 (PR,37813395682)/#682 (main,37818624738) e Governance #102/#103 SUCCESS;1429 Python/PostgreSQL,14 frontend,28 Playwright PASS/zero FAIL/zero SKIP em PR/main;41/41 etapas PASS. Closeout `docs/checkpoints/NFV1_P03_T01_CLOSEOUT_2026-10-08.md`; certificação final condicionada à integração/gates deste registro.


### 16. NFV1-P03-T02 — Trial

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P03-T02 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P03-T01 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P03-T02, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P03-T02 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** assinatura/delivery sintéticos; não certifica provider, secrets ou e-mail operacional. Rate limit por processo; scheduler/lifecycle permanecem P4/T05. Staging atual não reconfirmado neste closeout; último checkpoint indica drift. Sem deploy, cobrança ou fiscal real.
- **Decisões do dono pendentes:** merge da PR #135 e validação da main autorizados em 2026-10-08. Publicação dos quatro documentos e abertura da PR documental autorizadas explicitamente em 2026-10-08; merge documental ainda requer autorização específica; nenhum deploy autorizado.
- **Prova:** PR #135 MERGED; HEAD `5ef259e380a1814c82f5067e1d3962f30922472b`; merge/main `129e4f69eb7917ccd8b282a86b711542223d4390`, árvore idêntica `076a16ebc721db00a980b1b5e55bbf56c8f191ff`. CI #685 (PR,37824212940)/#686 (main,37837760017), Governance #106/#107 SUCCESS;1453 Python/PostgreSQL,14 frontend,28 Playwright PASS/zero FAIL/zero SKIP;41/41 etapas main PASS. Closeout `docs/checkpoints/NFV1_P03_T02_CLOSEOUT_2026-10-08.md`; certificação documental condicionada à integração/gates deste registro.

### 17. NFV1-P03-T03 — Provider webhook runtime

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P03-T03 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P03-T02 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P03-T03, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P03-T03 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** Canal histórico Cakto reconciliado com pagamento central no Command; T03-B01 resolvido. Contrato/emissor real do Command e staging não confirmados. Receiver/inbox/fulfillment/activation certificados internamente; retry do emissor recupera pendências; worker contínuo P4, readiness T04 e lifecycle T05. Nenhum deploy.
- **Decisões do dono pendentes:** T03-B01 RESOLVIDO: política integral aprovada pelo dono em 2026-10-08 (POLICY_APPROVED_FOR_INTERNAL_IMPLEMENTATION), registrada em `docs/NFV1_P03_T03_COMMAND_POLICY_PROPOSAL_2026-10-08.md`. Merge da PR #137 e validação pós-merge da main autorizados explicitamente; deploy não autorizado. Integração documental ainda requer autorização específica.
- **Prova:** PR #137 MERGED; HEAD `1404cdc5f12525e15c5e887c0b8a4579e3e75793`; merge/main `bfb31e5f8d6924f4fff8f92c37c8e420b04c871f`, árvore idêntica `c683b03891a5d0421260e18d85234f0d33d2c711`. CI #692 (PR,37850360972)/Governance #113 SUCCESS;1504 Python/PostgreSQL,14 frontend,28 Playwright PASS/zero FAIL/zero SKIP. CI #693 (main,37857702520) e Governance #114/run37857702555 SUCCESS;41/41 etapas main PASS;1504 Python/PostgreSQL,14 frontend,28 Playwright PASS/zero FAIL/zero SKIP nas duas CIs. Checkpoint `docs/checkpoints/NFV1_P03_T03_IMPLEMENTATION_2026-10-08.md` atualizado como fechamento; certificação documental condicionada à integração/gates deste registro.


### 18. NFV1-P03-T04 — Purchase readiness

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P03-T04 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P03-T03 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P03-T04, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P03-T04 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** certificação interna integrada em main; Secret Manager/Command emissor/checkout/delivery reais não certificados (P6/P8). Limite por processo; timeout do adapter real P6/P9. Staging histórico/Worker0/1 reconfirmados somente leitura; drift P4/P5/P9/P11. Sem deploy. Continuidade T05 condicionada à integração/gates deste fechamento documental.
- **Decisões do dono pendentes:** T04-B01 RESOLVIDO: política integral POLICY_APPROVED_FOR_INTERNAL_IMPLEMENTATION e publicação dos três documentos/PR Draft aprovadas pelo dono em 2026-10-08. Merge #139 e validação pós-merge autorizados explicitamente (“Autorizo”). Merge do novo fechamento documental requer autorização específica; deploy/operação real não autorizados.
- **Prova:** PR #139 MERGED; HEAD `d1b43e3738b90338c2e7a2ede939cb0126fb6b71`; merge/main `4c179ad59e61b66eaca3235488705d0d33316412`, árvore idêntica `e371cbc2d81493d400626edb036ac883ce920702`. CI #698 (PR,37864396703)/#699 (main,37865625879), Governance #119 (37864396694)/#120 (37865625855) SUCCESS;41/41 etapas PR/main;1536 Python/PostgreSQL,14 frontend,28 Playwright PASS/zero FAIL/zero SKIP nas duas CIs.32 novos casos incluídos. Checkpoint final no documento existente `docs/NFV1_P03_T04_PURCHASE_READINESS_POLICY_PROPOSAL_2026-10-08.md`; certificação documental condicionada à integração/gates deste registro. T05 não iniciada.

### 19. NFV1-P03-T05 — Lifecycle comercial

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P03-T05 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P03-T04 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P03-T05, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P03-T05 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** certificação interna integrada em main; Secret Manager/Command emissor/checkout/delivery reais não certificados (P6/P8). Staging reconfirmado somente leitura: API/Portal/PostgreSQL1/1, Worker0/1; drift P4/P5/P9/P11. Sem deploy/migration produtiva. P4 somente após integração/gates deste fechamento documental.
- **Decisões do dono pendentes:** T05-B01 RESOLVIDO: política integral POLICY_APPROVED_FOR_INTERNAL_IMPLEMENTATION aprovada pelo dono (“Aprovo”) em 2026-10-08. Merge #141 e validação pós-merge autorizados explicitamente (“Aprovado”). Nova PR documental requer autorização específica de merge; deploy/operação real não autorizados.
- **Prova:** PR #141 MERGED; HEAD `32755fd1e3b7563561017c82cdb2f1871ccb7bca`; merge/main `b8b25fda37a6682bc57eb2349f132770e46b0362`, árvore PR/main idêntica `9f6eeed928faa5ab020570ce16491eecc0fc0d35`. CI #708 (PR,37872723397)/#709 (main,37875267814), Governance #129 (37872723403)/#130 (37875267800) SUCCESS;41/41 etapas PR/main;1571 Python/PostgreSQL,14 frontend,28 Playwright PASS/zero FAIL/zero SKIP nas duas CIs.35 novos casos incluídos. Checkpoint `docs/checkpoints/NFV1_P03_T05_IMPLEMENTATION_2026-10-08.md`; certificação documental condicionada à integração/gates deste registro.


### 20. NFV1-P04-T01 — Handler registry canônico

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P04-T01 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P03-T05 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P04-T01, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P04-T01 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** assinatura exige WebhookSecurity injetada por boundary governada; secret backend real P6 ainda não certificado. Sem handler/credencial não consumir jobs. Worker contínuo operacional/staging e matriz de recuperação pertencem T02/T03/T04/P5. Sem deploy.
- **Decisões do dono pendentes:** merge #143 autorizado explicitamente (“Autorizo integrar a PR #143”). Integração deste novo fechamento documental requer autorização específica; deploy/operação real não autorizados.
- **Prova:** PR #143 MERGED; HEAD `1d0dcc17b7d18016d5060ff2e3fd0c88aedd81b0`; main `d1007064c6997a0c303ae09e606e565e04ab1677`; árvore PR/main idêntica `dd82679dff6c59ee40dc14a96d6503ebc12122b2`. CI #713/run37879189354 (PR) e #714/run37880543365 (main), Governance #134/run37879189376 e #135/run37880543403 SUCCESS. PR/main:41/41 etapas,1587 Python/PostgreSQL,14 frontend,28 Playwright PASS,zero FAIL/zero SKIP;16 novos casos incluídos; warning TestClient existente. Registry imutável restrito a deliver_webhook, mesma outbox/UOW/handler/egress; isolamento/aprovação/revogação/assinatura e entrypoint PostgreSQL certificados internamente. Checkpoint `docs/checkpoints/NFV1_P04_T01_HANDLER_REGISTRY_2026-10-09.md`; fechamento documental condicionado à integração/gates deste registro. T02 permanece pendente até esse fechamento.

### 21. NFV1-P04-T02 — Outbox/inbox/background

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P04-T02 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P04-T01 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P04-T02, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P04-T02 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** transporte at-least-once; efeito único externo exige inbox/idempotência do destinatário, não certificado por harness sintético. Shutdown drena lote claimed; SIGTERM/container T04. Secret Manager P6/staging P5/P9/P11 pendentes; sem deploy.
- **Decisões do dono pendentes:** merge #145 autorizado explicitamente (“Autorizo integrar a PR #145”). Nova PR de fechamento documental requer merge específico; deploy/operação real não autorizados.
- **Prova:** PR #145 MERGED; HEAD `49201706c1b6ad80d128aaa788827b64ab1d63e7`; main `4e5657cfda9cd89d03fec1d3e2b1471f79b36b2b`; árvore PR/main idêntica `41f72f38660ac1c1d6611c7c99251d265deff0d3`. CI #717/run37883903575 (PR) e #718/run37885060792 (main), Governance #138/run37883903581 e #139/run37885060691 SUCCESS. PR/main:41/41 etapas;1605 Python/PostgreSQL,14 frontend,28 Playwright PASS,zero FAIL/zero SKIP;18 novos casos incluídos; um warning TestClient existente. Comparação atômica de status/attempt fecha disputa de claim/finalização; poll/retry/backoff/restart/terminal/replay/inbox/rollback/shutdown certificados internamente. Checkpoint `docs/checkpoints/NFV1_P04_T02_WORKER_RECOVERY_2026-10-09.md`; certificação documental condicionada à integração/gates deste registro. Próxima T03 não iniciada até esse fechamento.

### 22. NFV1-P04-T03 — Observabilidade do Worker

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P04-T03 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P04-T02 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P04-T03, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P04-T03 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** métricas internas process-local/agregadas; exporter/dashboard/alertas/tuning P9 não certificados. Readiness do poll não certifica assinatura/provider/produção. Staging Worker0/1; P5/P6/P9/P11 pendentes; SIGTERM/container T04. Sem deploy.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PR #147 MERGED; HEAD `86d144e02c29a7a7881dd1a1afeaaa57b36e08ed`; main `f844aae44bbcc2a240071b269293a1c59f867c36`; árvore PR/main idêntica `561003d239901a6fbae83daa9587c627f89b493e`. CI #721/run37916736004 (PR) e #722/run37918229115 (main), Governance #142/run37916736047 e #143/run37918229137 SUCCESS. PR/main:41/41 etapas;1637 Python/PostgreSQL,14 frontend,28 Playwright PASS,zero FAIL/zero SKIP;32 novos casos incluídos; um warning TestClient preexistente. Merge autorizado; health/backlog/resultados/falhas/retry/dead-letter na composição canônica, nove novos casos PostgreSQL reais e isolamento de telemetria certificados. Checkpoint `docs/checkpoints/NFV1_P04_T03_WORKER_OBSERVABILITY_2026-10-09.md`; fechamento documental aguarda gates/integração; T04 não iniciada. Sem deploy/exporter externo.

### 23. NFV1-P04-T04 — Container

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P04-T04 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P04-T03 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P04-T04, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P04-T04 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** prova interna de processo/container não certifica assinatura/secret backend real P6 nem staging P5/P9/P11; Worker0/1 histórico. CMD sem dependência permanece fail-closed. Grace real deve comportar lote/timeouts; at-least-once não promete deduplicação externa. Sem deploy.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PR #149 MERGED; HEAD `732265ed0e7bab21b48e735ea296a2e8a3af7576`; main `d9f4d1d8c7fd60f927b2f3d3ba8f421a72c9bf82`; árvore PR/main idêntica `d7cbdf8baf65013c4f8542ac390c9c581b01ef7b`. CI #725/run37935705861 (PR) e #726/run37938638870 (main), Governance #146/run37935705764 e #147/run37938638865 SUCCESS. PR/main:41/41 etapas;1666 Python/PostgreSQL,14 frontend,28 Playwright PASS,zero FAIL/zero SKIP;29 novos casos incluídos;um warning TestClient preexistente. Container real PID1/non-root/continuidade/HEALTHCHECK/SIGTERM exit0/drain10+pending3/restart13/13,um attempt/audit sem replay terminal PASS. Checkpoint `docs/checkpoints/NFV1_P04_T04_WORKER_CONTAINER_2026-10-09.md`; gate P4 interno e fechamento documental condicionados à integração/gates deste registro.23/59 concluídas;P5 não iniciada. Merge documental exige autorização específica.

### 24. NFV1-P06-T01 — Selecionar provider

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P06-T01 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P04-T04 concluído e certificado; infraestrutura staging existente e gates/autorização P6; antecipação aprovada pelo dono em 2026-10-09
- **Entregar:** comparação oficial IAM/rotação/disponibilidade/auditoria/custo/recovery, recomendação revisável e checkpoint T01; nenhuma implementação T02 ou provisionamento.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P06-T01 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** P6-T01-B01 resolvido por aprovação integral;P6-T01-B02 bootstrap/conta/região/orçamento/operação externos não confirmados;main CI certificada;fechamento documental condicionado aos próprios gates e integração. Provider real pertence T02..T04; sem deploy.
- **Decisões do dono pendentes:** P6-T01-B01 RESOLVIDO: seleção/política integral aprovadas pelo dono (“Autorizo”) em 2026-10-09, POLICY_APPROVED_FOR_INTERNAL_IMPLEMENTATION;merge #153 autorizado. Novo fechamento documental requer integração autorizada;conta/gasto/credencial/deploy externos não autorizados.
- **Prova:** PR #153 MERGED; HEAD `dec468e28fc7596d98f702224bb96e822ad5be1d`; main `0ad89d68ac7bb7975d8af1422ce07796eaf625ed`, árvore `b1e1ae3b692e2c325cdd9a2536ad84227ec5ee7e` idêntica. CI #735/run37958319939 e Governance #156/run37958319968 SUCCESS;41/41 etapas,1673 Python/PostgreSQL,14 frontend,28 Playwright PASS/zero FAIL/zero SKIP. Main CI #736/run37961104490/job113923850663 e Governance #157/run37961104464 SUCCESS;41/41 etapas,1673 Python/PostgreSQL,14 frontend,28 Playwright PASS/zero FAIL/zero SKIP;um warning TestClient preexistente. Backup/restore canônico PostgreSQL16 sintético e readiness PASS. Política aprovada e checkpoint `docs/checkpoints/NFV1_P06_T01_SELECTION_2026-10-09.md`; T01 DONE_CERTIFIED internamente, condicionada à integração/gates deste fechamento.24/59 concluídas;próxima P06-T02 não iniciada.

### 25. NFV1-P06-T02 — Implementar adapter de infraestrutura

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P06-T02 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P06-T01 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P06-T02, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P06-T02 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** adapter interno integrado e certificado; P6-T01-B02 conta/projeto/região/billing/budget/identidade/IAM/canal externos não confirmados. Composição Worker explicitamente limitada ao escopo fornecido; bootstrap Railway e registry dinâmico multitenant não declarados operacionais. Provider cloud real e gate P6 não certificados; sem deploy.
- **Decisões do dono pendentes:** nenhuma para T02 integrada; merge #155 autorizado especificamente pelo dono (“Autorizo”) em2026-10-09 às16:09 America/Sao_Paulo. Fechamento documental exige seus próprios gates e autorização de merge; deploy/operação externa não autorizados.
- **Prova:** PR #155 MERGED; HEAD `5eb98614f4dfdc092871bb6e06c1efef7825e6ba`; main `8ad5a20e8ec954ef91f5e2c8f77a17ad09e8e62b`; árvore idêntica `5531ec7f0d7da61c59f92117b08f56807fae8715`. CI #739/run37973027312/job113964215052 (PR), #740/run37978308311/job113982097370 (main), Governance #160/run37973027313 e #161/run37978308448 SUCCESS. PR/main:41/41 etapas;1741 Python/PostgreSQL,14 frontend,28 Playwright PASS/zero FAIL/zero SKIP;um warning TestClient preexistente. Backup/restore PostgreSQL16 sintético, checksum e readiness PASS. Checkpoint `docs/checkpoints/NFV1_P06_T02_GSM_ADAPTER_2026-10-09.md`. DONE_CERTIFIED interno; fechamento documental condicionado à integração/gates deste registro.25/59 concluídas após fechamento;próxima T03 não iniciada.


### 26. NFV1-P06-T03 — Certificar escopo

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P06-T03 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P06-T02 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** matriz de escopo nos resolvers GSM canônicos, SQLite/PostgreSQL, auditoria sanitizada e checkpoint P06-T03; sem operação cloud real.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P06-T03 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** 196 casos novos de escopo em SQLite/PostgreSQL, Ruff, Mypy strict, Python/frontend/Playwright, segurança/SBOM/containers/backup/restore/readiness, governança e `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** T03 certificada somente internamente. P6-T01-B02 permanece BLOCKED_EXTERNAL: conta/projeto/região/billing/budget/identidade/IAM/bootstrap/canal e acesso real ao GSM não comprovados; testes sintéticos não provam Google Cloud. Último staging read-only: API/Portal/PostgreSQL 1/1 e Worker 0/1, em drift; sem nova inspeção nesta revisão. Gate externo P6 NOT MET, PRODUCTION_APPROVED=NO, COMMERCIAL_LIVE=NO.
- **Decisões do dono pendentes:** execução interna e merge PR #157 autorizados em 2026-10-10; este fechamento documental, deploy, conta, IAM, credencial real, gasto e operação externa dependem de gates/autorização próprios.
- **Prova:** PR #157 MERGED; HEAD `36021c5a4aa43d60645084eaae5fd36e2c0954d0`; merge/main `1f5ec590104c5819173196b7d6dc56e58a2f3a53`; tree `6860ab7eb3145f461b62736c615b24b326e6950b`. CI PR #743/run38051172757 SUCCESS, pós-merge main CI #744/run38055767078 SUCCESS; Governance PR #164/run38051172760 e main #165/run38055767027 SUCCESS. Pós-merge 41/41 etapas, 1.937 Python/PostgreSQL, 14 frontend, 28 Playwright PASS, zero FAIL/zero SKIP; segurança, containers, SBOM, backup/restore e readiness PASS. Checkpoint `docs/checkpoints/NFV1_P06_T03_SCOPE_CERTIFICATION_2026-10-10.md`; 26/59 concluídas; próxima NFV1-P06-T04 ainda pendente. Sem deploy.

### 27. NFV1-P06-T04 — Rotação e falha

- [x] **Estado:** concluído
- **Objetivo:** certificar internamente o fail-closed e rotação segura dos bindings GSM canônicos existentes, sem ativar Google Cloud real.
- **Depende de:** NFV1-P06-T03 integrada e certificada internamente na main pela PR #158; CI #746 e Governance #167 SUCCESS.
- **Entregar:** testes para missing, revoked, expired, permission denied, backend unavailable e rotation; versão numérica pinada, revogação concorrente, replay antigo, CAS e auditoria metadata-only em SQLite/PostgreSQL; checkpoint T04.
- **Não fazer:** não antecipar P5; não criar segunda autoridade de segredo; não habilitar IAM, bootstrap nem Google Cloud real; não fazer deploy, migration de produção ou alterações de produção.
- **Critério de aceite:** os quatro tipos de segredo (signature/certificate/csc/credentials) negam falhas e versões antigas sem vazamento; rotação exige binding versionado/autorizado, leitura concorrente revogada falha fechado; PostgreSQL e CI completas zero FAIL/zero SKIP. Certificação apenas interna, não substitui gate externo.
- **Verificação:** `python3 scripts/check_nfcore_plan.py`, Ruff, Mypy, pytest SQLite/PostgreSQL, frontend, Playwright, Docker/containers, supply-chain/SBOM, backup/restore e readiness, com provas da CI PR e pós-merge.
- **Riscos / não confirmado:** P6-T01-B02 BLOCKED_EXTERNAL: conta/projeto/região/billing/budget/identidade/IAM/bootstrap/canal e acesso GSM cloud real não demonstrados. Payloads sintéticos não provam IAM ou produção. Último staging read-only em drift e Worker 0/1, não reinspecionado. Gate `EXTERNAL_SECRET_BACKEND_CERTIFIED=NOT MET`; `PRODUCTION_APPROVED=NO`; `COMMERCIAL_LIVE=NO`.
- **Decisões do dono pendentes:** execução T04 e merge PR #159 autorizados explicitamente em 2026-10-10. Integração do presente fechamento documental, deploy, conta, IAM, credenciais reais e gastos exigem autorizações específicas.
- **Prova:** PR #159 MERGED; head `0763dc97f6fe3053bf80f22d1eae27095a9d24a0`; merge/main `d2600c6a6604d9f3f8be3ea3642b78ebbf688832`; CI PR #747/run38063730623 e Governance #168/run38063730630 SUCCESS; CI #748/run38064965857 (main) e Governance #169/run38064965821 SUCCESS no merge SHA, 41/41 etapas, 2.022 Python/PostgreSQL PASS, 14 frontend PASS, 28 Playwright PASS, zero FAIL/zero SKIP, 1 warning TestClient. Segurança/secret scan, migrations, containers/SBOM, backup/restore/readiness PASS. Checkpoint `docs/checkpoints/NFV1_P06_T04_ROTATION_FAILURES_2026-10-10.md`. **T04 DONE_CERTIFIED_INTERNAL condicionado à integração do presente closeout documental; 27/59 concluídas após fechamento.** Próximo item NFV1-P05-T01 BLOCKED_EXTERNAL pela P6-T01-B02. Sem deploy.

### 28. NFV1-P09-T01 — Tracing

- [x] **Estado:** concluído
- **Implementação candidata 2026-10-12:** PR #172 DRAFT, branch `feat/nfv1-p09-t01-runtime-tracing`, base main `efefc121cd47453f27a6d8aecd6e2426aca8983a`, pós-merge anterior CI #802/Governance #223 SUCCESS. Reutiliza `runtime.observability.SafeTracer` e as composições existentes: traces HTTP/DB-readiness na API, DB outbox/dispatch/cycle no Worker e transporte webhook canônico. Testes novos de API, erros de sink, webhook e Worker SQLite/PostgreSQL. CI e Mypy/Ruff/pytest/gov da PR ainda pendentes; não usar esta nota como certificação. O tracing é process-local/injetável, sem exporter/dashboards em staging e sem PII, URL de destino, payload ou material de autenticação. `P05-T01` continua BLOCKED_EXTERNAL e 27/59 não muda.
- **Objetivo:** executar exatamente a tarefa NFV1-P09-T01 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P06-T04 DONE_CERTIFIED_INTERNAL e P1..P4 internos certificados; P05 não é predecessor desta parcela de construção interna
- **Entregar:** tudo que o cronograma exige para NFV1-P09-T01, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P09-T01 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** sem staging CURRENT, nenhum trace ou alerta operacional pode ser declarado ativo; evidência de integração interna/CI não substitui exporter/collector/ambiente real.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PR #206 MERGED, merge/main 904587334bdd830a41c260e0f545f3d6083e8bfc; CI pós-merge #38937043499 SUCCESS e Governança #38937043756 SUCCESS. PR #208 MERGED em 1edf0107f47c5ce0277ed1a65c5cbfa3e506af5f, quality PR CI #38950064903 SUCCESS, teste controlado external.webhook PASS; traces API/Worker reais no Railway staging SHA e4ffd584. Escopo exclusivamente interno; fiscal/provider externo não homologado.

### 29. NFV1-P09-T02 — Métricas

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P09-T02 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P09-T01 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P09-T02, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P09-T02 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** sem staging CURRENT, nenhum trace ou alerta operacional pode ser declarado ativo; evidência de integração interna/CI não substitui exporter/collector/ambiente real.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PR #207 MERGED em e4ffd584c4bc66632e80d1ab1448cdb67cd914ea, CI #38943329765 (pós-merge) SUCCESS, Governança SUCCESS; 31 testes dirigidos P09-T01/T02 PASS incluindo métricas HTTP, webhook, fulfillment, rejeição e reconciliação fiscal; Railway staging API/Worker no SHA exato. Escopo interno; outras famílias/providers requerem prova operacional futura.

### 30. NFV1-P09-T03 — Alerts

- [x] **Estado:** concluído
- **Objetivo:** executar exatamente a tarefa NFV1-P09-T03 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P09-T02 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P09-T03, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P09-T03 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** sem staging CURRENT, nenhum trace ou alerta operacional pode ser declarado ativo; evidência de integração interna/CI não substitui exporter/collector/ambiente real.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PR #209, CI #38966540954 SUCCESS no SHA ef3bda41070d6d3844e4c3b501d6da1fa9d92a37 (baseline); branch final incorpora worker GSM audit event, testes de falha controlada, isolamento de tenant e checkpoint docs/checkpoints/NFV1_P09_T03_INTERNAL_ALERTS_RECONCILIATION_2026-10-16.md. Fechamento proposto da CONSTRUÇÃO INTERNA, condicionado ao CI+Governança verdes do HEAD final e merge aprovado. Não certifica alertas externos ativos/produção nem homologação fiscal real; gates operacionais permanecem P05/P09-T04/T05.

### 31. NFV1-P05-T01 — Pré-deploy

- [x] **Estado:** concluído
- **RECONCILIAÇÃO 2026-10-16 (CURRENT):** Worker GSM/JSON sealed e migration 17 foram recuperados em staging; Railway confirma API/Portal/Worker/Postgres ONLINE 1/1, sem alertas. A antiga falha Worker 0/1 NÃO É BLOCKER ATUAL. Pré-deploy ainda carece de evidência contemporânea de SQL/migrations e demais critérios antes de fechar T01; não repetir passos resolvidos. Matriz detalhada: `docs/checkpoints/NFV1_P05_T01_T02_CLOSEOUT_RECONCILIATION_2026-10-16.md`. Estado [ ] preservado até prova integral.
- **Escopo superior 2026-10-13:** Retomada superior autorizada em 2026-10-13: PR #176 MERGED, main `59963946c876b5db1c89f3f7b3047e44c2a51d79`, Governance #254 SUCCESS; CI #833/run38324737715 SUCCESS,41/41 etapas,2208 Python/PostgreSQL PASS. Isolamento pré-claim existente deve ser preservado. Operador informa CLI Google autenticado, Secret Manager habilitado, segredo `nfcore-stg-pilot-webhook-signing` versão cloud 1 e grant secretAccessor restrito à SA Worker nesse segredo; não é prova de resolução runtime/envelope/binding. Escopo mínimo autorizado: fonte JSON sealed Railway carregada em memória no bootstrap existente, metadados de identidade/rotação reconciliados com IAM, procedimento único Windows sem exposição e configuração não secreta incompleta explicitamente bloqueada por IDs/binding/destino reais. Sem credencial criada, merge, mutation schema, migration ou deploy nesta candidata. Console e Commander não são dependências; operações Google autenticadas ficam no CLI do operador. Após GSM, preflight SQL somente leitura e integridade atual do backup existente; não repetir restore PG18 certificado. P05 permanece BLOCKED_EXTERNAL e 27/59.
- **CURRENT superior 2026-10-12, retomada após #175:** main `cb3c640e2ddc16e02aa491874140beedc113540e`; CI #831/run38313245111 e Governance #252/run38313245124 SUCCESS. Dono autorizou configurar/validar GSM, corrigir isolamento Worker e preflight somente leitura; schema/migrations/publicação exigem aprovação posterior. Railway API/Portal/Postgres 1/1 e Worker 0/1 reconfirmados; API sem preDeployCommand, Worker restart NEVER. Escopo interno congelado: seleção pré-claim na outbox existente por host/tenant/unidade/ambiente/operação; zero fila/schema novo. Provas requeridas SQLite/PostgreSQL de não alteração dos jobs estrangeiros e backlog isolado. Piloto isolado não prova registry dinâmico multitenant. GCP console retornou Site Unavailable; Desktop Commander informou cota mensal esgotada, impedindo acesso ao backup físico/SSH privado. Não aplicar migrations/deploy nem fechar T01 com esses blockers.
- **Prova real de backup/restore e schema (12/10/2026, candidata nesta PR):** arquivo lógico `*.dump.age` criptografado criado por operador, SHA256 `58ae2d97cc40f26c89900e7f349211f89770255f57427231d38ac5f8bafeded6`; restauração local PostgreSQL18 em isolamento com `PG_RESTORE_EXIT_CODE:0`, 34 tabelas, ambiente descartado. SQL Railway `fm_schema_migrations` 1..12; main exige 1..17; tabela `fm_cakto_schema_migrations` ausente. Verificador de backup lógico estritamente staging/opt-in proposto; custódia externa da chave e habilitação do Worker/GSM não comprovadas. Gate T01 permanece bloqueado; T02 e deploy/migrations não realizados. Checkpoint `docs/checkpoints/NFV1_P05_T01_LOGICAL_BACKUP_RESTORE_2026-10-12.md`.
- **Correção aprovada para implementação 2026-10-12 (PR #173 DRAFT):** registro do Worker **legado** 0/1 como rollback baseline degradado exclusivamente no projeto Railway FM NFCORE Staging, mediante opt-in explícito e evidência de deployment exato; API/Portal continuam saudáveis e Worker **novo** obrigatoriamente RUNNING. Rollback ao Worker antigo não recebe status saudável. Escopo limita driver/verificador/testes e checkpoint P05; CI da PR ainda pendente. Nenhuma variável Railway/deploy/backup/migration realizada. B01/B02/B04 e dependências reais seguem BLOCKED_EXTERNAL. 27/59 inalterado; T02 não autorizada. Evidência candidata: `docs/checkpoints/NFV1_P05_T01_PREDEPLOY_2026-10-09.md`.
- **Certificação adicional B05 (2026-10-11):** PR #169 MERGED, HEAD `8b87a45b0d44d5705a7f523d1688a713f0d6c451`, squash/main `b2dc1ac32a91b0104245b6a64d5d761f464e6417`; CI PR #797/run38186700669 e Governance #218/run38186700687 SUCCESS; pós-merge CI main #798/run38188298859 e Governance #219/run38188298903 SUCCESS (mesmo SHA). Driver Railway rejeita baseline ausente, parcial, duplicado ou SHA inválido antes de avançar; reparado teste de regressão #796 sem mascarar falha. Evidência: `docs/checkpoints/NFV1_P05_T01_PREDEPLOY_2026-10-09.md`. Apenas hardening interno, **não** comprova backup real, SQL/migrations PG18, GSM/IAM ou Worker operacional. B01/B02/B04 e contrato externo B05 permanecem; P05-T01 `[ ] bloqueado externo`, P05-T02 proibido, 27/59 inalterado. Dono priorizou concluir construção interna sem aprovar mudança automática de ordem, deploy ou serviço real.
- **Auditoria/patch de autoridade 2026-10-10 (candidato, branch `fix/nfv1-p05-t01-single-migration-authority`):** PR #162 está **MERGED** na main `0fdcce7de18a779ecf7a193fbd01b83d8087c5c5`, CI #762 + Governance #183 SUCCESS, mas Worker Railway 0/1 e API/Portal antigos. Identificadas migrations adicionais disparadas por `RuntimeApi` e Worker via `PostgresFiscalDatabase.initialize()` no startup, além de `preDeployCommand` da API e orquestrador externo. Identificada ainda aplicação implícita do schema comercial Cakto pelo `build_postgres_runtime_composition` quando checkout habilitado. A mesma candidata propõe checagem read-only Cakto v1/v2 e migração Cakto somente pelo orquestrador único. Correção interna em branch exige schema completo 1..17 por consulta read-only antes de iniciar API/Worker em staging/produção e recusa de `migration_guard --apply` dentro do serviço Railway; **CI/merge ainda pendentes neste registro**. Alteração externa da configuração API não realizada. Nome da variável ONESHOT presente mas valor desconhecido; Worker sem causa provada. Backup/restore reais PG18, GSM/IAM, Worker runtime e provider contract ainda B01/B02/B04/B05 **BLOCKED_EXTERNAL**. Checkpoint `docs/checkpoints/NFV1_P05_T01_RUNTIME_MIGRATION_AUTHORITY_2026-10-10.md`. Não conta nova tarefa nem muda 27/59.
- **FECHAMENTO CURRENT 2026-10-17:** pré-deploy certificado com `main=eef54e79310ef813a5ef62633f8dbbc5b0c68774`, CI #1012 e Governance #433 SUCCESS; schema fiscal 1..17 e Cakto 1..2 verificados no PostgreSQL staging; backup age 17/10 com checksum verificado e custódia externa da chave confirmada; restauração isolada PG18 documentada anteriormente; rollback baseline imutável dos três serviços capturado antes do deploy; scanner de segredos, política de migrations e saúde do PostgreSQL comprovados. Registros antigos deste item são históricos e superados quando contradizem CURRENT. Detalhes em `docs/checkpoints/NFV1_P05_T01_T02_VERIFIED_CLOSEOUT_2026-10-17.md`.
- **Objetivo:** executar exatamente a tarefa NFV1-P05-T01 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P06-T04 concluído e certificado, além de P1..P4; retomar após gate P6, conforme decisão aprovada em 2026-10-09
- **Entregar:** tudo que o cronograma exige para NFV1-P05-T01, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P05-T01 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Revalidação superior 2026-10-10 (somente leitura; não conclui):** main `088735ed2a34ed1f372e62e4208cad3389c48f1d`, CI #751/run38071518049 e Governance #172/run38071518015 SUCCESS. Railway FM NFCORE Staging projeto `b84b290d-f3b4-46a1-9023-0b761cb96b0d` ambiente `c9878b9b-62b2-4a97-b8ba-743c8a3e99ec` label `production`: API/Portal/Postgres 1/1, Worker 0/1 apesar de deployment SUCCESS/serviço Online; API+Portal versão antiga `f9b5b2c5...`, Worker `1c34ba00...`, Postgres imagem18. API preDeployCommand aplica migration; driver solicita backup sem recibo e aceita SUCCESS sem validar running/SHA. B01/B02/B04 externos e B05 interno/externo continuam críticos; execução de deploy/migration proibida. Checkpoint `docs/checkpoints/NFV1_P05_T01_READ_ONLY_STAGING_REVALIDATION_2026-10-10.md`. Sem backup/SQL/provider real certificados, sem valores de segredo consultados. Ledger **27/59 concluídas**, T01 `[ ] bloqueado externo`; próximo ainda T01.
- **Patch interno B05 2026-10-10 (candidato, SEM merge):** branch `fix/nfv1-p05-t01-railway-predeploy-failclosed`, PR #162 DRAFT. Driver passou a exigir proof de backup `COMPLETED` + ID/nome/expiração, SHA imutável e deployment novo com replicas RUNNING; baseline Worker0 falha fechado. Parser `scripts/deploy/railway_evidence.py` rejeita provider payload incerto. Regressões existentes ampliadas e novos cenários sintéticos. Checkpoint `docs/checkpoints/NFV1_P05_T01_RAILWAY_PREDEPLOY_FAILCLOSED_PATCH_2026-10-10.md`. **B05 implementação interna ainda sujeita CI/certificação**, B01/B02/B04/P6-T01-B02 e operação externa seguem BLOCKED_EXTERNAL; risco adicional API `preDeployCommand` de migrations não reconciliado. O contrato de backup Railway real ainda não teve sample validado; sintético não certifica backup real. T01 permanece `[ ] bloqueado externo`, **27/59 concluídas**, nenhuma configuração externa ou deploy autorizados.
- **Riscos / não confirmado:** T01-B01 backup concluído/recibo, B02 saúde SQL/migrations/compatibilidade, B04 assinatura/bootstrap reais ainda não confirmados, ordem P6 antes de P5 aprovada. B03 correções restore/checksum/SHA/baseline integradas na PR #151; B05 driver SUCCESS sem processo/SHA exato continua bloqueio interno antes de deploy. 23/59 concluídas; T02 não iniciada.
- **Decisões do dono pendentes:** ordem P6 antes de P5 e merge #151 aprovados em 2026-10-09 (“Autorizado”); resta aprovar canal operacional para prova backup/SQL, provider/IAM e composição de assinatura real. Deploy/credencial/produção não autorizados.
- **Prova:** PR #211 MERGED; CI #1012 SUCCESS; Governance #433 SUCCESS; main SHA eef54e79310ef813a5ef62633f8dbbc5b0c68774; SQL staging fiscal 1..17 e Cakto 1..2; backup SHA256 b0db53883d892018b60e5de10173756084e7ec13fd5e3ef0192ae6649a12859a; rollback baseline e evidência Issue #181 comment 6239191416; checkpoint docs/checkpoints/NFV1_P05_T01_T02_VERIFIED_CLOSEOUT_2026-10-17.md.

### 32. NFV1-P05-T02 — Deploy reconciliado

- [x] **Estado:** concluído
- **RECONCILIAÇÃO 2026-10-16 (EVIDÊNCIA T02):** o requisito de mesmo SHA foi COMPROVADO na Railway: API, Portal e Worker `2f3689838cfbec1c6d2ffac614cb0eb364d91633`, deployments SUCCESS e serviços ONLINE 1/1. NÃO REPETIR DEPLOY; T02 carece apenas de fechamento formal após T01 e governança do ledger, não de nova sincronização do Worker. Checkpoint `docs/checkpoints/NFV1_P05_T01_T02_CLOSEOUT_RECONCILIATION_2026-10-16.md`. Estado [ ] preservado pela dependência de T01 e precedência de P09 ainda não reconciliada.
- **FECHAMENTO CURRENT 2026-10-17:** deploy reconciliado CERTIFICADO em Railway FM NFCORE Staging (rótulo técnico do ambiente `production`), com API, Worker e Portal publicados no mesmo SHA imutável `eef54e79310ef813a5ef62633f8dbbc5b0c68774`, todos SUCCESS/ONLINE 1/1. Deployments API `f26d2a5e-700b-41bb-9d23-03b65d07d400`, Worker `cea783c9-b924-4565-8611-adc155f0764c`, Portal `dfd82c7e-a927-4c2f-a493-f6c51df1eb2f`. PostgreSQL e migrations preservados, sem alteração em segredos/volumes. Smoke básico não certifica T03; E2E e rollback não certificam T04/T05. Ver `docs/checkpoints/NFV1_P05_T01_T02_VERIFIED_CLOSEOUT_2026-10-17.md`.
- **Objetivo:** executar exatamente a tarefa NFV1-P05-T02 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P05-T01 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P05-T02, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P05-T02 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PR #211 MERGED; CI #1012 SUCCESS; Governance #433 SUCCESS; main SHA eef54e79310ef813a5ef62633f8dbbc5b0c68774; Railway deployments API f26d2a5e-700b-41bb-9d23-03b65d07d400, Worker cea783c9-b924-4565-8611-adc155f0764c, Portal dfd82c7e-a927-4c2f-a493-f6c51df1eb2f; todos SUCCESS ONLINE SHA idêntico; Issue #181 comment 6239191416; checkpoint docs/checkpoints/NFV1_P05_T01_T02_VERIFIED_CLOSEOUT_2026-10-17.md.

### 33. NFV1-P05-T03 — Smoke

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P05-T03 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P05-T02 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P05-T03, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P05-T03 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe B; bloco R2 (C1); fecha com: smoke da release atual com onboarding e Worker. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.
- **Prompt 2 (22/12/2026):** as 8 verificações do roteiro viraram `scripts/ci/release_smoke.py` (testes em `tests/ci/test_nfv1_p05_t03_release_smoke.py`). Ensaio local isolado com a pilha completa (API e Portal em TLS, Worker, PostgreSQL 16 com v27/v28 e FORCE RLS): **8/8 PASS**. Isto é prova interna; o ID continua pendente até a mesma execução no staging da release atual (R2/C1), que depende de deploy autorizado. Evidência: `docs/checkpoints/NFV1_PROMPT2_P05_T03_RTC_NFSE102_2026-12-22.md`.

### 34. NFV1-P05-T04 — E2E real

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P05-T04 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P05-T03 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P05-T04, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P05-T04 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe B; bloco R3 (C2) + H01; fecha com: fecha com a compra controlada e com a homologação. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 35. NFV1-P05-T05 — Rollback rehearsal

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P05-T05 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P05-T04 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P05-T05, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P05-T05 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe A; bloco R0; fecha com: registro do ensaio de rollback de 06/12 (#663, 3/3). Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 36. NFV1-P07-T01 — Definir launch matrix

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P07-T01 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P05-T05 concluído e certificado; P1/P6 e demais dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P07-T01, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P07-T01 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe B; bloco R0 (D2); fecha com: aprovação da matriz de lançamento. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 37. NFV1-P07-T02 — Adapter de transporte

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P07-T02 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P07-T01 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P07-T02, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P07-T02 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe B; bloco R1 (E2, condicional) + H01; fecha com: engenharia só para células sem transporte escolhidas. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 38. NFV1-P07-T03 — Signer/CSC/certificado

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P07-T03 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P07-T02 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P07-T03, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P07-T03 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe A; bloco R0 (D5); fecha com: política LTV aprovada. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 39. NFV1-P07-T04 — Contract tests

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P07-T04 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P07-T03 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P07-T04, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P07-T04 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe A; bloco R0; fecha com: registro dos testes de contrato existentes. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 40. NFV1-P08-T01 — Configurar provider aprovado

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P08-T01 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P07-T04 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P08-T01, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P08-T01 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe A; bloco R0; fecha com: registro do provedor Cakto ativo (decisão de 09/11). Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 41. NFV1-P08-T02 — Compra controlada

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P08-T02 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P08-T01 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P08-T02, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P08-T02 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe B; bloco R3 (C2); fecha com: compra real controlada com reembolso. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 42. NFV1-P08-T03 — Lifecycle

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P08-T03 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P08-T02 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P08-T03, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P08-T03 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe B; bloco R3 (C3); fecha com: eventos de ciclo de vida Cakto. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 43. NFV1-P08-T04 — Reconciliação

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P08-T04 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P08-T03 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P08-T04, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P08-T04 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe B; bloco R3 (C4); fecha com: conciliação contra a conta real. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 44. NFV1-P09-T04 — Backup/restore operacional

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P09-T04 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P09-T03 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P09-T04, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P09-T04 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe B; bloco R1 (E3) + R2 (C5); fecha com: correção de backup e prova de restauração. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 45. NFV1-P09-T05 — Runbooks

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P09-T05 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P09-T04 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P09-T05, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P09-T05 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe A; bloco R0 (D3); fecha com: índice de runbooks Contabo. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 46. NFV1-P10-T01 — Credenciais oficiais

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P10-T01 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P09-T05 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P10-T01, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P10-T01 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe D; bloco H01; fecha com: credenciais oficiais. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 47. NFV1-P10-T02 — Homologação oficial

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P10-T02 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P10-T01 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P10-T02, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P10-T02 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe D; bloco H01; fecha com: homologação oficial. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 48. NFV1-P10-T03 — Evidence ledger

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P10-T03 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P10-T02 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P10-T03, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P10-T03 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe D; bloco H01; fecha com: evidências oficiais por célula. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 49. NFV1-P10-T04 — Controlled pilot

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P10-T04 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P10-T03 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P10-T04, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P10-T04 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe D; bloco H05; fecha com: piloto controlado. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 50. NFV1-P11-T01 — Environment

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P11-T01 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P10-T04 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P11-T01, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P11-T01 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe A; bloco R0 (D4); fecha com: decisão de segredos sem GSM. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 51. NFV1-P11-T02 — DNS/TLS

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P11-T02 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P11-T01 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P11-T02, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P11-T02 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe A; bloco R0; fecha com: registro de DNS/TLS vigentes (health 4/4 em 06/12). Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 52. NFV1-P11-T03 — Observabilidade/backup

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P11-T03 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P11-T02 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P11-T03, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P11-T03 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe C; bloco R1 (E1); fecha com: monitor externo e alertas fora do servidor. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 53. NFV1-P11-T04 — Promotion readiness

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P11-T04 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P11-T03 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P11-T04, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P11-T04 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe A; bloco R0 (D4); fecha com: promoção pelo runbook P0. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 54. NFV1-P12-T01 — Certificar prontidão funcional

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P12-T01 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P11-T04 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P12-T01, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P12-T01 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe B; bloco R0 (D6-A) + H01; fecha com: matriz A; parte real em H01. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 55. NFV1-P12-T02 — Certificar paridade comercial

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P12-T02 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P12-T01 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P12-T02, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P12-T02 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe B; bloco R0 (D6-B) + R3; fecha com: matriz B; fecha com P08. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 56. NFV1-P12-T03 — Certificar prontidão técnica de produção

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P12-T03 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P12-T02 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P12-T03, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P12-T03 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe A; bloco R0 (D6-C); fecha com: matriz C. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 57. NFV1-P12-T04 — Certificar prontidão operacional

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P12-T04 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P12-T03 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P12-T04, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P12-T04 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe C; bloco R1 + R2 (D6-D); fecha com: fecha com P11-T03, P09-T04 e matriz D. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 58. NFV1-P12-T05 — Certificar prontidão comercial

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P12-T05 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P12-T04 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P12-T05, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P12-T05 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe D; bloco H05; fecha com: prontidão comercial com piloto. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

### 59. NFV1-P12-T06 — Go/No-Go humano e promoção controlada

- [ ] **Estado:** pendente
- **Objetivo:** executar exatamente a tarefa NFV1-P12-T06 do cronograma mestre, sem ampliar escopo.
- **Depende de:** NFV1-P12-T05 concluído e certificado; mais as dependências formais do cronograma
- **Entregar:** tudo que o cronograma exige para NFV1-P12-T06, mais os testes/evidências diretamente necessários.
- **Não fazer:** não antecipar tarefa posterior; não criar autoridade paralela; não mascarar falha; não usar mock/synthetic como prova de integração real; não executar ação humana/externa não autorizada.
- **Critério de aceite:** critérios específicos de NFV1-P12-T06 no cronograma satisfeitos e nenhum gate transversal violado.
- **Verificação:** executar os testes aplicáveis definidos no cronograma/PR e, obrigatoriamente, `python3 scripts/check_nfcore_plan.py`.
- **Riscos / não confirmado:** preencher na PR/checkpoint; ausência de prova permanece não confirmada.
- **Decisões do dono pendentes:** nenhuma no bootstrap; registrar aqui se surgir decisão que o executor não pode tomar.
- **Prova:** PENDENTE
- **Reconciliação R0 (17/12/2026, Master v4.2):** classe B; bloco R2 (C6); fecha com: Go/No-Go humano e promoção da main atual. Não marcar concluído fora da ordem do ledger. Evidências: `docs/checkpoints/NFV1_R0_MASTER_V4_2_RECONCILIATION_2026-12-17.md`.

## Relatório final

Ao concluir o plano, registrar: entregas por tarefa; PRs e commits de merge; CI da main; evidências de staging/produção; o que foi verificado e como; o que não foi confirmado; decisões humanas; blockers residuais; estado final do Go/No-Go.

## Regra de atualização

1. A tarefa ativa pode mudar de `pendente` para `em execução` quando o trabalho iniciar.
2. Somente depois de prova completa ela pode virar `[x] **Estado:** concluído`.
3. O campo **Prova** de tarefa concluída deve conter PR + CI + commit/SHA.
4. Nenhuma tarefa posterior pode ser concluída enquanto existir anterior não concluída.
5. Se o cronograma ganhar, remover ou reordenar um ID, este ledger deve ser atualizado na mesma mudança; caso contrário o CI falha.


## Reconciliação CURRENT — 2026-10-14/15 (em revisão, não certificação automática)

**Base GitHub conferida:** `main` no merge da PR #185, commit `22a1fbf10e6a90704dcc2d63975cb29ed1373b26`; PRs #176–#185 foram consultadas na retomada, PR #182 continua OPEN/DRAFT (UX da senha no portal). A PR #185 está MERGED. A divergência deste ledger em relação às operações posteriores não deve causar repetição das fases P00–P04 e P06 já marcadas concluídas.

**Estado real Railway, projeto FM NFCORE Staging:** ambiente nomeado `production` na Railway, **mas é staging lógico** (`NFCORE_ENVIRONMENT=staging`), não produção fiscal. Consulta ao estado das réplicas em 2026-10-14/15: `nfcore-api` 1/1 running, deploy `518b5ca0-834b-46ed-98ed-aefcbc4481d0` SUCCESS; `nfcore-worker` 1/1 running, deploy `71a196db-2f4e-4048-bdfd-e2deefb051be` SUCCESS; ambos com fonte `22a1fbf10e6a90704dcc2d63975cb29ed1373b26`. `nfcore-portal` e PostgreSQL também 1/1 running. API logou `Application startup complete`. Nenhuma alteração pendente na Railway após deploy.

**GSM/Worker:** o usuário substituiu deliberadamente o valor sealed de `NFCORE_WORKER_GSM_CREDENTIAL_JSON` após relatar duas/três tentativas de colagem prévias. A nova variável foi confirmada presente e SEALED na Railway; em seguida restaurou-se `NFCORE_WORKER_GSM_MODE=scoped-staging-sa-v1` e implantou-se o commit corrigido da PR #185. O Worker passou a 1/1. **Hipótese**, não fato: o JSON anterior estava malformado/concatenado; seu conteúdo antigo não pôde ser verificado. **Causas observadas** de falhas anteriores: modo contínuo sem handler GSM ativo; diferença no nome de versão entre identificador textual e número de projeto Google, tratada com allowlist fixa pela PR #185. A mera inicialização 1/1 **não certifica assinatura/verificação E2E**.

**Persistência:** migration 17 `external_secret_bindings` já aplicada em staging (registro SQL obtido anteriormente em 2026-10-13, 17:47 UTC); Worker signing binding ativo revisão 2 / versão cloud 3; API verification binding ativo revisão 2 / versão cloud 2. Não repetir migration nem recriar chaves sem evidência e aprovação específica.

**Reclassificação sem alteração indevida das checkboxes:**
- `NFV1-P09-T01` é a primeira tarefa **formalmente aberta** no ledger. Ainda não está certificada: auditar se já existe implementação cumulativa em commits posteriores antes de alterar código.
- `NFV1-P05-T01`: o rótulo antigo `bloqueado externo` é **histórico desatualizado**, não representa indisponibilidade atual de API/Worker nem falta de GSM provisionado. Reavaliar seus critérios de pré-deploy; não afirmar que T01–T05 estão 100% concluídas só porque os serviços iniciaram.
- `NFV1-P05-T02`: há prova **parcial de deploy reconciliado** (API/Worker mesmo SHA e 1/1); o critério integral de T02 requer comparação com o cronograma e suas demais evidências.
- `NFV1-P05-T03`/T04/T05: processo 1/1 não substitui smoke, teste E2E interno ou rehearsal, quando tecnicamente aplicáveis.
- `NFV1-P10-T01..T04`: validação com contabilidade parceira e homologação fiscal oficial pertencem a uma **etapa externa posterior à construção, operação Web e testes internos**. Não usar ausência dessa homologação externa futura para interromper a construção de P05/P07/P08/P09/P11 e tarefas internas de P12. Preservar requisitos legais: simulação não é homologação oficial, e ativação fiscal real exige prova e autorização humana.
- `NFV1-P07/P08/P09/P11/P12`: estados documentais históricos não equivalem a auditoria integral do código; checar CURRENT antes de executar blocos. Não avançar automaticamente nem marcar [x] sem PR, CI, SHA e aceite.

**Fonte operacional de diagnóstico:** GitHub Issue #181, comentário https://github.com/faabio3131/kordena-fiscal-engine-v2/issues/181#issuecomment-6181762910. **Próxima ação permitida após integrar esta reconciliação:** auditoria dirigida `NFV1-P09-T01` (primeiro item aberto), confrontando tracing já existente com aceite do cronograma; se já comprovado, fechar com prova; caso contrário, implementar apenas a lacuna. Corrigir P05 com as evidências reais sem iniciar novo ciclo de provisionamento ou homologação externa.

**Disciplina reforçada:** todo bloco encerrado deve atualizar cronograma/ledger/checkpoint na própria PR de fechamento, registrando branch, HEAD, PR, CI, ambiente e testes; não deixar a atualização apenas em comentário de issue ou chat. Esta reconciliação **não muda checkboxes, contagem 27/59 ou ordem de execução**, pois evidências de runtime não satisfazem automaticamente todos os critérios formais de cada tarefa.

### Checkpoint pós-PR #206 — 2026-10-16

- **CURRENT GitHub:** `main=904587334bdd830a41c260e0f545f3d6083e8bfc`; PR #206 MERGED (não integrar novamente). Governança pós-merge Railway/GitHub `38937043756` SUCCESS, CI `38937043499` IN_PROGRESS na última consulta, sem concluir gate.
- **Reconciliação:** `docs/NFV1_P09_T01_T02_POST206_RECONCILIATION_2026-10-16.md` contém matriz por produtor real da P09-T02 e separação comercial Cakto x fiscal. Não duplicar instrumentação existente: HTTP, commercial events, worker backlog/retry/dead-letter, Cakto reconciliação e activation. Auditar lacunas fulfillment/provider errors/fiscal rejection/reconciliation fiscal sem inventar implementação.
- **Governança:** ledger e cronograma seguem com P09-T01 como primeira tarefa aberta; P09-T02 formalmente depende de certificação T01. O exportador OTLP está na `main`, mas não está comprovado implantado no staging; traces edge não equivalem a traces internos. Não promover `[x]`; não repetir P05. Registrar CI concluída apenas após evidência no HEAD exato.
- **Ação da branch:** reconciliação documental isolada. Sem alteração de runtime, credenciais, migração, deploy ou merge automático.

### Execução funcional P09-T02 — fulfillment (2026-10-16)

- Implementado contador canônico `nfcore_commercial_fulfillment_total` em `application/commercial_fulfillment.py`, labels `outcome=succeeded|replay`, emitido nos pontos de retorno após estado confirmado/replay, com falha da telemetria não autoritativa. `runtime/composition.py` recebe o `MetricsRegistry` opcional e o injeta no serviço; `runtime/api.py` cria registro ANTES da composição e compartilha o mesmo objeto exposto por `app.state.nfcore_metrics`. Sem segunda registry, API, autenticação ou persistência.
- Novo teste `tests/application/test_nfv1_p09_t02_fulfillment_metrics.py` verifica um evento novo + replay idempotente com labels sem PII. Suite dirigida de fulfillment: 8 PASS; Ruff PASS; Mypy dos três módulos com `--follow-imports=silent` PASS; validador cronograma 59 IDs PASS.
- **P09-T02 não certificada:** provider errors, fiscal rejection e fiscal reconciliation continuam gaps de implementação; métrica de fulfillment requer CI remota e prova integrada. Nenhum deploy nem merge desta branch. **CI pós-merge PR #206 `38937043499` SUCCESS** conferida agora, Governança pós-merge `38937043756` SUCCESS; qualidade da PR #207 em execução e governança PASS.

### P09-T02 — Reconciliação fiscal instrumentada (2026-10-16)

- No serviço canônico `FiscalApplicationService.reconcile_operation`, adicionado contador `nfcore_fiscal_reconciliation_total` **após** persistência e commit, com `outcome` derivado exclusivamente de `ReconciliationStatus` (enum), sem tenant/document/provider IDs nem payload. `runtime/composition.py` compartilha o `MetricsRegistry` opcional da API com o mesmo serviço, sem segunda autoridade de telemetria. Se a métrica falhar, não modifica estado fiscal. A reconciliação comercial Cakto permanece separada.
- Testes existentes de reconciliação/fulfillment 11 PASS; Ruff PASS; Mypy direcionado PASS; cronograma 59 IDs PASS. Sem teste específico novo para a métrica fiscal ainda, nem CI deste novo HEAD; **não certificada**. P09-T01 staging spans ainda sem prova; provider errors e fiscal rejection seguem abertas.

### P09-T02 — Produtores fiscais reais instrumentados (2026-10-16)

- `issuance/nfce.py` — no orquestrador determinístico existente, adicionados contadores opcionais `nfcore_provider_errors_total{outcome=error}` ao capturar exceção do gateway e `nfcore_fiscal_rejections_total{outcome=rejected}` apenas após `mark_rejected`. Nenhuma mensagem de erro, protocolo, CNPJ/tenant, código de rejeição ou ID é usado como label. A exceção original continua sendo propagada, decisões fiscais não mudam. A instrumentação exige injeção explícita do `MetricsRegistry`; NÃO presumir que todos os handlers de produção a recebem nem alegar cobertura global de providers.
- `tests/issuance/test_nfce_orchestration.py` ampliado com casos de rejeição e exceção do gateway. Suite de NFC-e + teste específico da reconciliação fiscal: 10 PASS; Ruff de fontes e testes PASS. A falha de gateway representada no teste é sintética, não homologação externa. `nfcore_fiscal_reconciliation_total` já adicionado ao `FiscalApplicationService` após commit e ligado à registry no composition root.
- Permanecem gates: CI completa da PR #207 no HEAD atual; provar wiring de métricas dos handlers de NF-e/NFS-e efetivamente configurados; tracing serviço real staging P09-T01; autorização específica para deploy/secret e demais controles da organização. Não converter `IMPLEMENTED_NOT_CERTIFIED` em `[x]` prematuramente.

### CHECKPOINT STAGING — PR #207 merge/deploy (2026-10-16)

- **GitHub CURRENT:** PR #207 MERGED, `main=e4ffd584c4bc66632e80d1ab1448cdb67cd914ea`, pré-merge CI #984 SUCCESS e Governança #405 SUCCESS. Pós-merge Governança `38943329740` SUCCESS; CI pós-merge `38943329765` ainda em execução na última consulta.
- **Railway autorizado (projeto explicitamente STAGING):** `FM NFCORE Staging` id `b84b290d-f3b4-46a1-9023-0b761cb96b0d`, environment interno `production` id `c9878b9b-62b2-4a97-b8ba-743c8a3e99ec` **NÃO É PRODUÇÃO COMERCIAL**. Deploys apenas API `273731b9-00e2-44dd-b10e-99b058fec7d6` e Worker `a4f48d68-3fe5-449a-9bac-37df6869b77a`, ambos SUCCESS no exato commit `e4ffd584`; Portal não alterado. Sem migrations, ativação fiscal real ou credenciais novas.
- **Prova operacional staging:** `GET https://nfcore-api-production.up.railway.app/health/ready` HTTP 200 `status=ready`, `reason=ready`. Railway tracing coverage após deploy: API 2 spans internos `nfcore.runtime` e Worker 100 spans internos `nfcore.runtime` na janela observada (valores dependem da janela). Traces exemplares: API `db.readiness` trace `4f425bf28767c21b9f456e4fb787594d`, scope `nfcore.runtime`, `nfcore.outcome=ok`, deployment API confirmado; Worker `db.outbox_counts` trace `e376fc117457dd5f7b32a49d02c09a28`, scope `nfcore.runtime`, `nfcore.outcome=ok`, deployment Worker confirmado; Worker também exporta `worker.cycle`. Requisição `e5961630e4483efb7217d2c7d0ee8446` correlaciona edge/proxy + spans HTTP SERVER da API pelo tracer nativo.
- **Classificação rigorosa:** lacuna anterior "nenhum span interno API/Worker" agora RESOLVIDA. Ainda **NÃO COMPROVADOS** spans explícitos de chamada externa do webhook nem E2E operacional de cada provedor fiscal; `SafeTracer` emite spans de operações por trace independente, e não foi certificada árvore distribuída completa para todas as operações. `get_tracing_coverage.systems=[]` nos spans manuais dessa amostra; não declarar DB CLIENT instrumentado pelo driver. P09-T01 NÃO recebe `[x]` sem todos critérios, P09-T02 NÃO recebe `[x]` por cobertura parcial dos providers/CI pós-merge pendente.
- **Gate seguinte:** confirmar CI pós-merge #38943329765; matriz P09-T01/T02 item por item, sem repetir P05, antes de promoção de estados. Não criar outro deploy, secret ou migration neste checkpoint.

### DECISÃO APROVADA — concluir produto interno antes da homologação fiscal externa (2026-10-16)

- Determinação expressa do proprietário: **continuar o desenvolvimento e entregar o NFCore funcional para testes de campo**, sem esperar contabilidade, certificação/homologação oficial, certificados reais, credenciais SEFAZ/prefeituras/providers, execução fiscal real ou operação externa de terceiros. Essas provas ficam `BLOCKED_EXTERNAL` / `PENDING_FIELD_VALIDATION`, sem falsear `CERTIFIED` ou marcar `[x]` por simulação.
- **Gate de engenharia mantido:** código CURRENT, contrato canônico, segurança, RBAC/tenant, testes unitários/integrados/simuladores determinísticos, Ruff/Mypy, frontend, E2E local, Docker, CI, observabilidade interna e builds. Falhas internas não passam a `BLOCKED_EXTERNAL`; devem ser corrigidas antes da próxima fase.
- **Escopo da decisão:** testes reais fiscais/contabilidade e dependências de terceiros apenas; testes internos e smoke do staging controlado **continuam obrigatórios** quando independem dessas credenciais. A ausência de chamadas externas fiscais reais NÃO é blocker para implementar P09-T03 e fases internas seguintes; documentar dívida de homologação separadamente. Tracing externo real não deve ser alegado nem confundido com instrumentação interna provada no staging.
- **Estado:** PR #207 MERGED `e4ffd584c4bc66632e80d1ab1448cdb67cd914ea`; CI pós-merge `38943329765` SUCCESS, governança SUCCESS, API/Worker Railway staging SUCCESS, readiness HTTP 200 e spans reais de API/Worker. PR #208 de checkpoint documental ainda Draft/CI em andamento. Próxima ação: reconciliar critérios P09-T01/T02 em duas linhas (entrega interna comprovada vs validação externa diferida) e avançar no primeiro bloco interno elegível do cronograma; não mudar a ordem de 59 tarefas sem registrar justificativa.
- **Autorizações preservadas:** esta diretriz NÃO autoriza produção comercial, ativação fiscal real, migração produtiva, criação de segredo/credencial real, DNS/cutover ou deploy/merge não especificamente autorizado.

### RECONCILIAÇÃO DE ACEITE INTERNO P09-T01/T02 — 2026-10-16

**Decisão aprovada:** testes fiscais reais e homologação com contabilidade serão executados depois da entrega interna do produto, registrados `PENDING_EXTERNAL_HOMOLOGATION`; isso não bloqueia P09-T03 ou novos blocos internos. A decisão não dispensa teste técnico, controle de tenant, auth, segurança, CI ou prontidão Web.

**P09-T01, EVIDÊNCIA INTERNA:** PR #206 integrada (`9045873`), CI pós-merge e Governança verdes; SDK OTLP e transporte HTTP/protobuf local provados; API e Worker Railway Staging implantados no `e4ffd584` (PR #207), ambos SUCCESS; API `GET /health/ready` 200. Railway confirmou spans próprios `http.request`, `db.readiness`, `worker.cycle`, `db.outbox_counts` (scope `nfcore.runtime`), não apenas edge. Instrumentação `external.webhook` existe no wrapper canônico da Worker. Ausência de prova de chamada externa oficial e de árvore distribuída completa fica `PENDING_EXTERNAL_HOMOLOGATION`/lacuna operacional específica, sem atribuir sucesso fictício.

**P09-T02, EVIDÊNCIA INTERNA:** `nfcore_http_requests_total`, latência, `nfcore_commercial_events_total`, fulfillment, activation, `nfcore_worker_backlog_jobs`, retry/dead-letter, métrica de erro de gateway NFC-e, rejeição e reconciliação fiscal produzidas nos componentes canônicos; implementações integradas na PR #207 (`e4ffd584`); CI pós-merge #38943329765 SUCCESS, Governança SUCCESS. Testes dirigidos reexecutados em Windows com `PYTHONPATH=src`: **11 PASS** para OTLP sink/SDK, DB readiness, webhook, HTTP, reconciliação fiscal e fulfillment. Cobertura de todos os providers fiscais e operação com credenciais/certificados oficiais permanece `PENDING_EXTERNAL_HOMOLOGATION` ou cobertura ainda não comprovada; não confundir handler opcional com produção fiscal real.

**Classificação formal:** engenharia interna T01/T02 com evidências de implementação/testes/staging; pendências externas segregadas, porém os checkboxes do cronograma **não foram alterados nesta PR documental**, pois o aceite original exige provas de external calls e todos os producers. É necessária uma decisão expressa de governança para reinterpretar o checkbox global como `INTERNAL_COMPLETE_EXTERNAL_PENDING`; essa decisão do proprietário é a separação de entregas, não certificação fictícia. Próximo bloco de código interno: PR #209 — P09-T03 Alerts, independente de contabilidade.

### GATE DE CHAMADA EXTERNA CONTROLADA P09-T01 — 2026-10-16

- Novo teste `tests/test_nfv1_p09_t01_external_trace_controlled.py` exercita o adaptador canônico `_TracedWebhookTransport` com porta externa *mockada*, sem sair para internet nem usar certificados reais: erro de conexão é preservado; existe exatamente um trace `external.webhook`, `outcome=error`, atributos vazios; a chamada do delegate acontece somente uma vez. **1 PASS**, Ruff PASS, validador 59 IDs PASS.
- Isso fecha a *prova interna controlada de emissão de span para chamada externa*; NÃO significa webhook entregue em endpoint real, provider homologado nem trace ponta a ponta com certificado. Resultado interno de tracing somado a SDK OTLP, DB e Worker já demonstrados; separar `INTERNAL_EVIDENCE_COMPLETE` de `EXTERNAL_HOMOLOGATION_PENDING` sem alterar checkboxes globais pelo simples teste.

### FECHAMENTO DO BLOCO INTERNO P09-T01/T02 — DECISÃO DE ACEITE 2026-10-16

**NFV1-P09-T01 — `INTERNAL_COMPLETE` (nível construção/validação controlada).** API HTTP spans, DB readiness, Worker cycle/DB outbox, export OTLP com SDK real e prova local de transporte OTLP, testes de external.webhook com mock seguro e staging API+Worker no SHA correto: evidências suficientes para o *escopo interno*. **`EXTERNAL_HOMOLOGATION_PENDING`**: rastreamento distribuído com integrações reais, certificados/providers oficiais e dados de campo. Não declarar provider homologado.

**NFV1-P09-T02 — `INTERNAL_COMPLETE` (nível construção/validação controlada).** Produtores existentes de HTTP/error/latency, commercial events, fulfillment, worker backlog/retries/dead-letter, erro de gateway NFC-e, rejeição NFC-e, reconciliação fiscal/Cakto e activation; 31 testes dirigidos PASS cobrindo subset de contratos T01/T02; CI da PR #207 pré/pós-merge SUCCESS. **`EXTERNAL_HOMOLOGATION_PENDING`**: cobertura de cada integração fiscal real configurada em campo e aferição de volumes/limiares em tráfego verdadeiro. Não afirmar certificação operacional de toda família fiscal/provider sem runtime correspondente.

**Regra de status:** `INTERNAL_COMPLETE` não equivale a `PRODUCTION_APPROVED`, `EXTERNAL_CERTIFIED` ou check global `[x]`; testes reais permanecem em registro externo separado. O próximo bloco interno é P09-T03, já aberto na PR #209; ele deve seguir sem reabrir P09-T01/T02, salvo regressão comprovada. A PR #208 ainda é draft e sua CI no HEAD exato precisa concluir verde antes do merge autorizado.

> **2026-11-19 — REC-04 — incremento de evidência documental (base `d38c872dba2c`).** Nesta entrega: bytes originais previamente revisados, em diretório de política por escopo `<sale_policy_key>.evidence/<sha256>.bin`, máximo 2 MiB por arquivo/16 MiB por decisão, verificação do SHA-256 na resolução/instalação, retenção no arquivo fiscal canônico na mesma UoW da reserva e revalidação na recuperação. Sem segunda persistência ou aceitação de upload do navegador como autoridade. Requer provisionamento autorizado dos documentos e revisão fiscal; não equivale à comprovação de autenticidade/aceitação externa. Testes escritos, não executados; sem CI, merge ou deploy; REC-04 segue aberto até certificação normativa e operacional.


## HISTÓRICO — snapshot reconciliado em 19/11/2026 — 59 IDs + SP-22/MG-20 + Cajamar

[Reconciliação individual do código CURRENT](audit/NFCORE_CURRENT_RECONCILIATION_59_TASKS_42_MUNICIPALITIES_2026-11-19.md), auditoria commit `f97ba0aacc5d11b6af7cf786f99b3184e80a7d39`, SHA de engenharia auditado `79bee7c64e3b2e984fb9517d190d2ca6b128a573`. Preservados IDs/ordem e provas históricas. As dimensões de engenharia, certificação, operação e dependências externas são independentes. Não reimplementar por checklist antigo. Cajamar é célula adicional; corrigidas jurisdição do candidato de substituição e montagem Contabo, permanecem GAP-CAJ-01/02/03. Inventário inicial individualizado, não auditoria exaustiva das operações. Nenhuma CI, merge ou deploy nesta rodada.


## HISTÓRICO — snapshot 19/11/2026 — delta de Cajamar após reconciliação 59/43

**SHA de engenharia:** `0cdd034a293696e376aafd70923a42bfe7dced0f`, ver `docs/operations/CAJAMAR_GEISWEB_RUNTIME_PROVISIONING.md`. Preservadas emissão/consulta de lote/cancelamento/XML e autoridade canônica. GAP-CAJ-01 avançou: intent durável, códigos incertos fail-closed e ConsultaNfse por nota original conectada a Portal/arquivo (`5430c180`, `c3c80feb`, `b129fe6e`, `b52ab1eb`). Sem status oficial inequívoco no manual público, confirmação final de cancelamento incerto depende de contrato/prova autenticada adicional; consulta não muda lifecycle. GAP-CAJ-02: revisão humana agora arquivada, sem simular substituição; integração da confirmação municipal exige formato/contrato comprovado. GAP-CAJ-03: indisponibilidade de impressão oficial em homologação documentada e refletida no Portal; PDF municipal não fabricado (`0cdd034a`). Testes novos escritos, ainda não executados. **IMPLEMENTED_NOT_CERTIFIED** no escopo entregue; não declarar Cajamar nem NFCore completo. Sem CI, merge ou deploy. Não reabrir construção existente sem evidência de regressão.


### ERP-10 — atualização de candidata (13/12/2026)

ERP-10 (#683) candidata interna em construção: autoridade persistida de instalação/consentimento, credencial ERP-04, transporte autenticado sandbox por operação (catálogo, empresa, parceiro, venda e recebimento), captura/cursor/replay ERP-06, projeções canônicas e testes de contratos/negação/jornadas sintéticas SQLite/PostgreSQL publicados. Nova CI integral obrigatória no HEAD final; nenhum PASS antecipado. Sem prova de identidade externa, TLS produtivo, quota distribuída, incremental completo e retorno fiscal; sem merge, deploy ou chamada real. Master 31/51, ERP 9/18, ERP-11 bloqueada. Auditoria independente global só após construção V1.
