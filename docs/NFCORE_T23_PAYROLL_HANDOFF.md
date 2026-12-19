# T23 — Fundação da folha e múltiplos vínculos

> **CURRENT — 15/12/2026 — T26 DONE_CERTIFIED_INTERNAL • T27 IMPLEMENTED_NOT_CERTIFIED.** #697 26033b0015736f9449a91b95b9abced4b927dbac → 6f0a916004d1c9dcf2528758dc55e2cc4f444654 sem diferença de arquivos. CI #4062, governança #3463, T2 #1944 PASS. [Pós #4063](https://github.com/faabio3131/nf-core-v001/actions/runs/49630230903) e governança #3464 PASS. 9.430 aprovados, 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 44/51 (86,27%). T27 em feat/nfcore-t27-provisions, ver docs/NFCORE_T27_PAYROLL_PROVISIONS.md. T28 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — T25 DONE_CERTIFIED_INTERNAL • T26 IMPLEMENTED_NOT_CERTIFIED.** #696 5a018b72cf0309fa3f7863da3a21afe4eb66092c → 79cf27dd7eab0ccdcbc465ec262a11219bd8581c sem diferença de arquivos. CI #4060, governança #3461, T2 #1943 PASS. [Pós #4061](https://github.com/faabio3131/nf-core-v001/actions/runs/49619802672) e governança #3462 PASS. 9.407 aprovados, 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 43/51 (84,31%). T26 em feat/nfcore-t26-cct-retro, ver docs/NFCORE_T26_COLLECTIVE_PAYROLL.md. T27 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — T24 DONE_CERTIFIED_INTERNAL • T25 IMPLEMENTED_NOT_CERTIFIED.** #695 114600afc1e875fb97dda4f156d330561770ea71 → 8b58d452f7cec253b519d51f3c3c8d232bdb9856 sem diferença de arquivos. CI #4056, governança #3457, T2 #1937 PASS. [Pós #4057](https://github.com/faabio3131/nf-core-v001/actions/runs/49584498398) e governança #3458 PASS. 9.351 aprovados e 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 42/51 (82,35%). P2 de quitação de dezembro em janeiro corrigido na candidata T25, ainda fora da main. Seguir docs/NFCORE_T25_PAYROLL_EVENTS.md em feat/nfcore-t25-payroll-events. T26 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — T23 DONE_CERTIFIED_INTERNAL • T24 IMPLEMENTED_NOT_CERTIFIED.** #694 3d738e5259ba0fc3b60425806803fde89077698d → 2bbc8bdb329686136a0eecda4371f1d873e8ec44 sem diferença de arquivos. CI #4054, governança #3455, T2 #1934 PASS. [Pós #4055](https://github.com/faabio3131/nf-core-v001/actions/runs/49571329540) e governança #3456 PASS. 9.295 aprovados e 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 41/51 (80,39%), ERP 18/18. Seguir docs/NFCORE_T24_MONTHLY_PAYROLL.md em feat/nfcore-t24-monthly-payroll. T25 e H01 bloqueadas. Sem deploy.

Histórico pré-merge de 15/12/2026 · feat/nfcore-t23-payroll-foundation · base c4819ff5c8282e66de0eeffabc01b25f0461fa29 · IMPLEMENTED_NOT_CERTIFIED

A [ERP-15](NFCORE_ERP15_HANDOFF.md) fechou a trilha interna. As 18 entregas não equivalem à homologação dos fornecedores. Permanecem os limites de sandbox, layouts sintéticos e quotas por processo. A auditoria independente global fica para o final da V1.

## Primeiro incremento

Os serviços tributários já consomem valores agregados da folha. Preservar os consumidores atuais de Fator R e comparação anual até T24. Nenhum cadastro de DP foi identificado nos módulos pesquisados. O domínio em src/kordena_fiscal/domain/payroll.py reutiliza ExecutionScope.identity_material. A referência de trabalhador é opaca. O identificador de contrato é único dentro do conjunto de vínculos desse trabalhador. A correlação de uma requisição não altera a partição.

Modelo interno proposto para CLT, sócio com pró-labore, RPA, intermitente, aprendiz e estágio. Horas, comissão e componente fixo são dimensões combináveis. Datas de início e fim inclusivas. Não inferir enquadramento legal, códigos do eSocial, incidências ou permissões a partir dessas categorias.

Executar PYTHONPATH=src python -m pytest tests/test_t23_payroll.py. Conferir vínculos simultâneos, datas, referências repetidas, partição por host, tenant, unidade e ambiente. A verificação de domínio não substitui autorização ou RLS.

## Histórico de entrega interna de 15/12/2026

[PR #694](https://github.com/faabio3131/nf-core-v001/pull/694), incremento sobre a93c6224529bf17f60abcc79d2c414ca0b1981e7. Para o SHA final, resultados e links de CI consultar a PR. A CI #4053 cobre apenas o primeiro incremento. Sem merge, deploy ou migration produtiva. T23 segue em execução na Master até a integração autorizada e o pós-merge. T24 e H01 permanecem bloqueadas.

### Operação em homologação interna

No Portal, abrir Configuração → Unidades → Folha de pagamento. Selecionar a unidade e consultar. Cadastrar o trabalhador por código interno e nome, depois um ou mais vínculos com vigência e componentes de remuneração. Rubricas do empregador têm código próprio e natureza da Tabela 03. O cadastro cobre a fundação de DP. Documentos pessoais, valores de folha, incidências, cálculo e geração de eventos externos não são insumos destes formulários.

GET e POST /v1/portal/payroll?unit_id=... reutilizam sessão, autorização por unidade e projeção do executor. A permissão payroll.manage fica restrita a OWNER. Exigir CSRF na escrita e confirmação recente quando MFA está configurado. O servidor fixa o host e homologação. Na escrita usar revision zero para criar, revisão corrente para alterar e somente category, code e revision para arquivar. A exclusão lógica preserva o histórico e impede reutilizar o código. Conflitos retornam 409. Reconsultar antes de decidir sobre nova alteração. Não transferir vínculo a outro titular nem arquivar trabalhador com vínculo ainda cadastrado.

### Banco e reversão

O esquema de DP tem versão 1 própria, opcional, no mesmo PostgresFiscalDatabase. Não modifica o histórico global v23. Em banco descartável com administrador de migration, criar um papel dedicado NOLOGIN NOSUPERUSER NOBYPASSRLS sem associações e permitir SET ROLE à conexão de aplicação. Usar o mesmo search_path controlado para instalação e consumo. Chamar explicitamente database.initialize_payroll(role) e configurar NFCORE_PAYROLL_RUNTIME_ROLE com esse nome para o executor. Não executar DDL na inicialização Web. Nenhuma configuração foi aplicada em ambiente compartilhado.

A migration transacional carrega fm_dp_nature, fm_dp_version e fm_dp_history. O histórico registra autor, correlação, data e revisões imutáveis sob RLS por host, empresa, unidade e ambiente. O papel de execução só lê o catálogo e acrescenta revisões. Escritas usam trava transacional por partição e versão esperada. Para suspender o módulo retirar a configuração do papel e reiniciar o consumidor no ambiente autorizado. Preservar tabelas e evidências. A consulta retorna o conjunto atual da unidade sem paginação. Avaliar volume antes de uma implantação externa.

### Proveniência e aceite

[Tabela 03, eSocial S-1.3 NT 08/2026](https://www.gov.br/esocial/pt-br/documentacao-tecnica/leiautes-esocial-versao-s-1-3-nt-08-2026/tabelas.html). O catálogo guarda código, título e vigência em 216 registros, incluindo períodos históricos. Não representa o envio do S-1010. O importador scripts/import_t23.py recebe o arquivo HTML baixado do endereço registrado em runtime/official/esocial03.json e valida SHA-256. Comparar sua saída com o JSON versionado. Atualizações exigem revisão da fonte, hash e migration.

Com NFCORE_TEST_POSTGRES_DSN descartável executar pytest tests/test_t23_payroll.py tests/test_t23_department.py e npx playwright test t23_payroll. Foram aprovados localmente 29 casos Python e três jornadas de navegador. Duas usam respostas controladas para 390 e 1280 px. A terceira usa sessão HTTPS, executor do Portal e PostgreSQL isolado para criar, editar, trocar unidade e arquivar. O restante da regressão depende da CI integral do mesmo SHA. A homologação eSocial e a autorização de produção seguem separadas.
