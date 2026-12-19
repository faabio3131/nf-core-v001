# T27 — Provisões de pessoal e rateio por centro de custo

15/12/2026 · feat/nfcore-t27-provisions · base 6f0a916004d1c9dcf2528758dc55e2cc4f444654 · DONE_CERTIFIED_INTERNAL

## Operação interna

1. Em banco de homologação isolado, reaplicar initialize_payroll(role) da T23. A tabela fm_dp_provisions exige RLS e preserva revisões por tenant, unidade e ambiente. O runtime usa SELECT e INSERT. Não há criação de tabelas pela API. Para interromper, suspender fechamentos e simulações dependentes, manter os registros e reconciliar os saldos antes de retomar. Não usar uma versão anterior para simular Lucro Real ignorando provisões existentes.
2. Fechar a folha T24 em ordem desde janeiro de 2026, inclusive meses sem movimento. Revisar T25 e T26. O DP confirma que os valores de férias, gratificação anual e complementos tratados aqui estão fora das rubricas T24. O saldo salarial e demais parcelas fora do escopo de férias e 13º requerem conciliação separada. Não somar a DRE de pessoal novamente ao resultado contábil de entrada.
3. Usar sessão autorizada com payroll.manage, unidade do Portal, confirmação recente conforme configuração e CSRF nas escritas. GET /v1/portal/payroll/provisions?unit_id=unit lista a última revisão, saldos e estado por mês. Para simular, enviar POST /v1/portal/payroll/provisions/preview?unit_id=unit com dados sintéticos como estes.

```json
{"competence":"2026-01-01","revision":0,"review":"dp","basis":"payroll_excludes_events_and_supplements","assignments":[{"contract":"C","centers":{"FAB":6000,"ADM":4000}}]}
```

4. Confirmar a distribuição de todos os vínculos e complementos em pontos-base, totalizando 10.000 por contrato. Informar absences, excluded_bonus e excluded_vacation quando aplicáveis. A abertura de férias em janeiro admite opening com contract, center, kind vacation, principal, third, fgts, cpp, rat e third_party em centavos. Ausência de abertura indica saldo inicial zero. Os códigos de centro são referências revisadas pelo DP.
5. Enviar o mesmo corpo e preview_digest igual ao digest retornado para POST /v1/portal/payroll/provisions/close?unit_id=unit. A transação usa a trava T23 e recalcula as fontes. Reenvio idêntico recupera o registro. Uma revisão incrementa o número, preserva ator e correlação e invalida meses posteriores. Refazer desde o primeiro mês com status reconcile. PROVISION_CCT_STALE requer conciliação da fonte T26 com a revisão T24.
6. POST /v1/portal/payroll/monthly/lucro-real aplica automaticamente as diferenças na simulação T11 quando existe livro T27. Exige cadeia atual até o fim do trimestre. Conferir a soma de dre_by_cost_center contra payroll_expense. Sem livro T27, a simulação T24 anterior continua disponível. Não altera caixa do Fator R.

## Convenções internas e validação

A provisão usa remuneração bruta mensal elegível com diferenças T26 por referência, fração mensal a partir de 15 dias de vínculo, faltas revisadas, terço de férias, FGTS e encargos patronais segundo os parâmetros T24. Arredondamento por componente mensal. Rateio pelo maior resto com desempate por código. A baixa proporcional usa o saldo no centro original, mesmo após transferência. A rescisão baixa o saldo remanescente. Na segunda parcela do 13º a despesa considera o benefício anual integral uma vez. O adiantamento isolado e seu complemento não antecipam a despesa. O complemento salarial entra na liquidação. A DRE soma folha, eventos e complementos mais constituições menos estornos.

Com remuneração de R$ 2.000, a referência sintética verifica R$ 166,67 de provisão mensal de 13º e R$ 166,67 de férias mais R$ 55,56 de terço antes dos encargos. O teste de transferência reconcilia o centro inicial após a baixa. O de adiantamento elimina duplicação de R$ 162 no cenário de dissídio. Ver tests/test_t27_provisions.py.

Executar com NFCORE_TEST_POSTGRES_DSN descartável e PYTHONPATH=src. Em 15/12, python -m pytest -o addopts='' -q tests/test_t2[34567]*.py tests/test_portal_error_codes_translated.py passou em 190 casos, Ruff e Mypy aprovados. Conferir CI e governança da PR antes do merge autorizado e da certificação pós-merge. T28 autorizada após a CI pós-merge aprovada.

Escopo de simulação interna de 2026 para estabelecimento único. Não substitui revisão de bases variáveis, admissões parciais, regimes especiais, saldos iniciais ou ajustes fiscais pelo contador. A DRE cobre pessoal. Não realiza escrituração externa, pagamento, envio fiscal ou deploy. Homologação contábil e auditoria independente permanecem pendentes.

## Certificação interna pós-merge

> **CURRENT — 15/12/2026 — T27 DONE_CERTIFIED_INTERNAL • T28 EM PREPARAÇÃO.** #698 integrada em `84e456249384228e4fc66d9c5f6a9d4c1d933fa8`, árvore sem diferenças da candidata `ffb84f0a3021ce5b2107cb9e73e54ba37439876c`. CI #4064, governança #3465, completude #1945 e pós-merge #4065/governança #3466 PASS. 9.287 Python PASS, 1 skip, 133 Playwright PASS. Master 45/51 (88,24%), ERP 18/18; XLSX a reconciliar. T28 Motor eSocial (XSD + Sandbox) autorizada; T29 e H01 bloqueadas. Sem deploy.

[CI #4065](https://github.com/faabio3131/nf-core-v001/actions/runs/49645050570) · [Governança #3466](https://github.com/faabio3131/nf-core-v001/actions/runs/49645050508). A homologação contábil externa permanece pendente.
