# ERP-15 — Certificação integrada do ERP Universal

> **CURRENT — 15/12/2026 — T26 DONE_CERTIFIED_INTERNAL • T27 IMPLEMENTED_NOT_CERTIFIED.** #697 26033b0015736f9449a91b95b9abced4b927dbac → 6f0a916004d1c9dcf2528758dc55e2cc4f444654 sem diferença de arquivos. CI #4062, governança #3463, T2 #1944 PASS. [Pós #4063](https://github.com/faabio3131/nf-core-v001/actions/runs/49630230903) e governança #3464 PASS. 9.430 aprovados, 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 44/51 (86,27%). T27 em feat/nfcore-t27-provisions, ver docs/NFCORE_T27_PAYROLL_PROVISIONS.md. T28 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — T25 DONE_CERTIFIED_INTERNAL • T26 IMPLEMENTED_NOT_CERTIFIED.** #696 5a018b72cf0309fa3f7863da3a21afe4eb66092c → 79cf27dd7eab0ccdcbc465ec262a11219bd8581c sem diferença de arquivos. CI #4060, governança #3461, T2 #1943 PASS. [Pós #4061](https://github.com/faabio3131/nf-core-v001/actions/runs/49619802672) e governança #3462 PASS. 9.407 aprovados, 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 43/51 (84,31%). T26 em feat/nfcore-t26-cct-retro, ver docs/NFCORE_T26_COLLECTIVE_PAYROLL.md. T27 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — T24 DONE_CERTIFIED_INTERNAL • T25 IMPLEMENTED_NOT_CERTIFIED.** #695 114600afc1e875fb97dda4f156d330561770ea71 → 8b58d452f7cec253b519d51f3c3c8d232bdb9856 sem diferença de arquivos. CI #4056, governança #3457, T2 #1937 PASS. [Pós #4057](https://github.com/faabio3131/nf-core-v001/actions/runs/49584498398) e governança #3458 PASS. 9.351 aprovados e 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 42/51 (82,35%). P2 de quitação de dezembro em janeiro corrigido na candidata T25, ainda fora da main. Seguir docs/NFCORE_T25_PAYROLL_EVENTS.md em feat/nfcore-t25-payroll-events. T26 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — T23 DONE_CERTIFIED_INTERNAL • T24 IMPLEMENTED_NOT_CERTIFIED.** #694 3d738e5259ba0fc3b60425806803fde89077698d → 2bbc8bdb329686136a0eecda4371f1d873e8ec44 sem diferença de arquivos. CI #4054, governança #3455, T2 #1934 PASS. [Pós #4055](https://github.com/faabio3131/nf-core-v001/actions/runs/49571329540) e governança #3456 PASS. 9.295 aprovados e 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 41/51 (80,39%), ERP 18/18. Seguir docs/NFCORE_T24_MONTHLY_PAYROLL.md em feat/nfcore-t24-monthly-payroll. T25 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — ERP-15 DONE_CERTIFIED_INTERNAL • T23 IMPLEMENTED_NOT_CERTIFIED.** [#694](https://github.com/faabio3131/nf-core-v001/pull/694) com cadastro DP, RLS e Tabela 03 em revisão. Evidência de CI vinculada ao HEAD na PR. Sem merge da T23. #693 ac32d852ac5548cc5acc87a7c87512bdbc172778 → c4819ff5c8282e66de0eeffabc01b25f0461fa29, sem diferença de arquivos. CI #4051, governança #3452 e T2 #1929 PASS. [Pós #4052](https://github.com/faabio3131/nf-core-v001/actions/runs/49453683593) e governança #3453 PASS. 9.263 aprovados, 1 skip prévio em test_p02_t02_fiscal_surfaces.py:397. ERP 18/18, Master 40/51 (78,43%). T22 #672 e ERP-15 liberam T23. Seguir docs/NFCORE_T23_PAYROLL_HANDOFF.md em feat/nfcore-t23-payroll-foundation. T24 e H01 bloqueadas. Sem deploy.

Histórico pré-merge de 14/12/2026 · feat/nfcore-erp15-integrated-certification · base d010d0d0ae9e96c1d9926348684b00c7de89892c · IMPLEMENTED_NOT_CERTIFIED

## Escopo e decisão

O [cronograma](NFCORE_V1_UNIVERSAL_ERP_INTEGRATION_EXECUTION_SCHEDULE.md) concentra os gates por etapa. A [ERP-14](NFCORE_ERP14_HANDOFF.md) passou no pós-merge da #692. A ERP-15 acrescenta testes e coleta de evidências sem mudar a aplicação, as migrations, a autoridade fiscal ou a configuração operacional. O teste integrado reutiliza sessão, escopo, banco de economia, contrato de instalação e aprovação da jornada existente.

## Capacidades verificáveis

A [matriz](audit/erp15_capabilities.json) registra operações do manifesto nativo, projeção do Portal e SHA-256 dos contratos empacotados. O teste compara essas três fontes com o código atual e recusa divergência.

| Produto | Evidência interna | Pendente externo |
|---|---|---|
| Bling v3 | Adaptador nativo, pedido, assinatura e schema oficial, worker por escopo | Conta e fluxo reais |
| Olist/Tiny, Omie, Conta Azul, Odoo | Contratos individuais de sandbox e projeção consultiva | Credenciais e validação por versão |
| TOTVS Protheus e WinThor, SAP Business One e S/4HANA | Contratos separados de sandbox e retornos simulados | Instalação, customizações e homologação por produto |
| Domínio Pro, Alterdata Prosoft, Questor e Fortes | Exportação parametrizada com modelos sintéticos | Layout aprovado e retorno do escritório para cada perfil |

## Evidências e reprodução

1. Executar em checkout limpo, com dependências de teste e NFCORE_TEST_POSTGRES_DSN apontando exclusivamente para PostgreSQL descartável. Rodar na raiz `ERP15_ISOLATED=yes PYTHONPATH=src python scripts/certify_erp15.py`. O operador é responsável por isolar o banco. A variável de confirmação não verifica o destino.
2. Conferir o JSON final com árvore do índice Git, contagem de casos, jornadas obrigatórias e SHA-256 dos identificadores coletados. O executor rejeita falha, ausência de jornada, seleção parcial informada pelo pytest, skip ou xfail. Comparar a árvore com a candidata no GitHub. Preservar o resultado na PR.
3. Revisar as provas complementares de ingresso por API, evento e lote, histórico T15, segregação por instalação, preparação fiscal T14, recuperação T21 e replay ERP-14. As jornadas usam fixtures distintas. A composição de carga da ERP-14 não comprova quotas distribuídas.
4. No teste PostgreSQL de economia, seguir o snapshot anual T12 e a decisão T13 do espelho até o manifesto Fortes. Exigir prévia sem arquivo, aprovação por digest, débito igual ao crédito, recusa de retorno divergente, recibo imutável, isolamento entre tenants e bloqueio após revogação. Os lançamentos são sintéticos. Não há escrituração nem transmissão.

## Critérios históricos de fechamento

Exigir CI integral, governança e T2 da candidata, revisão de engenharia e autorização do proprietário no SHA. Após merge, comparar árvores e verificar CI e governança de push antes de marcar 18/18 e liberar T23. Registrar qualquer skip separadamente. Sem deploy, H01 ou liberação comercial. Reservar a auditoria independente pelo Claude Code para o final da construção integral V1.
