# T30 · Ponto, benefícios, holerites e lotes bancários

Em execução em 16/12/2026, branch feat/nfcore-t30, base 48f3c1f5f1eea627a830e62f1fc860aa99f99ce5. Master linha 35. O primeiro incremento cobre a folha mensal ordinária em homologação. A etapa integral continua aberta.

## Conferência dos holerites

Em Unidades, consulte a folha, abra Obrigações, selecione a competência e clique em Baixar holerites mensais. O arquivo ZIP contém um PDF por trabalhador, consolidando seus vínculos. Confira CNPJ, competência, revisão, código do trabalhador e digest. O demonstrativo resume bruto, INSS, IRRF e líquido da T24. Não inclui recibos especiais nem benefícios da próxima entrega.

O POST /v1/portal/payroll/obligations/payslips recebe unit_id na consulta e somente competence no corpo, por exemplo {"competence":"2026-12-01"}. Reutiliza payroll.manage, step-up, CSRF, sessão, unidade e RLS. Sob trava, o servidor reconstrói a última revisão e compara todas as fontes antes de gerar o arquivo sem cache. Sem nova tabela, alteração de saldo ou conexão bancária.

## Aceite e continuidade

Executar pytest tests/test_t30_payslips.py com PostgreSQL descartável e Playwright tests/e2e/t29_obligations.spec.js em HTTPS. Conferir ausência de folha, unidade e perfil indevidos, rejeição de valores extras, repetição, mudança de vínculo, múltiplos contratos e download no Portal.

Próximo incremento: ponto AFD/API, tratamento de faltas e banco de horas com alimentação automática de eventos. Integrar VT/VR/VA ao líquido, detalhar o demonstrativo e reconciliar CNAB 240 e Pix Folha com os layouts oficiais aplicáveis. Usar dados sintéticos e não transmitir. Exigir CI integral, governança e T2 efetiva fora do Draft antes da aprovação de merge.
