# ERP-12C — SAP Business One

> **CURRENT — 14/12/2026 — ERP-14 DONE_CERTIFIED_INTERNAL • ERP-15 IN_PROGRESS.** #692 7d40bb61abc74f49a96b21fd047e87a823685a5a → d010d0d0ae9e96c1d9926348684b00c7de89892c, árvore 649a08c88d16b3e4d2e3bce8bc4fc64aaa40bd0e. CI #4049, governança #3450, T2 #1926 PASS. [Pós #4050](https://github.com/faabio3131/nf-core-v001/actions/runs/49446778564) e governança #3451 PASS. 9.257 testes aprovados e um skip prévio em test_p02_t02_fiscal_surfaces.py:397. Quotas por processo. Master 39/51 (76,47%), ERP 17/18. Seguir docs/NFCORE_ERP15_HANDOFF.md na branch feat/nfcore-erp15-integrated-certification. Sem liberação de T23, homologação ou deploy.

> **HISTÓRICO — 14/12/2026 — ERP-13 DONE_CERTIFIED_INTERNAL • ERP-14 IN_PROGRESS.** #691 72884beed1e9cb73b6854431ac63b8eb5c6e3610 → 0181b2a22a785b715eff164cacff47284ebf5f0b, árvore 4c725bc08104ed90e991a4e1f53868cae3003eb7. CI #4047, governança #3448, T2 #1923 PASS. [Pós #4048](https://github.com/faabio3131/nf-core-v001/actions/runs/49399902642) e governança #3449 PASS. Python 9.081, frontend 32, SDK 3 e Playwright 130 (9.246 PASS, um skip preexistente em test_p02_t02_fiscal_surfaces.py:397). Portal Bling operacional no recorte interno, demais contratos consultivos. Master 38/51 (74,51%), ERP 16/18. Seguir feat/nfcore-erp14-resilience. ERP-15 bloqueada. Sem deploy.

> **HISTÓRICO — 14/12/2026 — ERP-16 DONE_CERTIFIED_INTERNAL • ERP-13 IN_PROGRESS.** #690 9a54e5ef1907e58a9d613191b73c6be928e7b406 → 2283efa8deaa3c422684f41bc5df1c3cc4349324, mesma árvore 7d1f8c7dd09ac623d29e235d90f7cb79d82afab5. CI #4044, governança #3445 e T2 #1919 PASS. [Pós #4045](https://github.com/faabio3131/nf-core-v001/actions/runs/49376059730) e governança #3446 PASS. Python 9.077, Portal 32, SDK 3 e Playwright 128 (9.240 PASS, 1 skip preexistente em test_p02_t02_fiscal_surfaces.py:397). Modelos comerciais e importação externa pendentes. Master 37/51 (72,55%), ERP 15/18. Seguir feat/nfcore-erp13-integration-center. ERP-14 bloqueada. Sem deploy.

> **HISTÓRICO — 14/12/2026 — ERP-12C DONE_CERTIFIED_INTERNAL • ERP-16 IN_PROGRESS.** SAP Business One #688 03725c9be00afb0ca4db7be29506ee06130f3295 → a90af88b005195734cbcfd6d27dfd0e1148cc3c9. CI #4038, governança #3441, T2 #1914, [pós #4040](https://github.com/faabio3131/nf-core-v001/actions/runs/49355288246) e governança #3443 PASS (9.145 testes). S/4HANA #689 4a687afe29738bfc69bab8c655bdb2d309e9b76d → 72ebecfa90e287e721b0277730ef5d7cbb16c6b4. CI #4039, governança #3442, T2 #1916, [revalidação #4042](https://github.com/faabio3131/nf-core-v001/actions/runs/49355492796) e [pós #4043](https://github.com/faabio3131/nf-core-v001/actions/runs/49363578412) com árvore fbf718dd6899fad159a100a9549531a1a86c6dfb e governança #3444 PASS (9.197 testes). Em ambos, um skip preexistente em test_p02_t02_fiscal_surfaces.py:397. Sandbox SAP de parceiros e pedidos com retorno simulado. Homologação externa pendente. Master 36/51 (70,59%), ERP 14/18. Seguir feat/nfcore-erp16-accounting-export antes da ERP-13, conforme v4.1 e decisão do proprietário. Sem deploy.

Histórico pré-merge de 14/12/2026 · feat/nfcore-erp12c-business-one · base 7bee172e5901679bb08d46e2250cab92d7471f03 · IMPLEMENTED_NOT_CERTIFIED

10.0 FP2405 PL, HANA ou SQLServer. Service Layer /b1s/v2, CompanyDB e filial atestadas. BusinessPartners por CardCode, cliente com CPF/CNPJ válido. Retorno restrito ao CardForeignName.

## Execução e aceite

O contrato parcial e as referências SAP estão em src/kordena_fiscal/integrations/erp_contracts/sapb1-reviewed-subset.json. Conferir a versão e o hash do XML de metadados OData 4.0. Configurar pela autoridade ERP com MFA, CSRF e revisão esperada em homologação. Injetar verificador e simulador internos. A leitura validada alimenta ERP-06 com assinatura, idempotência e outbox. O PATCH simulado exige permissão, ETag e aprovação específica dos hashes da leitura e alteração. A reserva é consumida antes da chamada. Se houver dúvida, reconciliar a leitura e exigir nova aprovação para nova tentativa.

Executar python -m pytest tests/contracts/test_sapb1.py em SQLite e PostgreSQL. Conferir rejeição de dados ambíguos, revogação, isolamento, replay e perda de resposta. Aguardar CI, governança e T2 por produto. Exigir autorização e certificação pós-merge das duas PRs antes da ERP-13. Para desativar, revogar a instalação pela mesma autoridade.

## Limites

Dados e atestações sintéticos. Autenticação SAP real, metadados e permissões do cliente, transporte TLS e homologação externa NÃO COMPROVADOS. Sem credenciais reais, emissão fiscal, migration ou deploy.
