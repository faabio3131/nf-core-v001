# T26 — Convenção coletiva e dissídio retroativo

> **CURRENT — 15/12/2026 — T26 DONE_CERTIFIED_INTERNAL • T27 IMPLEMENTED_NOT_CERTIFIED.** #697 26033b0015736f9449a91b95b9abced4b927dbac → 6f0a916004d1c9dcf2528758dc55e2cc4f444654 sem diferença de arquivos. CI #4062, governança #3463, T2 #1944 PASS. [Pós #4063](https://github.com/faabio3131/nf-core-v001/actions/runs/49630230903) e governança #3464 PASS. 9.430 aprovados, 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 44/51 (86,27%). T27 em feat/nfcore-t27-provisions, ver docs/NFCORE_T27_PAYROLL_PROVISIONS.md. T28 e H01 bloqueadas. Sem deploy.

Histórico de implementação · 15/12/2026 · feat/nfcore-t26-cct-retro · base 79cf27dd7eab0ccdcbc465ec262a11219bd8581c · IMPLEMENTED_NOT_CERTIFIED

## Escopo e procedimento

O DP valida o instrumento, o sindicato, a categoria, o enquadramento dos contratos CLT, as competências integrais de 2026 e as incidências. A T23 não determina filiação. A lista revisada acompanha o instrumento em cada fechamento, sem inferência por cargo. O SHA-256 declarado identifica o documento externo, que permanece sob guarda do DP. Não há busca automática nem validação da autenticidade da convenção.

1. Em homologação isolada, reaplicar initialize_payroll(role) com a autoridade de migração da T23. A tabela fm_dp_collective usa RLS forçada e somente SELECT/INSERT para o runtime. Implantar o esquema antes da leitura de adiantamentos pela T25. Para reverter, voltar ao código anterior preservando o histórico e suspender novas liquidações até reconciliação dos complementos.
2. Confirmar as folhas T24 fechadas, as revisões T23 e os eventos T25 já emitidos. Conciliar previamente férias e 13º para não computar valores também lançados em rubricas mensais. Usar sessão autorizada do Portal com payroll.manage, unidade habilitada, confirmação recente quando exigida e cabeçalho CSRF.
3. POST /v1/portal/payroll/collective/preview?unit_id=unit recebe o exemplo sintético abaixo. increase_bps em pontos-base, valores em centavos. A base dos eventos pode ser salary, variable_average ou both. O período inclui os dois extremos.

```json
{"agreement":{"instrument":"CCT-26","kind":"cct","category":"retail","union":"local","review":"dp","document_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","start":"2026-01-01","end":"2026-02-01","settlement":"2026-03-01","increase_bps":1000,"contracts":["C"],"components":["fixed"],"event_basis":"salary"}}
```

4. Comparar months, events e totals. Enviar o mesmo objeto com preview_digest igual ao digest da prévia para POST /v1/portal/payroll/collective/close?unit_id=unit. A transação recalcula os dados sob trava da unidade. Uma alteração de fonte exige nova prévia. Repetir o pedido idêntico devolve o fechamento original. O registro guarda ator, correlação, referências e diferenças. Nenhuma folha original é substituída.
5. Conferir respostas 409 em caso de competência ausente, conflito de instrumento ou sobreposição de trabalhador. Remeter rescisões e adiantamentos com segunda parcela fora do intervalo já emitida para revisão. Se a segunda parcela ainda não foi emitida, a T25 passa a considerar o complemento fechado da primeira. Não reabrir fontes sem reconciliar os complementos já fechados.

## Critérios e evidência

Reajuste percentual positivo de bases selecionadas, com reprocessamento T24 de horas, adicionais, DSR e retenções do trabalhador considerando seus demais vínculos. As diferenças de férias e gratificação usam o motor T25. O adiantamento não integra o bruto duas vezes. A referência por competência é mantida separada da liquidação conforme a estrutura de [períodos anteriores do eSocial](https://www.gov.br/esocial/pt-br/empresas/perguntas-frequentes/perguntas-frequentes-producao-empresas-e-ambiente-de-testes).

Dois meses de R$ 2.000 reajustados em 10% geram R$ 400 de diferença, R$ 36 de INSS, R$ 364 líquidos e R$ 547,20 de custo total nas condições sintéticas de tests/test_t26_collective.py. Férias de R$ 3.000 geram R$ 300 mais R$ 100 de terço. Com duas parcelas de 13º, o acréscimo de R$ 150 no adiantamento é abatido do reajuste anual de R$ 300.

Com NFCORE_TEST_POSTGRES_DSN apontando para banco descartável, executar python -m pytest -o addopts='' -q tests/test_t2[3456]*.py tests/test_portal_error_codes_translated.py. Resultado local de 165 testes aprovados, Ruff e Mypy aprovados. Verificar CI, governança e T2 no HEAD da PR. Exigir autorização específica para integrar e certificar antes de T27.

## Limites

Simulação interna de diferenças segundo as incidências e tabelas T24/T25 por competência. Não efetua apuração definitiva por caixa ou RRA, pagamento, contabilização T27, alteração salarial prospectiva, retificação de guias nem transmissão. Pisos, faixas especiais, reajustes sucessivos sobrepostos, frações de mês e cláusulas fora do modelo exigem análise específica. Aceite contábil independente, UI operacional e homologação externa permanecem separados.
