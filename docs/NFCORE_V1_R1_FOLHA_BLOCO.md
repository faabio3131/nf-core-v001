# NFCore V1 — Bloco complementar R1-FOLHA

Auditoria, completude e certificação da engenharia de folha (T23–T33).
Data: 17/12/2026. Branch: `feat/nfcore-payroll-completeness-v1` (base `main` 10330c5).
Referência: Master v4.2 de 17/12/2026.

## 1. Posição na sequência real

```
Bloco I (51/51, fechado) → R0 (PR #705, rascunho) → R1 (11 itens, PR #706, construído e não ativado)
  → R1-FOLHA (este bloco, em execução: 2 pendentes internos) → R2 (certificação operacional) → R3 (certificação comercial)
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
| R1-FOLHA-011 | Auditoria previdenciária (T32) aceitava só competências de 2026 | Recuperação | C | CORRIGIDO NA BRANCH | f299a9d/afd1f0d tax/payroll_recovery.py; tests/test_r1_folha_recovery_years.py (2025: tabela Sicalc nov/2026, 1697 pb, juros 4259) | Avaliação após nov/2026 de competência de 2025 fica selic_unavailable até nova tabela Sicalc ser fixada |
| R1-FOLHA-012 | Licença-maternidade, prorrogação Empresa Cidadã, aborto não criminoso, paternidade e licença não remunerada | Afastamentos | D | CORRIGIDO NA BRANCH | 57e6eb0 tax/payroll_events.Absence; tests/test_r1_folha_absences.py (17) | Licença-adotante separada em R1-FOLHA-033; S-2230 por motivo depende do XSD (R1-FOLHA-020) |
| R1-FOLHA-013 | Intermitente: convocação (remuneração, DSR, adicionais, férias + 1/3 e 13º proporcionais) e férias de um mês | Categorias | D | CORRIGIDO NA BRANCH | 25fb04a e 90bcc88 tax/payroll_events.Convocation/Rest; tests/test_r1_folha_intermittent.py (16) | Rescisão do intermitente pela média separada em R1-FOLHA-034 |
| R1-FOLHA-014 | Pensão alimentícia (desconto judicial, base, dedução no IRRF) | Descontos | D | CORRIGIDO NA BRANCH | 9380654 tax/worker_deductions.Alimony; tests/test_r1_folha_deductions.py | Decisão judicial revisada pelo DP em cada caso |
| R1-FOLHA-015 | Empréstimo consignado e cartão (margem 35% + 5%, teto de 40%) | Descontos | D | CORRIGIDO NA BRANCH | 9380654 tax/worker_deductions.Consigned; Lei 10.820/2003 | Integração com o crédito do trabalhador da Dataprev é externa |
| R1-FOLHA-016 | Salário-família (cota e limite 2025 e 2026, proporcional, compensa CPP) | Benefícios | D | CORRIGIDO NA BRANCH | 9380654 payroll_parameters family_quota/limit; tests/test_r1_folha_deductions.py | Valores de 2027 aguardam portaria oficial (R1-FOLHA-010) |
| R1-FOLHA-017 | Contribuição assistencial/sindical com autorização registrada (STF Tema 935) | Descontos | D | CORRIGIDO NA BRANCH | 9380654 tax/worker_deductions.UnionDue | Direito de oposição registrado pelo DP |
| R1-FOLHA-018 | Estagiário sem recesso (Lei 11.788/2008, art. 13) | Categorias | D | CORRIGIDO NA BRANCH | 6afa97e tax/payroll_events.Recess; tests/test_r1_folha_internship.py (12) | Pró-labore e RPA não têm férias/13º; eventos S-2300/S-2306/S-2399 seguem em R1-FOLHA-020 |
| R1-FOLHA-019 | Empregado doméstico (eSocial Doméstico/DAE) | Categorias | F | DECISÃO DO PROPRIETÁRIO | categoria inexistente | Decidir se entra na V1 |
| R1-FOLHA-020 | eSocial: faltam S-1005, S-2190, S-2205, S-2210, S-2220, S-2231, S-2240, S-2298, S-2300/2306/2399, S-1298, S-3000, motivos novos do S-2230 e leitura dos totalizadores S-5001/5002/5003/5011/5013 | eSocial | D | PENDENTE INTERNO | existem só S-1000/1010/1020/1200/1210/1299/2200/2206/2230/2299; o XSD oficial S-1.3 (www.gov.br) não é acessível desta máquina de trabalho e os testes de leiaute pulam sem ele | Construir com o pacote XSD oficial S-1.3 disponível na máquina (liberar www.gov.br ou fornecer o arquivo com o hash fixado) |
| R1-FOLHA-021 | Prévias eSocial da folha só para CLT (codCateg 101) | eSocial | C | PENDENTE INTERNO | application/esocial_payroll.py; mesma dependência do XSD de R1-FOLHA-020 | Estender a aprendiz, intermitente e TSVE com categorias e grupos conferidos no XSD e na Tabela 01 oficiais |
| R1-FOLHA-022 | Rescisão antecipada do aprendiz e por acordo bloqueadas | Rescisões | F | DECISÃO DO PROPRIETÁRIO | payroll_events.APPRENTICE_TERMINATIONS | Revisão jurídica e decisão de escopo |
| R1-FOLHA-023 | Contabilização da folha no exportador contábil | Contábil | C | CORRIGIDO NA BRANCH | 868abea tax/payroll_accounting.py; tests/test_r1_folha_accounting.py | Plano de contas do cliente revisado pelo contador |
| R1-FOLHA-024 | FGTS rescisório: base vem do extrato do FGTS Digital/Caixa informado pelo DP | Rescisões | E | DEPENDÊNCIA EXTERNA | termination exige saldo informado | Conferência com extrato oficial |
| R1-FOLHA-025 | Afastamento acima de 15 dias: concessão do benefício é decisão do INSS | Afastamentos | E | DEPENDÊNCIA EXTERNA | Statement 'Depende da decisão do INSS' | Registrar decisão do INSS |
| R1-FOLHA-026 | Transmissão real do eSocial, certificado digital e procuração | eSocial | E | DEPENDÊNCIA EXTERNA | sandbox simulado; sem transporte real | H02 |
| R1-FOLHA-027 | DCTFWeb e FGTS Digital: transmissão e guia oficial | Obrigações | E | DEPENDÊNCIA EXTERNA | documentos de conferência gerados | H03 |
| R1-FOLHA-028 | Remessa bancária real (CNAB 240 e Pix Folha) com banco | Bancário | E | DEPENDÊNCIA EXTERNA | simulação FEBRABAN 240 sem dados reais | H04 |
| R1-FOLHA-029 | Ponto: certificação do REP e AFD real do equipamento | Ponto | E | DEPENDÊNCIA EXTERNA | importação AFD sintética | Homologação com fabricante |
| R1-FOLHA-030 | Jornada do Portal no navegador (Playwright) não executada nesta máquina | Testes | — | TESTE NÃO EXECUTADO | pacotes npm instalados com autorização; download do navegador do Playwright bloqueado na rede desta máquina; node --test 32/32, lint, typecheck e build OK | Rodar a jornada no CI ou em máquina com o navegador |
| R1-FOLHA-031 | Painel da planilha apontava #625 como próxima tarefa | Governança | B | CORRIGIDO NA PLANILHA NOVA | NFCore_Cronograma_Master_v4_2_R1-FOLHA_2026-12-17.xlsx | Revisão do proprietário |
| R1-FOLHA-032 | IRRF sobre o terço do abono pecuniário: o motor isenta o abono e tributa o terço; normas da RFB divergem (SD Cosit 1/2009, ADI RFB 28/2009, IN RFB 1.500/2014 art. 62) | Férias | C | BLOQUEADO POR INCERTEZA NORMATIVA | tax/payroll_events.vacation IRRF férias | Revisão normativa pelo contador antes de mudar regra certificada |
| R1-FOLHA-033 | Licença-adotante: forma de pagamento (empresa x INSS) e FGTS não confirmados em norma oficial lida | Afastamentos | C | BLOQUEADO POR INCERTEZA NORMATIVA | R1-FOLHA-012 construiu as demais licenças; Absence não aceita adoção | Validação do contador/jurídico antes de construir |
| R1-FOLHA-034 | Rescisão do intermitente: Portaria MTP 671/2021 art. 37 manda usar a média dos valores recebidos, sem dizer quais meses entram | Rescisões | C | BLOQUEADO POR INCERTEZA NORMATIVA | evaluate recusa Termination em contrato intermitente | Definição validada pelo DP/jurídico do período da média |

Observação: a classe mostra o estado encontrado na auditoria (D ausente, C parcial); a coluna
Situação mostra o estado atual. Itens corrigidos na branch passam a B (falta revisão da PR e CI).

## 4. Totais do bloco

Atualizado em 17/12/2026, segunda rodada de construção (34 itens).

- Corrigidos nesta branch: 18 (001 a 009, 011 a 018, 023), mais o painel da planilha (031).
- Pendentes internos de engenharia: 2 (020 e 021, eventos e prévias do eSocial). Dependem do
  pacote XSD oficial S-1.3, que esta máquina de trabalho não consegue baixar de www.gov.br;
  construir sem o leiaute oficial seria inventar estrutura, o que a missão proíbe.
- Bloqueados por incerteza normativa até validação competente: 3 (032 IRRF do terço do abono,
  033 licença-adotante, 034 média da rescisão do intermitente).
- Dependências externas comprovadas: 7 (010, 024 a 029).
- Decisões do proprietário: 2 (019, 022).
- Teste não executado nesta máquina: 1 (030, jornada Playwright).

## 5. Painel executivo: sete indicadores separados

| # | Indicador | Situação em 17/12/2026 |
|---|---|---|
| 1 | Construção funcional original (bloco I) | 51/51 certificadas internamente |
| 2 | Engenharia operacional (R1) | 11/11 construídos, 0/11 ativados |
| 3 | Engenharia complementar da folha (R1-FOLHA) | 19 de 24 itens internos corrigidos (18 no código, 1 no painel); 2 pendentes internos (eSocial); 3 bloqueados por incerteza normativa. Os outros 10 dos 34 registrados são externos (7), do proprietário (2) ou teste não executado (1) |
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
