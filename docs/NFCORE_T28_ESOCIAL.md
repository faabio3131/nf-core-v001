# T28 — eSocial em sandbox

15/12/2026 | feat/nfcore-t28-esocial | IN_PROGRESS

T27 DONE_CERTIFIED_INTERNAL. [#698](https://github.com/faabio3131/nf-core-v001/pull/698) ffb84f0a3021ce5b2107cb9e73e54ba37439876c integrada em 84e456249384228e4fc66d9c5f6a9d4c1d933fa8 sem arquivos divergentes. CI 4064, governança 3465, T2 1945, [pós 4065](https://github.com/faabio3131/nf-core-v001/actions/runs/49645050570) e [governança 3466](https://github.com/faabio3131/nf-core-v001/actions/runs/49645050508) PASS. Pytest 9.287 PASS e um skip em test_p02_t02_fiscal_surfaces.py:397 por requisito PostgreSQL. Master 45/51, ERP 18/18.

Objetivo T28 — gerar S-1000/1010/1020/2200/2206/2230/2299/1200/1210/1299 com dados revisados do DP, validar o XML assinado contra XSD oficial, enfileirar por escopo e testar envio simulado. Reutilizar autoridades da folha, cofre e fila. Nunca enviar ao governo, guardar credenciais nos eventos ou tratar simulação como recibo. Sem deploy ou migração produtiva.

Fonte de 14/12/2026 https://www.gov.br/esocial/pt-br/documentacao-tecnica/manuais/2026-12-14_esquemas_xsd_v_s_01_03_00-2.zip
SHA256 5629b7086ba2f59f482fda1aa5a7c4400e09d4456725f7f3ff5a429729f8fd8d

Aceite pendente — dez positivos assinados, rejeições de conteúdo, escopo e assinatura, isolamento e repetição idempotente, testes de integração e CI. T29 e H01 bloqueadas. Auditoria final reservada ao encerramento.
