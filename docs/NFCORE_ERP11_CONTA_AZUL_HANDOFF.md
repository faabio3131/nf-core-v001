# ERP-11 — Conta Azul v1

14/12/2026 · PR #684 · IN_PROGRESS · branch `feat/nfcore-erp11-conta-azul-v1`

A ERP-10 foi integrada na #683 em `e4071a7a342e0c000405a086df5f020ff55c380b`. CI pós #4026 e governança #3430 PASS. Master 32/51, ERP 10/18. Sem deploy.

## Decisão e impacto

O fluxo interno cobre um produto identificado por UUID por configuração. A autoridade de instalação existente vincula host, tenant, unidade, ambiente, conta, CNPJ, filial, versão do segredo e operação. Mudanças exigem sessão, MFA, CSRF, permissão, auditoria e CAS. Nenhuma rota, migration, emissão ou operação produtiva.

1. O manifesto ERP-03 fixa o extrato documental em erp_contracts/contaazul-v1-reviewed-subset.json. A [consulta por ID](https://developers.contaazul.com/open-api-docs/open-api-inventory/v1/retornarprodutoporid) exige identidade coincidente, ATIVO, SKU, nome e unidade fiscal. NCM é apenas evidência. Dados ambíguos exigem revisão.
2. A [autorização](https://developers.contaazul.com/requestingcode) usa state de uso único por instalação e revisão, válido por cinco minutos. A [troca](https://developers.contaazul.com/changecode) e a [renovação](https://developers.contaazul.com/renewingaccesstoken) usam transporte injetado. A verificação de identidade e a rotação atômica do par no cofre são obrigações da porta verify_and_rotate. Uma tentativa incerta exige reconciliação. Nenhum token nas receipts.
3. O gateway ERP-04 verifica escopos, vínculo, revisão, identidade S2S e destino. O simulador recebe apenas a URL e o corpo permitido. ERP-02 valida os fatos e ERP-06 persiste inbox/outbox com replay. Uma leitura recusada não cria entrega.
4. O [retorno PATCH](https://developers.contaazul.com/open-api-docs/open-api-inventory/v1/atualizarprodutoparcialmente) é limitado ao nome no simulador. Exige aprovação específica dos hashes do estado anterior e do corpo. Consumo durável antes da escrita. Após timeout, consultar o produto e comparar. Se divergente, revisar e obter nova aprovação, sem repetir a escrita. Nunca enviar o código NCM como ID.

## Evidência e limites

A CI #4027 falhou no Ruff por duas linhas em branco, corrigidas. Reproduzir com Ruff, Mypy e pytest em tests/contracts/test_contaazul_v1.py e tests/contracts/test_erp_credentials.py com NFCORE_TEST_POSTGRES_DSN isolado. SQLite local e contratos de credenciais tiveram 137 PASS, 33 casos PostgreSQL aguardam CI. Consultar o HEAD e a última execução na [PR](https://github.com/faabio3131/nf-core-v001/pull/684).

Sem prova de sincronização de catálogo completo, vendas, pessoas, financeiro ou espelho fiscal. A composição de transporte e cofre para provedor real, identidade externa, plano e consentimento reais, TLS e concorrência no fornecedor permanecem sem homologação. Não promover o resultado do simulador a efeito real. A revisão de cobertura, T2 efetiva, aprovação de merge para o SHA da ERP-11 e CI pós-merge seguem pendentes. ERP-12A bloqueada.
