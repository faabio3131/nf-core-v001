# ERP-13 — Central de integrações

> **CURRENT — 15/12/2026 — T23 DONE_CERTIFIED_INTERNAL • T24 IMPLEMENTED_NOT_CERTIFIED.** #694 3d738e5259ba0fc3b60425806803fde89077698d → 2bbc8bdb329686136a0eecda4371f1d873e8ec44 sem diferença de arquivos. CI #4054, governança #3455, T2 #1934 PASS. [Pós #4055](https://github.com/faabio3131/nf-core-v001/actions/runs/49571329540) e governança #3456 PASS. 9.295 aprovados e 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 41/51 (80,39%), ERP 18/18. Seguir docs/NFCORE_T24_MONTHLY_PAYROLL.md em feat/nfcore-t24-monthly-payroll. T25 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — ERP-15 DONE_CERTIFIED_INTERNAL • T23 IMPLEMENTED_NOT_CERTIFIED.** [#694](https://github.com/faabio3131/nf-core-v001/pull/694) com cadastro DP, RLS e Tabela 03 em revisão. Evidência de CI vinculada ao HEAD na PR. Sem merge da T23. #693 ac32d852ac5548cc5acc87a7c87512bdbc172778 → c4819ff5c8282e66de0eeffabc01b25f0461fa29, sem diferença de arquivos. CI #4051, governança #3452 e T2 #1929 PASS. [Pós #4052](https://github.com/faabio3131/nf-core-v001/actions/runs/49453683593) e governança #3453 PASS. 9.263 aprovados, 1 skip prévio em test_p02_t02_fiscal_surfaces.py:397. ERP 18/18, Master 40/51 (78,43%). T22 #672 e ERP-15 liberam T23. Seguir docs/NFCORE_T23_PAYROLL_HANDOFF.md em feat/nfcore-t23-payroll-foundation. T24 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 14/12/2026 — ERP-14 DONE_CERTIFIED_INTERNAL • ERP-15 IN_PROGRESS.** #692 7d40bb61abc74f49a96b21fd047e87a823685a5a → d010d0d0ae9e96c1d9926348684b00c7de89892c, árvore 649a08c88d16b3e4d2e3bce8bc4fc64aaa40bd0e. CI #4049, governança #3450, T2 #1926 PASS. [Pós #4050](https://github.com/faabio3131/nf-core-v001/actions/runs/49446778564) e governança #3451 PASS. 9.257 testes aprovados e um skip prévio em test_p02_t02_fiscal_surfaces.py:397. Quotas por processo. Master 39/51 (76,47%), ERP 17/18. Seguir docs/NFCORE_ERP15_HANDOFF.md na branch feat/nfcore-erp15-integrated-certification. Sem liberação de T23, homologação ou deploy.

> **HISTÓRICO — 14/12/2026 — ERP-13 DONE_CERTIFIED_INTERNAL • ERP-14 IN_PROGRESS.** #691 72884beed1e9cb73b6854431ac63b8eb5c6e3610 → 0181b2a22a785b715eff164cacff47284ebf5f0b, árvore 4c725bc08104ed90e991a4e1f53868cae3003eb7. CI #4047, governança #3448, T2 #1923 PASS. [Pós #4048](https://github.com/faabio3131/nf-core-v001/actions/runs/49399902642) e governança #3449 PASS. Python 9.081, frontend 32, SDK 3 e Playwright 130 (9.246 PASS, um skip preexistente em test_p02_t02_fiscal_surfaces.py:397). Portal Bling operacional no recorte interno, demais contratos consultivos. Master 38/51 (74,51%), ERP 16/18. Seguir feat/nfcore-erp14-resilience. ERP-15 bloqueada. Sem deploy.

Histórico pré-merge de 14/12/2026 · feat/nfcore-erp13-integration-center · base 2283efa8deaa3c422684f41bc5df1c3cc4349324 · IMPLEMENTED_NOT_CERTIFIED

## Escopo

Acessar Plataforma → Integrações com integration.manage e unidade autorizada. O catálogo GET /v1/portal/integrations/catalog consulta os oito registros de sandbox e os quatro perfis de arquivo da ERP-16. Lista somente produto, versão, tipo e capacidades. Não infere conexão, autorização de credenciais ou acesso à produção. Na falta de manifesto válido, manter o catálogo indisponível.

A superfície operacional existente do Bling cobre cadastro de vínculo, instalação, OAuth com cofre do servidor, estado, revisão e alteração dos IDs de retorno com revisão esperada, captura, recuperação para revisão, fila, alertas e reprocessamento autorizado. Status e revisão são lidos da mesma linha no escopo fiscal. A troca de instalação invalida leituras anteriores. Histórico paginado da outbox com limite de 25 por página. A seleção de produção não abre esta central operacional. Operações continuam condicionadas às autoridades de backend, inclusive document.issue e CSRF onde aplicáveis.

## Limites e continuidade

Conectores de sandbox permanecem consultivos no Portal. Sem instalação real, sincronização externa ou replay para esses contratos. Os modelos contábeis continuam dependentes dos exemplares aprovados. Não publicar segredos nem materializar payloads na UI. Homologação externa, ERP-14, certificação global, emissão e deploy fora da PR. Para reverter, retirar a mudança da aplicação pelo fluxo de PR, preservando os vínculos e filas existentes. Nenhuma migration.

## Verificação

Executar pytest tests/test_erp13_center.py tests/test_bling_b*.py, Ruff, Mypy, lint, typecheck, testes e build do Portal. Playwright em erp13_center, bling_activation e bling_review cobre 390 e 1280 px, troca de instalação, revisão, histórico e recuperação com respostas controladas. Testes de API usam sessão real e SQLite. Conferir CI, governança e T2 no HEAD e obter autorização de merge antes de certificar a main.
