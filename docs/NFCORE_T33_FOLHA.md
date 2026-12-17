# T33 · Folha e departamento pessoal

16/12/2026 · feat/nfcore-t33 · base 8b1938fb56800a19c803d3e2d26bb3c9b132b5a5 · IMPLEMENTED_NOT_CERTIFIED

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
- O fechamento interno exige CI, governança, T2, XSD, autorização, integração e certificação pós-merge. Manter 50/51 até lá. Depois, auditoria integral independente pelo Claude Code e tratamento dos achados antes da expansão nacional. Homologação externa e prontidão comercial continuam separadas.

## Resultado local de 16/12/2026

PostgreSQL isolado, dados sintéticos e pacote oficial fixado. Passaram os 296 testes Python das T23 a T33, 32 testes do frontend e os 142 testes Playwright em Chromium. Validação independente do pacote pelo script check_t28_esocial_official.py com 10/10 exemplos. Ruff, Mypy (585 arquivos), lint, typecheck, build do Portal e verificações estruturais de plano e BUILD aprovados. A regressão Python local foi limitada à folha. A CI integral remota continua pendente.
