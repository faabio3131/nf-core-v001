# T31 · Auditoria antes do fechamento

16/12/2026 · feat/nfcore-t31 · base main 69fa95a989303b82e4b0b88f34fe7302e7e05e91. Master, linha 36. Homologação interna.

**CURRENT — 16/12/2026 — T33 DONE_CERTIFIED_INTERNAL • Cronograma interno 51/51.** [PR #704](https://github.com/faabio3131/nf-core-v001/pull/704) feat/nfcore-t33 em e6b0dfa97d3012fc82ce615fd31de55515c9ab44 → main 10330c57b6c79394facbc438c8f7e11c73cfd436. Árvore idêntica ecb699c4e43c32ab9bb762baf9efb239a16eb55c. Na candidata passaram [CI #4094](https://github.com/faabio3131/nf-core-v001/actions/runs/49935381772), [governança #3495](https://github.com/faabio3131/nf-core-v001/actions/runs/49935381768), [T2 #1976](https://github.com/faabio3131/nf-core-v001/actions/runs/49935381739) e [XSD #18](https://github.com/faabio3131/nf-core-v001/actions/runs/49935381900). Passaram [CI pós-merge #4095](https://github.com/faabio3131/nf-core-v001/actions/runs/49948159257) e [governança #3496](https://github.com/faabio3131/nf-core-v001/actions/runs/49948159705) neste SHA. Python 9.394 aprovados e 1 ignorado por exigir PostgreSQL na composição de produção. Playwright 141 aprovados. Master 33/33 + ERP 18/18. Homologações externas 0/6. Próxima etapa acordada é a auditoria independente integral pelo Claude Code, seguida do tratamento dos achados antes da expansão nacional. Sem liberação comercial. Sem monitoramento automático, deploy ou operações reais.

**HISTÓRICO — 16/12/2026 — T32 DONE_CERTIFIED_INTERNAL • T33 IMPLEMENTED_NOT_CERTIFIED.** [PR #703](https://github.com/faabio3131/nf-core-v001/pull/703) feat/nfcore-t32 em 3b73d08ad23c2b80934391c8e13ec59ba66ed819 → main 8b1938fb56800a19c803d3e2d26bb3c9b132b5a5, base 241fb0c93eb2841b6be063f5fa2b681ad9e1a36b. Árvore idêntica à candidata. [CI #4092](https://github.com/faabio3131/nf-core-v001/actions/runs/49902487487) aprovada na segunda tentativa após falha do Docker Hub, governança #3493 e T2 #1975 aprovadas. Na candidata, Python 9.392 aprovados e 1 skip por dependência de PostgreSQL na composição produtiva, Playwright 139 aprovados. [CI pós-merge #4093](https://github.com/faabio3131/nf-core-v001/actions/runs/49925577834) e [governança #3494](https://github.com/faabio3131/nf-core-v001/actions/runs/49925577714) aprovadas na main com os mesmos totais. Master 50/51 (98,04%), ERP 18/18. T33 em feat/nfcore-t33 a partir de 8b1938fb. Ver docs/NFCORE_T33_FOLHA.md. Próximos passos incluem CI, XSD, governança, T2 efetiva e autorização específica de merge. Sem monitoramento automático, deploy ou operações reais.

**HISTÓRICO — 16/12/2026 — T31 DONE_CERTIFIED_INTERNAL • T32 IMPLEMENTED_NOT_CERTIFIED.** [PR #702](https://github.com/faabio3131/nf-core-v001/pull/702) feat/nfcore-t31 em 4e41d93ec89018429290d332f65fd0e7da73625a → main 241fb0c93eb2841b6be063f5fa2b681ad9e1a36b, sem diferenças de arquivos. CI #4090, governança #3491 e T2 efetiva #1974 aprovadas na candidata. Python 9.385 aprovados e 1 skip por dependência de PostgreSQL na composição produtiva, Playwright 138 aprovados. [CI pós-merge #4091](https://github.com/faabio3131/nf-core-v001/actions/runs/49885141074) e [governança #3492](https://github.com/faabio3131/nf-core-v001/actions/runs/49885141195) aprovadas na main. Mesmos totais de testes da candidata. Master 49/51 (96,08%), ERP 18/18. T32 em feat/nfcore-t32, base 241fb0c9. Auditoria da CPP e RAT/FAP da folha ordinária de 2026, atualização SELIC, ledger simulado e dossiê contábil. Ver docs/NFCORE_T32_AUDITORIA_INSS.md. Exigir CI, governança, T2 efetiva e autorização específica antes do merge. T33 bloqueada. Sem monitoramento automático, deploy, transmissão ou pagamento.

## Operação

No Portal, abra Ponto e benefícios, selecione o JSON da folha T24 com ou sem ponto e, opcionalmente, o AFD sintético da T30. Clique em Conferir ponto e benefícios. Confira a competência, os alertas e as lacunas antes de confirmar. Substituir arquivos invalida a confirmação. A análise ocorre na consulta, sem agenda nem mensagem externa.

A propriedade opcional `review` do JSON mensal acompanha apenas a prévia. Exemplo sintético para uma empresa aberta em janeiro e com um estabelecimento, a complementar com o fechamento T24 de janeiro de 2026.

```json
{
  "review": {
    "esocial": {"competence":"2026-01-01","deadline":"2026-02-10","review":"controle1"},
    "factor_r": {
      "scope":"reviewed_single_establishment","review":"livro1","uf":"SP",
      "opened_month":"2026-01-01","prior":[],
      "months":[{"competence":"2026-01-01","trade":0,"services":1000000,"evidence":"livro1"}]
    }
  }
}
```

O prazo do exemplo é fictício. Se houver recibo revisado, informe a referência em `review.esocial.receipt`. O servidor não consulta o governo. O campo `factor_r` segue o contrato T24 em centavos, com histórico completo até a competência. Ausência de blocos gera análise parcial. Escopo, competência ou dados inválidos impedem a prévia.

## Critérios e limites

- ZERO_PAY aponta bruto zero por vínculo remunerado na prévia, inclusive se outro vínculo tiver remuneração. Não infere irregularidade de um mês sem movimento.
- UNUSUAL_OVERTIME avalia minutos de HE por vínculo e revisão. Usa até seis competências anteriores da unidade, mediana mais o maior entre 120 minutos e três desvios absolutos medianos. O limite máximo e a referência com menos de três amostras são 2.400 min. Estes parâmetros internos exigem calibração em homologação.
- ESOCIAL_RISK sinaliza prazo informado vencido ou a até três dias corridos, pelo relógio do servidor em São Paulo, sem referência de recibo declarada. A janela interna não determina multa ou validade do recibo.
- LOW_FACTOR_R sinaliza razão inferior ao limiar canônico de 28% na competência ou na janela seguinte. Reutiliza o caixa comprovado da T24, as receitas revisadas e a janela do Simples, inclusive a transição de 2027. Não simula DAS. A projeção sem histórico é indicada como indisponível.

O Core Cognitivo gera fatos e ações locais com referência de evidência derivada do digest da folha, histórico, data e revisão. Análise estatística e regras determinísticas, sem LLM externo. A aprovação humana e as validações do domínio continuam independentes. A auditoria não aprova nem altera valores e não é uma trava obrigatória de outras APIs.

## Integração e verificação

POST em `/v1/portal/payroll/monthly/audit` ou `afd-audit`, com unit_id, revisão opcional no nível superior e corpo da respectiva prévia. Mesmas autoridades de sessão, payroll.manage, step-up, CSRF, homologação, RLS e trava da folha. Sem migration. A confirmação preserva close-reviewed ou afd-close com o digest canônico. Nenhum arquivo bancário, recibo ou pagamento é enviado.

Testes de regressão em tests/test_t31_audit.py e tests/e2e/t29_obligations.spec.js. Conferir as quatro anomalias, igualdade em 28%, queda projetada de 30% para 25%, histórico, ausência de escrita, autorização, AFD e troca de arquivo. Reversão por revert da mudança conjunta de Portal e API, sem transformação de dados.

## Sequência aprovada

T31 certificada internamente e T32 liberada para construção em 16/12/2026. Após T33, auditoria integral independente pelo Claude Code, correção dos achados e certificação interna. Tratar H01–H06 e cobertura nacional na sequência, preservando as pendências externas separadas. Nenhuma etapa autoriza deploy ou lançamento comercial.

Validação local da candidata em 16/12/2026 com PostgreSQL isolado e dados sintéticos. Passaram 557 testes Python de folha e Simples, 32 de frontend, 6 E2E HTTPS, Ruff, Mypy, lint, typecheck e build. CI da candidata aprovada.
