# T33 · Folha e departamento pessoal

**CURRENT — 16/12/2026 — T33 DONE_CERTIFIED_INTERNAL • Cronograma interno 51/51.** [PR #704](https://github.com/faabio3131/nf-core-v001/pull/704) feat/nfcore-t33 em e6b0dfa97d3012fc82ce615fd31de55515c9ab44 → main 10330c57b6c79394facbc438c8f7e11c73cfd436. Árvore idêntica ecb699c4e43c32ab9bb762baf9efb239a16eb55c. Na candidata passaram [CI #4094](https://github.com/faabio3131/nf-core-v001/actions/runs/49935381772), [governança #3495](https://github.com/faabio3131/nf-core-v001/actions/runs/49935381768), [T2 #1976](https://github.com/faabio3131/nf-core-v001/actions/runs/49935381739) e [XSD #18](https://github.com/faabio3131/nf-core-v001/actions/runs/49935381900). Passaram [CI pós-merge #4095](https://github.com/faabio3131/nf-core-v001/actions/runs/49948159257) e [governança #3496](https://github.com/faabio3131/nf-core-v001/actions/runs/49948159705) neste SHA. Python 9.394 aprovados e 1 ignorado por exigir PostgreSQL na composição de produção. Playwright 141 aprovados. Master 33/33 + ERP 18/18. Homologações externas 0/6. Próxima etapa acordada é a auditoria independente integral pelo Claude Code, seguida do tratamento dos achados antes da expansão nacional. Sem liberação comercial. Sem monitoramento automático, deploy ou operações reais.

Candidata de 16/12/2026 · feat/nfcore-t33 · base 8b1938fb56800a19c803d3e2d26bb3c9b132b5a5 · IMPLEMENTED_NOT_CERTIFIED

## Operação em homologação

Em Unidades, selecione a unidade e consulte a folha. Use somente dados sintéticos de 2026. O Portal usa a sessão e os serviços de folha existentes. Não há nova tabela ou migração.

1. Cadastre trabalhador, vínculo e rubrica. Para um salário fixo, informe os encargos revisados, valores em centavos e revisão da competência. No primeiro fechamento use zero. O mês de pagamento requer a referência da evidência. Para lotes, marcações, benefícios e auditoria com histórico fiscal, use o JSON mensal da T30/T31.
2. Confira a auditoria antes de confirmar. Dados insuficientes podem gerar análise parcial. A revisão humana continua necessária. Alterações na entrada descartam a prévia. Consulte o histórico para verificar a revisão e as provisões.
3. Para férias, 13º, afastamento ou rescisão, envie o lote de eventos da T25. Confira o líquido e o bruto de cada vínculo. A emissão revisada compara os resumos ordenados com a prévia recalculada sob bloqueio transacional. A rescisão altera o vínculo. Consulte a folha novamente após a emissão.
4. Para CCT ou dissídio de salário fixo, indique instrumento, hash, parecer e competências. Para provisão de um vínculo, informe o centro que recebe 100%. Acordos múltiplos, rateios e saldos iniciais usam os contratos JSON de T26 e T27. Confirme apenas depois de conferir a prévia.
5. Consulte Fator R com receitas revisadas de um estabelecimento. O servidor usa a folha fechada. Holerites, guias, eSocial, CNAB e Pix permanecem em homologação. O contador acessa a recuperação de INSS na Central de Economia. Não há transmissão, pagamento ou compensação.

## Evidências e limites

- tests/test_t33_journey.py combina HTTP, PostgreSQL e serviços de recuperação na mesma unidade. Exercita admissão, folha, alerta do Core, fechamento revisado, eSocial, Fator R, provisão, apuração, holerite e dossiê. A recuperação é chamada pela camada de aplicação. A jornada completa não é executada exclusivamente no navegador.
- O workflow de XSD exige o pacote com SHA-256 fixado e valida os XML assinados S-2200, S-1200 e S-1210 com A1 sintético. Sem pacote, a suíte comum exige recusa HTTP 503. Essa recusa isolada não comprova validação de XML.
- tests/e2e/t33_payroll.spec.js usa HTTPS local e PostgreSQL. Os dados sintéticos dos eventos servem como exemplo de lote. A troca de unidade descarta o painel.
- O encerramento de 51/51 cobre a Trilha 1 e o ERP. A Master libera H01 por dependência, sem autorizar ações externas. Homologação externa e prontidão comercial continuam separadas.

## Resultado local de 16/12/2026

PostgreSQL isolado, dados sintéticos e pacote oficial fixado. Passaram os 296 testes Python das T23 a T33, 32 testes do frontend e os 142 testes Playwright em Chromium. Validação independente do pacote pelo script check_t28_esocial_official.py com 10/10 exemplos. Ruff, Mypy (585 arquivos), lint, typecheck, build do Portal e verificações estruturais de plano e BUILD aprovados. A regressão Python local foi limitada à folha. A CI integral remota foi aprovada no merge. O cenário Playwright S-1000 com A1 e XSD requer o arquivo de esquemas disponível na suíte local e não configurado no job de CI padrão. O workflow XSD separado passou na candidata.


## Passagem para auditoria independente

Usar o commit 10330c57b6c79394facbc438c8f7e11c73cfd436 como referência e comparar com a main vigente antes de iniciar. Rastrear os critérios das 33 entregas e 18 etapas ERP até o código, testes e evidências. Reconciliar os registros históricos de P05-T03 e BLD-03 ainda abertos nos validadores estruturais. Conferir em ambiente isolado o teste tests/runtime/test_p02_t02_fiscal_surfaces.py na linha 397. Documentar achados por gravidade, impacto e reprodução, separando lacunas internas de dependências externas. Não executar deploy nem operar com dados reais.
