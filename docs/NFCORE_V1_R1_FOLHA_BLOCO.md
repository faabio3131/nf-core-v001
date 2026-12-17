# NFCore V1 — Bloco complementar R1-FOLHA

Auditoria, completude e certificação da engenharia de folha (T23–T33).
Data: 17/12/2026. Branch: `feat/nfcore-payroll-completeness-v1` (base `main` 10330c5).
Referência: Master v4.2 de 17/12/2026.

## 1. Posição na sequência real

```
Bloco I (51/51, fechado) → R0 (PR #705, rascunho) → R1 (11 itens, PR #706, construído e não ativado)
  → R1-FOLHA (este bloco, em execução) → R2 (certificação operacional) → R3 (certificação comercial)
  → H01–H06 (homologações externas)
```

- O bloco I continua com as 51 entregas certificadas. Nenhuma foi reaberta: os testes T23–T33
  seguem verdes e o snapshot certificado `nfcore.payroll/2026.1` é reproduzido byte a byte.
- Os 11 itens do R1 não foram tocados (outra branch, outra PR).
- O R1-FOLHA corrige e completa a engenharia interna da folha. Enquanto houver item
  `PENDENTE INTERNO`, a engenharia da folha **não** está encerrada (regra do proprietário).
- R2 só começa depois do R1-FOLHA, porque a certificação operacional precisa da folha completa.

## 2. Regras do bloco

1. Construir uma vez, na estrutura certa: o motor por vigência (`tax/payroll_parameters.py`) é a
   única fonte de INSS, IRRF, redução da Lei 15.270, FGTS e alíquota individual.
2. Fail-closed: competência sem tabela oficial cadastrada é recusada (`PAYROLL_PARAMETERS_UNAVAILABLE`).
3. Nenhuma tabela futura inventada. Versões sintéticas só existem dentro de teste, com prefixo
   `SYNTHETIC-`, e nunca entram no registro oficial.
4. Implementado não é homologado: nada aqui declara homologação governamental, bancária,
   jurídica ou trabalhista.
5. Cada pendência tem ID próprio e é acompanhada até a correção.

## 3. Registro individual de pendências

Classes: A implementado e certificado; B implementado, falta validar (revisão da PR e CI);
C parcial; D ausente; E dependência externa comprovada; F decisão de escopo do proprietário.

| ID | Pendência | Área | Classe | Situação | Evidência | Próxima ação |
|---|---|---|---|---|---|---|
| R1-FOLHA-001 | Competência mensal aceitava só 2026 (regex ^2026-) | Motor mensal | B | CORRIGIDO NA BRANCH | 6df5e37; tests/test_r1_folha_parameters.py | Revisão da PR e CI |
| R1-FOLHA-002 | Férias, 13º, afastamento e rescisão travados em 2026; prazos e projeção fixos em 2026/2027 | Eventos | B | CORRIGIDO NA BRANCH | 6df5e37; test_christmas_deadlines, test_termination_projects | Revisão da PR e CI |
| R1-FOLHA-003 | Adiantamento de 13º de um ano podia ser abatido no 13º do ano seguinte | Eventos | B | CORRIGIDO NA BRANCH | 6df5e37 | Revisão da PR e CI |
| R1-FOLHA-004 | Folha coletiva/CCT e dissídio retroativo não atravessavam a virada de ano | CCT | B | CORRIGIDO NA BRANCH | 6df5e37 | Revisão da PR e CI |
| R1-FOLHA-005 | Provisões de férias e 13º não encadeavam saldos de dezembro para janeiro | Provisões | B | CORRIGIDO NA BRANCH | 6df5e37 | Revisão da PR e CI |
| R1-FOLHA-006 | Informe de rendimentos limitado ao ano 2026 | Obrigações | B | CORRIGIDO NA BRANCH | 6df5e37 | Revisão da PR e CI |
| R1-FOLHA-007 | Aprendiz sem férias, 13º, afastamento e rescisão (FGTS 2%) | Eventos/categorias | B | CORRIGIDO NA BRANCH | fb2009f; test_apprentice_events | Revisão da PR e CI |
| R1-FOLHA-008 | Lote bancário de salários aceitava pagamento só em 2026/2027 | Bancário | B | CORRIGIDO NA BRANCH | 7cc2fba; test_batch_payment_date | Revisão da PR e CI |
| R1-FOLHA-009 | Provisão realizada usava FGTS 8% também para aprendiz | Provisões | B | CORRIGIDO NA BRANCH | 79dda8c; test_provision_settlement | Revisão da PR e CI |
| R1-FOLHA-010 | Tabelas oficiais de 2027 (INSS, IRRF, salário mínimo) ainda não publicadas; motor bloqueia 2027 por desenho | Parâmetros | E | DEPENDÊNCIA EXTERNA | payroll_parameters.select falha fechado; manual de atualização anual | Cadastrar BR-2027.01 com fonte oficial quando publicada |
| R1-FOLHA-011 | Auditoria previdenciária (T32) limitada a 2026 pela série Selic e pelo esquema payroll/2026.1 | Recuperação | C | PENDENTE INTERNO | tax/payroll_recovery.py period.year != 2026 | Série Selic versionada e esquema por vigência |
| R1-FOLHA-012 | Licença-maternidade, paternidade, adoção, aborto não criminoso e demais afastamentos (só doença e acidente existem) | Afastamentos | D | PENDENTE INTERNO | tax/payroll_events.Leave kind = illness/accident | Construir com salário-maternidade compensado na DCTFWeb e S-2230 motivos 17/18/19/20 |
| R1-FOLHA-013 | Intermitente: convocação, férias e 13º proporcionais por convocação, rescisão | Categorias | D | PENDENTE INTERNO | application/payroll_events aceita só CLT e aprendiz | Construir eventos do intermitente |
| R1-FOLHA-014 | Pensão alimentícia (desconto judicial, base, dedução no IRRF) | Descontos | D | PENDENTE INTERNO | sem rubrica nem dedução | Construir com decisão judicial revisada pelo DP |
| R1-FOLHA-015 | Empréstimo consignado e crédito do trabalhador | Descontos | D | PENDENTE INTERNO | sem desconto consignado nem margem | Construir desconto com limite de margem |
| R1-FOLHA-016 | Salário-família | Benefícios | D | PENDENTE INTERNO | ausente | Construir com cota e faixa versionadas por vigência |
| R1-FOLHA-017 | Contribuição assistencial/sindical com autorização | Descontos | D | PENDENTE INTERNO | ausente | Construir com autorização registrada |
| R1-FOLHA-018 | Estagiário, pró-labore e RPA: só cálculo mensal; sem recesso de estágio e sem S-2300/S-2306/S-2399 | Categorias | D | PENDENTE INTERNO | EngagementKind intern/pro_labore/rpa | Construir eventos TSVE |
| R1-FOLHA-019 | Empregado doméstico (eSocial Doméstico/DAE) | Categorias | F | DECISÃO DO PROPRIETÁRIO | categoria inexistente | Decidir se entra na V1 |
| R1-FOLHA-020 | eSocial: faltam S-1005, S-2190, S-2205, S-2210, S-2220, S-2231, S-2240, S-2298, S-2300/2306/2399, S-1298, S-3000 e leitura dos totalizadores S-5001/5002/5003/5011/5013 | eSocial | D | PENDENTE INTERNO | existem só S-1000/1010/1020/1200/1210/1299/2200/2206/2230/2299 | Construir eventos e leiaute com XSD oficial |
| R1-FOLHA-021 | Prévias eSocial da folha só para CLT | eSocial | C | PENDENTE INTERNO | application/esocial_payroll.py | Estender a aprendiz, intermitente e TSVE |
| R1-FOLHA-022 | Rescisão antecipada do aprendiz e por acordo bloqueadas | Rescisões | F | DECISÃO DO PROPRIETÁRIO | payroll_events.APPRENTICE_TERMINATIONS | Revisão jurídica e decisão de escopo |
| R1-FOLHA-023 | Contabilização da folha: provisões e DRE por centro existem; lançamentos contábeis da folha não entram no exportador contábil | Contábil | C | PENDENTE INTERNO | application/accounting_export.py sem folha | Ligar a folha ao exportador contábil existente |
| R1-FOLHA-024 | FGTS rescisório: base vem do extrato do FGTS Digital/Caixa informado pelo DP | Rescisões | E | DEPENDÊNCIA EXTERNA | termination exige saldo informado | Conferência com extrato oficial |
| R1-FOLHA-025 | Afastamento acima de 15 dias: concessão do benefício é decisão do INSS | Afastamentos | E | DEPENDÊNCIA EXTERNA | Statement 'Depende da decisão do INSS' | Registrar decisão do INSS |
| R1-FOLHA-026 | Transmissão real do eSocial, certificado digital e procuração | eSocial | E | DEPENDÊNCIA EXTERNA | sandbox simulado; sem transporte real | H02 |
| R1-FOLHA-027 | DCTFWeb e FGTS Digital: transmissão e guia oficial | Obrigações | E | DEPENDÊNCIA EXTERNA | documentos de conferência gerados | H03 |
| R1-FOLHA-028 | Remessa bancária real (CNAB 240 e Pix Folha) com banco | Bancário | E | DEPENDÊNCIA EXTERNA | simulação FEBRABAN 240 sem dados reais | H04 |
| R1-FOLHA-029 | Ponto: certificação do REP e AFD real do equipamento | Ponto | E | DEPENDÊNCIA EXTERNA | importação AFD sintética | Homologação com fabricante |
| R1-FOLHA-030 | Jornada do Portal no navegador (Playwright) não executada nesta máquina: instalar pacotes npm e navegador não estava autorizado | Testes | — | TESTE NÃO EXECUTADO | node --test 32/32 e build do Portal OK | Autorizar instalação ou rodar no CI |
| R1-FOLHA-031 | Painel da planilha apontava #625 como próxima tarefa | Governança | B | CORRIGIDO NA PLANILHA NOVA | NFCore_Cronograma_Master_v4_2_R1-FOLHA_2026-12-17.xlsx | Revisão do proprietário |
| R1-FOLHA-032 | IRRF sobre o terço do abono pecuniário: o motor isenta o abono e tributa o terço; normas da RFB divergem (SD Cosit 1/2009, ADI RFB 28/2009, IN RFB 1.500/2014 art. 62) | Férias | B | PENDENTE INTERNO | tax/payroll_events.vacation IRRF férias | Revisão normativa pelo contador antes de mudar regra certificada |

## 4. Totais do bloco

- Corrigidos nesta branch: 9 (R1-FOLHA-001 a 009), mais o painel da planilha (031).
- Pendentes internos de engenharia: 12 (011 a 018, 020, 021, 023, 032).
- Dependências externas comprovadas: 7 (010, 024 a 029).
- Decisões do proprietário: 2 (019, 022).
- Teste não executado nesta máquina: 1 (030).

## 5. Painel executivo: sete indicadores separados

| # | Indicador | Situação em 17/12/2026 |
|---|---|---|
| 1 | Construção funcional original (bloco I) | 51/51 certificadas internamente |
| 2 | Engenharia operacional (R1) | 11/11 construídos, 0/11 ativados |
| 3 | Engenharia complementar da folha (R1-FOLHA) | 10 corrigidos de 22 (9 no código, 1 no painel); 12 pendentes internos |
| 4 | Certificação operacional interna (R2) | 0/3, aguarda R1-FOLHA e autorização de deploy |
| 5 | Certificação comercial (R3) | 0/3, aguarda R2 e autorização de compra real |
| 6 | Homologações externas (H01–H06) | 0/6, não bloqueiam o interno |
| 7 | Expansão nacional | acompanhada no cronograma próprio da expansão; fora deste painel |

A próxima tarefa liberada passa a seguir a sequência real: enquanto houver pendência interna
no R1-FOLHA, ela é a próxima; o painel antigo apontava o gate #625, já certificado.

## 6. Reconciliação com as PRs #705 (R0) e #706 (R1)

- Esta branch não altera arquivos das branches `docs/nfcore-v1-r0-master-v4-2` e
  `feat/nfcore-v1-r1-ops-monitoring-backup`.
- Quando o R0 for integrado, a Master v4.2 recebe: (a) a linha R1-FOLHA entre R1 e R2 na aba de
  blocos; (b) este documento como referência do bloco; (c) os sete indicadores no painel.
- A planilha nova (`NFCore_Cronograma_Master_v4_2_R1-FOLHA_2026-12-17.xlsx`) já traz essas três
  mudanças e preserva todas as abas e fórmulas da v4.2.
- Ordem sugerida de merge: #705 → #706 → esta branch. Não há arquivo em comum entre elas.
