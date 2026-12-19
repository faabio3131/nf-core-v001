# T24 — Motor mensal e integração fiscal

> **CURRENT — 15/12/2026 — T26 DONE_CERTIFIED_INTERNAL • T27 IMPLEMENTED_NOT_CERTIFIED.** #697 26033b0015736f9449a91b95b9abced4b927dbac → 6f0a916004d1c9dcf2528758dc55e2cc4f444654 sem diferença de arquivos. CI #4062, governança #3463, T2 #1944 PASS. [Pós #4063](https://github.com/faabio3131/nf-core-v001/actions/runs/49630230903) e governança #3464 PASS. 9.430 aprovados, 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 44/51 (86,27%). T27 em feat/nfcore-t27-provisions, ver docs/NFCORE_T27_PAYROLL_PROVISIONS.md. T28 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — T25 DONE_CERTIFIED_INTERNAL • T26 IMPLEMENTED_NOT_CERTIFIED.** #696 5a018b72cf0309fa3f7863da3a21afe4eb66092c → 79cf27dd7eab0ccdcbc465ec262a11219bd8581c sem diferença de arquivos. CI #4060, governança #3461, T2 #1943 PASS. [Pós #4061](https://github.com/faabio3131/nf-core-v001/actions/runs/49619802672) e governança #3462 PASS. 9.407 aprovados, 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 43/51 (84,31%). T26 em feat/nfcore-t26-cct-retro, ver docs/NFCORE_T26_COLLECTIVE_PAYROLL.md. T27 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — T24 DONE_CERTIFIED_INTERNAL • T25 IMPLEMENTED_NOT_CERTIFIED.** #695 114600afc1e875fb97dda4f156d330561770ea71 → 8b58d452f7cec253b519d51f3c3c8d232bdb9856 sem diferença de arquivos. CI #4056, governança #3457, T2 #1937 PASS. [Pós #4057](https://github.com/faabio3131/nf-core-v001/actions/runs/49584498398) e governança #3458 PASS. 9.351 aprovados e 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 42/51 (82,35%). P2 de quitação de dezembro em janeiro corrigido na candidata T25, ainda fora da main. Seguir docs/NFCORE_T25_PAYROLL_EVENTS.md em feat/nfcore-t25-payroll-events. T26 e H01 bloqueadas. Sem deploy.

Histórico pré-merge de 15/12/2026 · feat/nfcore-t24-monthly-payroll · base 2bbc8bdb329686136a0eecda4371f1d873e8ec44 · IMPLEMENTED_NOT_CERTIFIED

A [T23](NFCORE_T23_PAYROLL_HANDOFF.md) está certificada internamente. Para a candidata T24 consultar o HEAD e os checks na PR da branch acima. A Master conserva 41/51 até o merge autorizado e o pós-merge. T25, H01, implantação, transmissão e pagamento permanecem fora da autorização.

## Fronteira de cálculo

Célula ordinária de 2026, uma fonte pagadora e um estabelecimento por cálculo fiscal consolidado. Cada fechamento cobre todos os contratos vigentes na unidade durante a competência. Informar uma linha por contrato, as versões do trabalhador, contrato e rubrica e as referências da revisão. O responsável valida o enquadramento e as bases tributáveis. Não inferir incidências apenas pela natureza eSocial. Não usar para cálculo definitivo de casos especiais ou para homologação externa.

- Valores em centavos inteiros, alíquotas em pontos-base e FAP em décimos de milésimo. Salário fixo ou pró-labore devido no período já proporcionalizado, minutos regulares, extras, noturnos já convertidos e interseção noturna com horas extras. Para horas extras informar a taxa horária de referência com as integrações cabíveis. O adicional noturno soma o prêmio, sem repetir a hora normal.
- Comissão, adicionais tributáveis revisados, uma base de risco com adicional de 10%, 20%, 40% ou 30% e descanso sobre variáveis conforme dias úteis e repousos informados. Não somar de novo o descanso já embutido no fixo. Laudo, incidências, jornadas e parâmetros coletivos exigem validação de DP.
- INSS progressivo com truncamento por faixa, remuneração de emprego antes do contribuinte individual comum de 11%, teto compartilhado e base anterior declarada. IRRF mensal consolidado por trabalhador com dedução mais favorável, dependentes e redução de 2026. Assume pagamento mensal único da remuneração tributável. O líquido cobre as retenções INSS e IRRF do motor. Não tratar deduções legais como descontos financeiros automáticos.
- FGTS de 8% ou 2% para aprendiz. Bolsa de estágio sem FGTS e INSS neste recorte. CPP, RAT ajustado pelo FAP e terceiros usam o perfil revisado do estabelecimento. A CPP de contribuinte individual segue o perfil informado. Alíquotas especiais por lotação, regimes substitutivos heterogêneos, isenções pessoais, pagamentos fracionados e múltiplas fontes de IR exigem tratamento próprio.

## Contrato e conferência

Usar o Portal interno autenticado e os controles da T23. API restrita a payroll.manage por unidade de homologação. A tela completa de folha é T33. Os POSTs exigem CSRF. Prefixo /v1/portal/payroll/monthly e query unit_id. Não enviar tenant.

| Operação | Resultado |
|---|---|
| POST /preview | Valida e calcula sem gravar. |
| POST /close | Grava a revisão na mesma transação sob RLS. Repetir a requisição corrente é idempotente. Para revisar, enviar a revisão atual. |
| GET no prefixo | Última revisão por competência, parâmetros, memória de cálculo e projeções. |
| POST /factor-r | Recebe histórico anterior de 2025 e receitas de 2026, sem aceitar folha manual de 2026. Monta MonthFacts, delega à autoridade do Simples e entrega HistoryMonth do comparador anual. |
| POST /lucro-real | Requer Quarter T11 revisado com resultado antes da folha. Desconta uma vez as três competências e executa simulate sem sobrescrever snapshots aprovados. |

Exemplo de corpo de fechamento para o cadastro sintético dos testes, sem comprovação de liquidação.

```json
{
  "competence":"2026-01-01","revision":0,
  "terms":{"review":"rev-1","cpp_bps":2000,"rat_bps":200,"fap_10000":15000,"third_party_bps":580},
  "people":[{"worker":"W","revision":1,"dependents":0,"prior_social_base":0}],
  "pay":[{"contract":"C","revision":1,"rubric":"R","rubric_revision":1,"fixed":200000}]
}
```

O exemplo gera 200000 de bruto, 16000 de FGTS e 57600 de encargos patronais. Custo de 273600. Sem provas declaradas o valor transferido para FS é zero. Para cada quitação integral acrescentar wages_paid, fgts_paid ou cpp_paid com month (primeiro dia do mês de caixa) e evidence (referência do comprovante revisado). Não há conferência bancária automática. Datas de caixa diferentes da competência afetam somente o mês de caixa. O Fator R não inclui RAT, terceiros ou bolsa. Atestar mês sem vínculos com no_activity_review e listas vazias. Lacunas não viram zeros.

## Operação segura e evidências

Em PostgreSQL descartável repetir initialize_payroll(role) com autoridade de migration da T23. A extensão aditiva fm_dp_monthly possui chave por host, tenant, unidade, ambiente, competência e revisão. RLS obrigatória, papel restrito e histórico somente de inserção, com autor, correlação, instante e hashes. Nenhum DDL no tráfego Web. Para reversão retornar ao código anterior preservando o histórico. Não alterar o ledger global v23. Antes de uso operacional revisar retenção dos dados, volume, fechamento por empresa e evidências normativas do perfil.

Executar Ruff, Mypy e pytest tests/test_t23_payroll.py tests/test_t23_department.py tests/test_t24_payroll.py com NFCORE_TEST_POSTGRES_DSN descartável. 85 casos locais aprovados, 56 da T24. O teste de integração usa login, PostgreSQL, três competências, recolhimentos deslocados, receita, cálculo do Anexo e trimestre real pelo T11. Verificar também concorrência, revisão, replay, acesso e calendário. A CI integral remota é obrigatória.

## Referências de revisão

- [INSS, faixas de 2026](https://www.gov.br/inss/pt-br/direitos-e-deveres/inscricao-e-contribuicao/tabela-de-contribuicao-mensal/) e [manual eSocial](https://www.gov.br/esocial/pt-br/documentacao-tecnica/manuais).
- [Receita, IRPF 2026](https://www.gov.br/receitafederal/pt-br/assuntos/meu-imposto-de-renda/tabelas/2026) e [Lei 15.270](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15270.htm).
- [CLT](https://www.planalto.gov.br/ccivil_03/decreto-lei/del5452compilado.htm), [FGTS](https://www.planalto.gov.br/ccivil_03/leis/l8036consol.htm), [custeio previdenciário](https://www.planalto.gov.br/ccivil_03/leis/l8212cons.htm) e [Resolução CGSN 140](https://normas.receita.fazenda.gov.br/sijut2consulta/link.action?idAto=92278).
