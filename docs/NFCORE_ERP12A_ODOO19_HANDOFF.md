# ERP-12A — Odoo 19.0 Custom

> **CURRENT — 14/12/2026 — ERP-12B DONE_CERTIFIED_INTERNAL • ERP-12C IN_PROGRESS.** Protheus #686 e4186f0ee507f198c2bb4f433361981af99e7b75 → e001566215ca075dc66be5cae6008d9a148ad30a. CI #4033, governança #3437, T2 #1910, [pós #4035](https://github.com/faabio3131/nf-core-v001/actions/runs/49332597601) e governança #3439 PASS (9.035 testes). WinThor #687 a7d74d41ceb324f4deee8c2c513a481c9b46cfee → 7bee172e5901679bb08d46e2250cab92d7471f03. CI #4034, governança #3438, T2 #1909, revalidação #4036 sobre e0015662 e [pós #4037](https://github.com/faabio3131/nf-core-v001/actions/runs/49338273371) com árvore idêntica b01cb71100609ac0cb8494634f23bb3d1c362354 e governança #3440 PASS (9.095 testes). Um skip preexistente por execução. Recorte TOTVS de clientes e retorno de alias simulado. Sem pedidos reais ou deploy. Master 35/51 (68,63%), ERP 13/18. Validar separadamente feat/nfcore-erp12c-business-one e feat/nfcore-erp12c-s4hana antes de fechar SAP.

> **HISTÓRICO — 14/12/2026 — ERP-12A DONE_CERTIFIED_INTERNAL • ERP-12B IN_PROGRESS.** [#685](https://github.com/faabio3131/nf-core-v001/pull/685) integrada em `ce8dd011ca0fa39465a9cfd674c454d5fe5035ac`, candidata `af44269072270a48336d80f4b976aeaf6bf61bb0`, mesma árvore `2daa8789c4d2ffb5dbc2277f71d1ee13723b6ba5`. CI #4031, governança #3435 e T2 #1904 PASS. [CI pós #4032](https://github.com/faabio3131/nf-core-v001/actions/runs/49319927081) e governança #3436 PASS. Python 8.818 PASS, 1 skip preexistente fora do Odoo, frontend 32, SDK 3, Playwright 128 (8.981 PASS). Imagens, segurança, restore e readiness PASS. Master 34/51 (66,67%), ERP 12/18. Odoo limitado ao sandbox. ERP-12B em duas PRs independentes, branches `feat/nfcore-erp12b-protheus` e `feat/nfcore-erp12b-winthor`. Acompanhar os dois HEADs. ERP-12C bloqueada. Sem deploy.

Histórico pré-merge de 14/12/2026 · IMPLEMENTED_NOT_CERTIFIED · branch feat/nfcore-erp12a-odoo19 · main 41f65c463e23cb72dfe1d1db81a6da1c34e17161

## Contrato e limites

A ERP-11 foi certificada internamente na #684. A Master registra 33/51 e 11/18 ERP. A ERP-12B exige fechamento da ERP-12A.

O alvo aprovado no inventário ERP-01 é [JSON-2](https://www.odoo.com/documentation/19.0/developer/reference/external_api.html) com [localização brasileira](https://www.odoo.com/documentation/19.0/applications/finance/fiscal_localizations/brazil.html). A instalação fixa banco, domínio hospedado em odoo.com, empresa, CNPJ, edição, módulos e SHA-256 do extrato de /doc. Os campos do manifesto são requisitos da instalação. Devem ser confirmados no banco de homologação. l10n_br_reports depende do uso contábil. Sem Avalara ou RPC legado.

## Fluxo

1. A autoridade existente exige sessão, permissão, CSRF, MFA, versão esperada, auditoria e vínculo canônico. O gateway ERP-04 verifica workload, destino, consentimento e revisão do cofre. O cabeçalho Authorization usa Bearer. No simulador o banco é argumento explícito equivalente a X-Odoo-Database. O transporte interno nunca recebe a chave.
2. A leitura por ID limita allowed_company_ids e verifica identidade em cada operação. Empresa brasileira, parceiro, produto e venda entram no contrato ERP-02 e na inbox/outbox ERP-06. Linhas de venda exigem evidência da mesma instalação, perfil e pedido. Valores divergentes, descontos ou tributos não suportados, moeda diferente de BRL e registros compartilhados exigem revisão. Sem recálculo fiscal.
3. O retorno interno permite apenas default_code de produto, com autorização vinculada aos hashes da leitura e corpo. A aprovação é consumida antes da chamada simulada. Após timeout, reler e comparar. Na dúvida, reconciliar antes de nova aprovação. A credencial de leitura nunca é enviada para escrita externa.

## Verificação

Ruff e Mypy passaram nos arquivos alterados. Regressão local em tests/contracts/test_contaazul_v1.py e tests/contracts/test_erp_credentials.py com 185 PASS e 56 casos PostgreSQL reservados à CI. Testes Odoo incluem recusa de edição, versão, módulo, domínio, empresa, escopo, documento alterado, revogação, duplicidade, falha HTTP, replay e timeout. Conferir a execução mais recente da PR para o resultado PostgreSQL.

Homologação externa pendente com administrador Odoo para validar API habilitada, permissões, módulos, /doc, respostas, concorrência e efeitos reais. Sem ativação de transporte real, emissão fiscal, instalação de módulos, credenciais reais, migrations ou deploy. Exigir T2, autorização no SHA, CI pós-merge e atualização da Master.
