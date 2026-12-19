# T29 — Obrigações da folha em homologação

> **CURRENT — 16/12/2026 — T29 DONE_CERTIFIED_INTERNAL • T30 IN_PROGRESS.** [#700](https://github.com/faabio3131/nf-core-v001/pull/700) e8818fb5dfa44779341307d0ffdef5136f8395bc → 48f3c1f5f1eea627a830e62f1fc860aa99f99ce5 sem diferenças. CI #4082, governança #3483, T2 #1963, [pós #4083](https://github.com/faabio3131/nf-core-v001/actions/runs/49824056895) e [governança #3484](https://github.com/faabio3131/nf-core-v001/actions/runs/49824056904) PASS. 9.338 Python aprovados, 1 skip e 136 Playwright aprovados. Master 47/51 (92,16%), ERP 18/18. T30 em feat/nfcore-t30, ver docs/NFCORE_T30_FOLHA.md. T31 e H01 bloqueadas. Sem merge da T30, deploy, transmissão ou pagamento. Não monitorar CI automaticamente.

O informe segue o cálculo da T25 para a dobra e o terço de férias. O teste de regressão cobre a presença e a ausência da dobra. O skip de test_p02_t02_fiscal_surfaces.py:397 corresponde à composição de produção que exige PostgreSQL. O aviso de depreciação do Node 20 nas Actions permanece para manutenção. A certificação interna não abrange emissão oficial, transmissão ou pagamento.

## Histórico anterior ao merge

A base é a main 365358c1ca61135610a6f196b5817cbe7f4a2bec. A [PR #699](https://github.com/faabio3131/nf-core-v001/pull/699) integrou a T28 sem diferenças de arquivos em relação a f19c864ae658b4d0caca11853a3d9027d77aa32c. [CI #4079](https://github.com/faabio3131/nf-core-v001/actions/runs/49733040071) e [governança #3480](https://github.com/faabio3131/nf-core-v001/actions/runs/49733039983) aprovadas. O pós-merge teve 9.329 testes Python aprovados, um caso SQLite pulado e 135 testes de navegador aprovados.

A candidata T29 está em feat/nfcore-t29. Master, linha 34, em execução. Construção interna certificada em 46 de 51, ERP 18 de 18. Reservar T30 e H01. Sem deploy, emissão oficial, liquidação ou transmissão.

## Decisão e alcance

A T29 reutiliza as autoridades de folha e empresa do Portal. A apuração é interna por unidade e ano de 2026. Os controles sintéticos do eSocial e o extrato normalizado de débitos da EFD-Reinf são entradas revisadas, sem consulta de recibos a terceiros. Os campos digitados servem para confronto. Os valores de folha são reconstruídos no servidor.

| Critério | Caminho de prova |
| --- | --- |
| Guias conciliadas | Folha T24, recibos T25, diferenças T26 e cadeia de provisões T27 vigente. Divergência de um centavo nos três controles impede o fechamento. |
| Cruzamento EFD-Reinf | CNPJ do perfil, competência, discriminação de retenções, controle por espécie, colisão de referências e totais. Uma referência pode ter duas espécies distintas. |
| DCTFWeb e DARF | Demonstrativo parcial e dois PDFs internos por espécie com folha e EFD-Reinf separadas. Sem MIT, compensações, códigos de arrecadação, vencimentos ou linha digitável. |
| FGTS Digital | Depósitos e multa em PDF e representação JSON para conferência de Pix. QR e copia e cola nulos. Nenhuma ordem de pagamento. |
| Informe | PDF individual por código de trabalhador após revalidar os 12 fechamentos. Segrega rendimentos, isenções identificadas, contribuição, retenção e 13º. |

A [Receita Federal](https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/perguntas-frequentes/sped/efd-reinf/efdr/7-integracao-da-efd-reinf-com-a-dctfweb/7-4-como-e-feita) descreve a integração após encerramento transmitido. A geração da guia oficial e dos dados de pagamento pertence ao [FGTS Digital](https://www.gov.br/trabalho-e-emprego/pt-br/servicos/empregador/fgtsdigital/manual-e-documentacao-tecnica/manual-do-orientacao-do-fgts-digital-versao-1-50-20-03-2026.pdf). A conferência interna não atesta a aceitação por esses sistemas.

## Operação

Em Unidades, selecionar a unidade, consultar a folha e abrir Obrigações. Informar competência, revisão, referência e totais de controle do eSocial em centavos. Anexar JSON normalizado da EFD-Reinf. Exemplo sintético para janeiro com uma retenção de R$ 1,00.

```json
{"cnpj":"12345678000195","competence":"2026-01-01","receipt":"r-01","inss":100,"irrf":0,"entries":[{"reference":"servico-1","kind":"inss","cents":100}]}
```

Quando não houver débitos, informar lista vazia e totais zerados com referência da conferência. Para eventos e instrumentos com liquidação na competência, anexar mapa de comprovantes, por exemplo `{"evt.ferias1":"pgto1","cct.CCT-26":"pgto2"}`. A referência é uma declaração de revisão do operador. Usar somente dados sintéticos. Não inventar pagamentos. O recorte de eventos especiais exige liquidação na competência do evento ou na liquidação da CCT. Casos de pagamento especial em mês diferente, saldos anteriores a 2026 e incidências especiais exigem validação adicional antes do uso externo. O informe considera pagamentos de salários T24 pelo mês comprovado. Reabrir e reconciliar fontes alteradas antes de gerar documentos.

Conferir a prévia, fechar e baixar o ZIP. Para recuperar as guias, reapresentar as mesmas entradas da revisão vigente. O informe anual usa o código do trabalhador. Os downloads têm cache desabilitado.

## Integridade e testes

POST em `/v1/portal/payroll/obligations/{preview,close,guides,income}` com unit_id. Reutiliza sessão, payroll.manage, step-up, CSRF, isolamento de unidade e ambiente de homologação. O inicializador de folha acrescenta fm_dp_obligations a PostgreSQL com RLS forçada, SELECT/INSERT, ator e correlação. Aplicar apenas em base descartável nesta etapa. A trava da folha serializa fechamento e reenvio. O digest inclui escopo, revisão, controles e fontes. Uma correção insere outra revisão. Uma prévia obsoleta não pode fechar a folha.

Com NFCORE_TEST_POSTGRES_DSN de teste, rodar pytest tests/test_t2[3-9]*, Ruff, Mypy, lint, typecheck, testes e build do Portal e Playwright. A jornada tests/e2e/t29_obligations.spec.js usa a porta HTTPS de loopback 4179, PostgreSQL isolado e empresa sintética. O teste rejeita diferença de um centavo, fecha dezembro, baixa os dois formatos e troca a unidade. A suíte tests/test_t29_obligations.py confere os PDFs, concorrência, segregação, caixa, 13º, correções, instrumento coletivo, ano incompleto e unidade sem movimento.

Antes de certificar, validar governança, CI integral e T2 efetiva no SHA da candidata. Merge somente com aprovação específica. Revalidar a árvore e os testes da main antes de contabilizar a T29 na Master.
