# ERP-11 — Conta Azul Pro, API atual v2 e recursos /v1

> **CURRENT — 14/12/2026 — ERP-12B DONE_CERTIFIED_INTERNAL • ERP-12C IN_PROGRESS.** Protheus #686 e4186f0ee507f198c2bb4f433361981af99e7b75 → e001566215ca075dc66be5cae6008d9a148ad30a. CI #4033, governança #3437, T2 #1910, [pós #4035](https://github.com/faabio3131/nf-core-v001/actions/runs/49332597601) e governança #3439 PASS (9.035 testes). WinThor #687 a7d74d41ceb324f4deee8c2c513a481c9b46cfee → 7bee172e5901679bb08d46e2250cab92d7471f03. CI #4034, governança #3438, T2 #1909, revalidação #4036 sobre e0015662 e [pós #4037](https://github.com/faabio3131/nf-core-v001/actions/runs/49338273371) com árvore idêntica b01cb71100609ac0cb8494634f23bb3d1c362354 e governança #3440 PASS (9.095 testes). Um skip preexistente por execução. Recorte TOTVS de clientes e retorno de alias simulado. Sem pedidos reais ou deploy. Master 35/51 (68,63%), ERP 13/18. Validar separadamente feat/nfcore-erp12c-business-one e feat/nfcore-erp12c-s4hana antes de fechar SAP.

> **HISTÓRICO — 14/12/2026 — ERP-12A DONE_CERTIFIED_INTERNAL • ERP-12B IN_PROGRESS.** [#685](https://github.com/faabio3131/nf-core-v001/pull/685) integrada em `ce8dd011ca0fa39465a9cfd674c454d5fe5035ac`, candidata `af44269072270a48336d80f4b976aeaf6bf61bb0`, mesma árvore `2daa8789c4d2ffb5dbc2277f71d1ee13723b6ba5`. CI #4031, governança #3435 e T2 #1904 PASS. [CI pós #4032](https://github.com/faabio3131/nf-core-v001/actions/runs/49319927081) e governança #3436 PASS. Python 8.818 PASS, 1 skip preexistente fora do Odoo, frontend 32, SDK 3, Playwright 128 (8.981 PASS). Imagens, segurança, restore e readiness PASS. Master 34/51 (66,67%), ERP 12/18. Odoo limitado ao sandbox. ERP-12B em duas PRs independentes, branches `feat/nfcore-erp12b-protheus` e `feat/nfcore-erp12b-winthor`. Acompanhar os dois HEADs. ERP-12C bloqueada. Sem deploy.

> **HISTÓRICO — 14/12/2026 — ERP-11 DONE_CERTIFIED_INTERNAL • ERP-12A Odoo IN_PROGRESS.** [#684](https://github.com/faabio3131/nf-core-v001/pull/684) integrada na main `41f65c463e23cb72dfe1d1db81a6da1c34e17161` a partir de `ba0cf0035c5e89ba70b0510f026c0517c92c67b5`, árvore idêntica `bc73a599d01370dd6f763f7ae3d92195760c0d0a`. CI #4029, governança #3433 e T2 efetiva #1901 PASS. [CI pós #4030](https://github.com/faabio3131/nf-core-v001/actions/runs/49308420650) e governança #3434 SUCCESS. Python 8.771 PASS e 1 skip preexistente fora da Conta Azul, frontend 32, SDK 3 e Playwright 128 (8.934 PASS). Segurança, imagens, restore e readiness PASS. Master 33/51 (64,71%), ERP 11/18. Conta Azul limitada ao escopo documentado, homologação externa pendente. Branch `feat/nfcore-erp12a-odoo19`. Sem deploy. ERP-12B bloqueada.

Histórico pré-merge de 14/12/2026 · PR #684 · IN_PROGRESS · branch `feat/nfcore-erp11-conta-azul-v1`

A ERP-10 foi integrada na #683 em `e4071a7a342e0c000405a086df5f020ff55c380b`. CI pós #4026 e governança #3430 PASS. Master 32/51, ERP 10/18. Sem deploy.

## Decisão e impacto

O fluxo interno cobre um recurso por UUID e revisão de autorização. A origem api-v2.contaazul.com usa caminhos /v1. A API legada não é aceita. A autoridade de instalação existente vincula host, tenant, unidade, ambiente, conta, CNPJ, filial, versão do segredo e operação. Mudanças exigem sessão, MFA, CSRF, permissão, auditoria e CAS. Nenhuma rota, migration, emissão ou operação produtiva.

1. O manifesto ERP-03 fixa o extrato documental em erp_contracts/contaazul-v1-reviewed-subset.json. A [consulta por ID](https://developers.contaazul.com/open-api-docs/open-api-inventory/v1/retornarprodutoporid) exige identidade coincidente, ATIVO, SKU, nome e unidade fiscal. NCM é apenas evidência. Dados ambíguos exigem revisão.
2. A [autorização](https://developers.contaazul.com/requestingcode) usa state de uso único por instalação e revisão, válido por cinco minutos. A [troca](https://developers.contaazul.com/changecode) e a [renovação](https://developers.contaazul.com/renewingaccesstoken) usam transporte injetado. A verificação de identidade e a rotação atômica do par no cofre são obrigações da porta verify_and_rotate. Uma tentativa incerta exige reconciliação. Nenhum token nas receipts.
3. O gateway ERP-04 verifica escopos, vínculo, revisão, identidade S2S e destino. O simulador recebe apenas a URL e o corpo permitido. ERP-02 valida os fatos e ERP-06 persiste inbox/outbox com replay. Uma leitura recusada não cria entrega.
4. O [retorno PATCH](https://developers.contaazul.com/open-api-docs/open-api-inventory/v1/atualizarprodutoparcialmente) é limitado ao nome no simulador. Exige aprovação específica dos hashes do estado anterior e do corpo. Consumo durável antes da escrita. Após timeout, consultar o produto e comparar. Se divergente, revisar e obter nova aprovação, sem repetir a escrita. Nunca enviar o código NCM como ID.

## Fatos comerciais e recuperação

- Pessoas exigem registro ativo, perfil explícito e CPF ou CNPJ validado pelo contrato canônico.
- Vendas exigem vínculo com cliente, competência, BRL comprovado, itens físicos e unidades verificadas. A soma das linhas deve coincidir com o bruto e com o líquido ajustado. Página parcial, tributos não conciliados e cancelamento bloqueiam a projeção.
- Recebimento exige parcela quitada e conciliada, uma baixa, vínculo ao evento e à venda faturada, data e instante comprovados. A data sem horário não gera instante artificial.
- O catálogo compara duas varreduras internas completas e ordenadas por página, sem avançar marcador global ou inferir exclusão. Mudança de ordem, quantidade, conteúdo ou duplicidade exige nova leitura. A regressão de páginas invertidas foi corrigida após falha local.
- O extrato versionado contém as fontes oficiais e os endpoints. As evidências complementares são supridas pela composição interna. Não há polling ativo, webhook, autorização de rede real ou sincronização em massa. Cada concessão autoriza uma operação e um UUID exatos.

## Evidência e limites

A CI #4027 falhou no Ruff por duas linhas em branco, corrigidas. Reproduzir com Ruff, Mypy e pytest em tests/contracts/test_contaazul_v1.py e tests/contracts/test_erp_credentials.py com NFCORE_TEST_POSTGRES_DSN isolado. SQLite local e contratos de credenciais tiveram 158 PASS, 36 casos PostgreSQL aguardam CI. Consultar o HEAD e a última execução na [PR](https://github.com/faabio3131/nf-core-v001/pull/684).

Sem prova de sincronização externa ou espelho fiscal. A composição de transporte e cofre para provedor real, identidade externa, plano e consentimento reais, TLS e concorrência no fornecedor permanecem sem homologação. Não promover o resultado do simulador a efeito real. A revisão de cobertura, T2 efetiva, aprovação de merge para o SHA da ERP-11 e CI pós-merge seguem pendentes. ERP-12A bloqueada.
