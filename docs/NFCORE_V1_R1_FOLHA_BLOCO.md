# NFCore V1 — Bloco complementar R1-FOLHA

Auditoria, completude e certificação da engenharia de folha (T23–T33).
Data: 17/12/2026. Branch: `feat/nfcore-payroll-completeness-v1` (base `main` 10330c5).
Referência: Master v4.2 de 17/12/2026.

## 1. Posição na sequência real

```
Bloco I (51/51, fechado) → R0 (PR #705, rascunho) → R1 (11 itens, PR #706, construído e não ativado)
  → R1-FOLHA (este bloco, em execução: 0 pendente interno e 4 bloqueios) → R2 (certificação operacional) → R3 (certificação comercial)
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
| R1-FOLHA-020 | eSocial: faltavam S-1005, S-2190, S-2205, S-2300, S-2399 e S-1298 (prévias revisadas) | eSocial | D | CORRIGIDO NA BRANCH | application/esocial_dp_events.py; tests/test_r1_folha_esocial_dp.py validado no XSD oficial S-1.3 (pacote 14/12/2026, SHA-256 fixado); demais eventos separados em R1-FOLHA-036 a 040 | Revisão da PR e CI |
| R1-FOLHA-021 | Prévias eSocial da folha só para CLT (codCateg 101); S-1200 sem infoAgNocivo/grauExp exigido pelo XSD | eSocial | C | CORRIGIDO NA BRANCH | S-1200 para 103, 111 (infoInterm ligado às convocações) e 901; grauExp obrigatório para 1XX; validado no XSD oficial; pró-labore e RPA (7XX) seguem em R1-FOLHA-041 | Revisão da PR e CI |
| R1-FOLHA-022 | Rescisão antecipada do aprendiz e por acordo bloqueadas | Rescisões | F | DECISÃO DO PROPRIETÁRIO | payroll_events.APPRENTICE_TERMINATIONS | Revisão jurídica e decisão de escopo |
| R1-FOLHA-023 | Contabilização da folha no exportador contábil | Contábil | C | CORRIGIDO NA BRANCH | 868abea tax/payroll_accounting.py; tests/test_r1_folha_accounting.py | Plano de contas do cliente revisado pelo contador |
| R1-FOLHA-024 | FGTS rescisório: base vem do extrato do FGTS Digital/Caixa informado pelo DP | Rescisões | E | DEPENDÊNCIA EXTERNA | termination exige saldo informado | Conferência com extrato oficial |
| R1-FOLHA-025 | Afastamento acima de 15 dias: concessão do benefício é decisão do INSS | Afastamentos | E | DEPENDÊNCIA EXTERNA | Statement 'Depende da decisão do INSS' | Registrar decisão do INSS |
| R1-FOLHA-026 | Transmissão real do eSocial, certificado digital e procuração | eSocial | E | DEPENDÊNCIA EXTERNA | sandbox simulado; sem transporte real | H02 |
| R1-FOLHA-027 | DCTFWeb e FGTS Digital: transmissão e guia oficial | Obrigações | E | DEPENDÊNCIA EXTERNA | documentos de conferência gerados | H03 |
| R1-FOLHA-028 | Remessa bancária real (CNAB 240 e Pix Folha) com banco | Bancário | E | DEPENDÊNCIA EXTERNA | simulação FEBRABAN 240 sem dados reais | H04 |
| R1-FOLHA-029 | Ponto: certificação do REP e AFD real do equipamento | Ponto | E | DEPENDÊNCIA EXTERNA | importação AFD sintética | Homologação com fabricante |
| R1-FOLHA-030 | Jornada do Portal no navegador (Playwright) não executada nesta máquina | Testes | — | EXECUTADO NA CI | CI FM NFCORE V1 #4111 (commit 2243ea9): passo "E2E critical" (Playwright) aprovado; nesta máquina o download do navegador continua bloqueado | Conferir a execução do commit final |
| R1-FOLHA-031 | Painel da planilha apontava #625 como próxima tarefa | Governança | B | CORRIGIDO NA PLANILHA NOVA | NFCore_Cronograma_Master_v4_2_R1-FOLHA_2026-12-17.xlsx | Revisão do proprietário |
| R1-FOLHA-032 | IRRF sobre o terço do abono pecuniário: abono isento e terço sobre o abono tributado | Férias | C | RESOLVIDO POR NORMA OFICIAL | Solução de Consulta Cosit 209/2021 (DOU 29/12/2021), vinculante pela IN RFB 2.058/2021 art. 33 I: abono pecuniário com IR afastado e adicional de 1/3 sobre o abono tributado. O motor já seguia a regra; tests/test_r1_folha_vacation_abono_irrf.py fixa o comportamento | Revisão da PR e CI |
| R1-FOLHA-033 | Licença-adotante: o salário-maternidade é pago direto pela Previdência (Lei 8.213/1991 art. 71-A §1º); falta norma oficial sobre o depósito de FGTS pelo empregador nesses 120 dias | Afastamentos | C | CORRIGIDO NA BRANCH | Encerramento classe A (oitava rodada): Absence kind adoption com termo de guarda; 120 dias pagos direto pela Previdência (Lei 8.213 art. 71-A §1º), sem crédito da empresa e fora do fechamento mensal; FGTS sobre a remuneração; Empresa Cidadã +60 pagos pela empresa; S-2230 motivo 20 e 18; três descrições do motivo 20; naturezas 9930/9931 (25/9/11 e 26/9/12) conferidas no S-1010 por tax/rubric_incidences.py; tests/test_r1_folha_closure_033_048.py; nona rodada: incidências conferidas na origem no MOS S-1.3 cons. NO 13/2026, S-1010 itens 7.1 e 7.2 (motivo 20: 25, 9, 11; 13º: 26); prorrogação da Empresa Cidadã com as incidências do item 7.2 (motivo 18: 15, 11, 11) no recibo | Revisão da PR e CI; 13º do período do benefício informado pelo contador nos meses excluídos |
| R1-FOLHA-034 | Rescisão do intermitente: Portaria MTP 671/2021 art. 37 manda usar a média dos valores recebidos no curso do contrato, sem definir meses, divisor nem verbas | Rescisões | C | BLOQUEADO POR INCERTEZA NORMATIVA | Encerramento classe D: motor construído (IntermittentTermination, AveragePolicy versionada com período, divisor, verbas e fundamento); registro governado vazio, rescisão recusada com INTERMITTENT_AVERAGE_POLICY. Sem reuso da MP 808/2017 nem da Portaria 349/2018; usuário não escolhe fórmula | Revisão profissional da política da média, inclusive a duração do aviso indenizado (30 dias ou proporcional da Lei 12.506, campo notice_length), e cadastro no registro governado |
| R1-FOLHA-035 | Provisões (T27) caíam com erro ao encontrar licença-maternidade/paternidade, licença não remunerada, convocação do intermitente, férias do intermitente ou recesso de estágio; intermitente acumulava provisão já paga | Provisões | B | CORRIGIDO NA BRANCH | tax/payroll_provisions.py; tests/test_r1_folha_provision_events.py (falha no código anterior, passa agora) | Revisão da PR e CI |
| R1-FOLHA-036 | Eventos S-2231 (cessão), S-2298 (reintegração) e S-2306 (alteração de estágio): o NFCore não tem cadastro de cessão, reintegração nem alteração contratual de estágio | eSocial | D | CORRIGIDO NA BRANCH | application/esocial_dp_events.py (S-2231 com empresa pagando, S-2298, S-2306); validados no XSD S-1.3; tests/test_r1_folha_esocial_dp.py; telas no Portal | Revisão da PR e CI |
| R1-FOLHA-037 | SST: S-2210 (CAT), S-2220 (ASO) e S-2240 (agentes nocivos) sem domínio de saúde e segurança | eSocial SST | D | CORRIGIDO NA BRANCH | application/esocial_sst_events.py (S-2210 CAT inicial, S-2220, S-2240) validados no XSD S-1.3; tests/test_r1_folha_esocial_sst.py; telas no Portal. Códigos das Tabelas 13 a 17, 24, 27 e CID são informados pelo profissional responsável; existência conferida pelo eSocial | Revisão da PR e CI; CAT de reabertura/óbito (tpCat 2/3) exige recibo da CAT original (R1-FOLHA-039) |
| R1-FOLHA-038 | Leitura e conciliação dos totalizadores S-5001, S-5002, S-5003, S-5011 e S-5013 com a folha calculada | eSocial | D | CORRIGIDO NA BRANCH | application/esocial_totalizers.py; POST /payroll/esocial/totalizers/reconcile; retornos sintéticos validados no XSD S-1.3; tests/test_r1_folha_esocial_totalizers.py. 13º, rescisão e períodos anteriores aparecem como "fora do escopo"; a cadeia de confiança da assinatura do governo é validação externa | Revisão da PR e CI; conferir com retorno real na homologação externa |
| R1-FOLHA-039 | S-3000 (exclusão de evento) exige o número do recibo entregue pelo governo | eSocial | E | DEPENDÊNCIA EXTERNA | nrRecEvt só existe após transmissão real (R1-FOLHA-026) | Construir junto com a transmissão homologada |
| R1-FOLHA-040 | S-2230 para licença-maternidade, paternidade e não remunerada: códigos da Tabela 18 não estão enumerados no XSD | eSocial | D | CORRIGIDO NA BRANCH | Tabela 18 oficial (Tabelas S-1.3 cons. até NT 08/2026, SHA-256 f425f150...136a): 17 maternidade, 18 prorrogação Empresa Cidadã (afastamento próprio, 60 dias após os 120), 19 aborto não criminoso, 21 não remunerada com observação obrigatória; vigência por código; application/esocial_reviewed.py; tests/test_r1_folha_leave_codes.py (XSD oficial). Paternidade separada em R1-FOLHA-046 | Revisão da PR e CI; leitura do código 21 a conferir pelo contador |
| R1-FOLHA-041 | S-1200 de pró-labore e RPA (categorias 7XX): códigos da Tabela 01 e grupos de contribuinte individual não conferidos em fonte oficial | eSocial | D | CORRIGIDO NA BRANCH | Tabelas 01 e 03 oficiais (NT 08/2026): 722 (natureza 3506), 723 (3508), 701 (3501); infoComplem, codCBO e sem matrícula conforme regras do XSD; S-5001 (109901) e S-5002 (056107/058806) conciliados; application/esocial_payroll.py e esocial_totalizers.py; tests/test_r1_folha_individual_s1200.py e test_r1_folha_esocial_totalizers.py (XSD oficial). 721, 711 e 712 fora (motor não calcula esses casos); codIncCP da rubrica fica na revisão do S-1010 | Revisão da PR e CI |
| R1-FOLHA-042 | S-2231 em que o cessionário paga a remuneração (respRemun N): a folha mensal (T24) continuaria pagando o trabalhador cedido | eSocial | D | CORRIGIDO NA BRANCH | Cessão como recibo do T25 (início e fim, com quem paga); T24 recusa pagar os dias cedidos; S-2231 N ligado ao recibo; tests/test_r1_folha_cession.py | Revisão da PR e CI |
| R1-FOLHA-043 | Reintegração: depois de um desligamento revertido, o T25 recusa novos eventos do vínculo; o tratamento das verbas rescisórias já pagas, dos salários do período e do FGTS depende da decisão | Rescisões | C | CORRIGIDO NA BRANCH | Encerramento classe A: Reintegration no T25 (mesma matrícula, desligamento e S-2299 preservados, contrato reaberto sem vínculo duplicado), eventos seguintes aceitos, S-2298 conferido com a reintegração registrada (tipo, datas, desligamento revertido); teste com PostgreSQL e XSD oficial | Revisão da PR e CI; verbas e 13º do ano seguem em R1-FOLHA-050 |
| R1-FOLHA-044 | Portal: formulários das rodadas 020, 036 e 037 existiam, mas não constavam no seletor de eventos (inacessíveis) | Portal | B | CORRIGIDO NA BRANCH | portal/app.js; tests/test_r1_folha_portal_event_menu.py (falha no código anterior, passa agora) | Revisão da PR e CI |
| R1-FOLHA-045 | Script de evidência do T28 (check_t28_esocial_official.py) não cobria os 12 eventos novos do R1-FOLHA | Testes | B | CORRIGIDO NA BRANCH | scripts/fixtures/t28_esocial_xsd_examples.json e scripts/check_t28_esocial_official.py: 22/22 eventos válidos no XSD oficial com integridade SHA-256 preservada | Revisão da PR e CI |
| R1-FOLHA-046 | Licença-paternidade da Lei 15.371/2026 (vigência 01/01/2027): 10 dias em 2027, 15 dias em 2028, +15 da Empresa Cidadã, salário-paternidade pago pela empresa e reembolsado | Afastamentos | C | CORRIGIDO NA BRANCH | payroll_events.paternity_days e absence(); S-2230 códigos 46 e 47 (Tabela 18); portal; tests/test_r1_folha_paternity_2027.py (inclui XSD oficial e ano bissexto 2028). Antes de 2027 nada muda | Revisão da PR e CI; o que ficou aberto está em R1-FOLHA-048 |
| R1-FOLHA-047 | Dobra de férias (CLT art. 137) tratada como isenta de IRRF; a Solução de Divergência Cosit 1/2009 diz que férias em dobro pagas no curso do contrato compõem a base | Férias | C | CORRIGIDO NA BRANCH | Encerramento classe A para recibos novos: dobra e terço da dobra separados de férias, terço e abono, na base do IRRF (SD Cosit 1/2009) e do FGTS; informe sem isenção. Recibos antigos seguem em R1-FOLHA-051 | Revisão da PR e CI |
| R1-FOLHA-048 | Licença-paternidade (restante): contribuição patronal e reembolso do salário-paternidade dependem de regulamento ainda não publicado; 20 dias a partir de 2029 são condicionais (art. 11 §§1º-2º); códigos 48 a 52 e o empregador MEI não construídos | Afastamentos | C | BLOQUEADO POR ATO OFICIAL FUTURO | Construído na oitava rodada: paternity_inss (empregado de MEI, pago direto, motivo 48), paternity_equivalent (motivos 51 e 52), Parecer SEI 4140/2026 itens 85, 90 e 97 a 103 no recibo, naturezas 4052/4053/9928/9929. Abertos: 20 dias em 2029 (classe B, registro governado vazio), mecanismo de reembolso (classe B, regulamento não publicado), motivos 49 e 50 e avulso (classe D). Nona rodada: o MOS S-2230 traz a regra de envio de 49 e 50 (obrigatórios para 1XX, 2XX, 3XX e 410 com tpRegPrev 1) e o item 24.1 do S-1010 diz que as incidências do salário-paternidade só entram depois da regulamentação do pagamento; quem paga, a duração e o atestado de 49 e 50 não constam das quatro fontes, então seguem bloqueados | Ato oficial sobre a meta fiscal (2029), regulamento do reembolso e parecer sobre 49, 50 e avulso |
| R1-FOLHA-049 | S-2299 do trabalhador intermitente (verbas da rescisão pela média) | eSocial | D | CORRIGIDO NA BRANCH | Construído na nona rodada: S-2299 do intermitente (categoria 111) ligado ao recibo do T25 da rescisão pela média, motivo pela Tabela 19 vigente (02, 01, 33, 07, 06; 35 e 31 recusados), {infoInterm}/{dia} só com dias das convocações do mês (0 quando não houve trabalho; MOS S-2299 item 13.1), sem {hrsTrab} (só classTrib 22), dtProjFimAPI da projeção do recibo; validado no XSD oficial; tests/test_r1_folha_intermittent_exit.py. Em produção segue recusado enquanto a 034 não tiver política revisada | Revisão da PR e CI; produzido quando a política da 034 for cadastrada |
| R1-FOLHA-050 | Reintegração: salários do afastamento, compensação das verbas rescisórias, FGTS e multa, competências passadas (S-1200 infoPerAnt, S-2500) e 13º ou rescisão no mesmo ano | Rescisões | C | BLOQUEADO POR DECISÃO DO CASO | Encerramento classes C e D: valores só com evidência da decisão ou acordo, nada compensado automaticamente; 13º e rescisão no ano da reintegração bloqueados (REINSTATEMENT_BONUS_REVIEW). Nona rodada: o recibo mostra a orientação oficial lida na origem (MOS S-2298 itens 4.1 a 4.5: S-2299 continua valendo para a remuneração, complemento no S-1200 do mês do desligamento, descontos posteriores com codIncFGTS 11, rubricas informativas de FGTS das férias; Manual FGTS Digital v1.70 4.1.1.3.3). INSS e IRRF do 13º e das férias depois da reversão não constam das fontes (classe D); antecipação ou desconto mensal é escolha do caso (C) | Parecer do jurídico e do contador e decisão de cada caso |
| R1-FOLHA-051 | Recibos de férias certificados antes da revisão da 047 com a dobra fora do IRRF | Férias | C | BLOQUEADO POR INCERTEZA NORMATIVA | Encerramento classe D: sem recálculo retroativo; payroll_obligations bloqueia o fechamento automático do mês afetado (VACATION_DOUBLE_IRRF_REVIEW) | Contador decide a retificação dos meses afetados |
| R1-FOLHA-052 | S-2299 do celetista sem {pensAlim} (pensão alimentícia sobre o FGTS), obrigatório para tpRegTrab 1 | eSocial | D | CORRIGIDO NA BRANCH | Achado da nona rodada ao reler o XSD oficial S-1.3 (evtDeslig, infoDeslig/pensAlim: "Preenchimento obrigatório e exclusivo se o vínculo for celetista"). O S-2299 passa a exigir a declaração do revisor (0 não há, 1 percentual, 2 valor, 3 ambos), com {percAliment} (centésimos, maior que 0 e até 100,00) e {vrAlim} (centavos) só quando o código pede; nada é presumido. Formulário do portal atualizado; tests/test_r1_folha_s2299_alimony.py valida os quatro casos no XSD oficial | Revisão da PR e CI |

Observação: a classe mostra o estado encontrado na auditoria (D ausente, C parcial); a coluna
Situação mostra o estado atual. Itens corrigidos na branch passam a B (falta revisão da PR e CI).

## 4. Totais do bloco

Atualizado em 18/12/2026, nona rodada (52 itens; autorização de continuidade com os quatro
documentos oficiais enviados pelo proprietário: MOS S-1.3 consolidado até a NO 13/2026, Manual
Web Geral do eSocial, Manual do FGTS Digital v1.70 e Lei 8.213/1991 atualizada do Senado).

- Corrigidos nesta branch: 35 (001 a 009, 011 a 018, 020, 021, 023, 033, 035 a 038, 040 a 047,
  049, 052), mais o painel da planilha (031). Resolvido por norma oficial: 032 (SC Cosit 209/2021).
- Pendente interno de engenharia: 0. O S-2299 do intermitente (049) foi construído e validado
  no XSD oficial; em produção ele segue recusado até a 034 ter política revisada. A 052 (o
  S-2299 do celetista não informava a pensão alimentícia sobre o FGTS, campo obrigatório no
  XSD) foi achada e corrigida na mesma rodada.
- Bloqueados: 4. 034 (média da rescisão do intermitente e duração do aviso, recusada até
  revisão profissional), 048 (2029 e reembolso dependem de ato oficial; 49, 50 e avulso de
  parecer), 050 (verbas, competências passadas e 13º ou rescisão no ano da reintegração, por
  decisão do caso; o recibo mostra a orientação oficial do MOS e do FGTS Digital) e 051
  (recibos antigos com a dobra fora do IRRF, até o contador decidir a retificação).
- Dependências externas comprovadas: 8 (010, 024 a 029, 039 S-3000).
- Decisões do proprietário: 2 (019, 022).
- Teste executado só na CI: 1 (030, jornada Playwright).

Classes (A implementada e validada; B parâmetro oficial futuro; C decisão judicial ou
instrumento coletivo do caso; D interpretação jurídica pendente; E engenharia interna faltante;
F homologação externa) por regra: 033 A (incidências conferidas no MOS na nona rodada); 034 D;
043 A (reintegração do vínculo), C (verbas do caso) e D (13º e rescisão no ano); 047 A (recibos
novos) e D (recibos antigos); 048 A (2027, 2028, MEI, equiparação), B (2029, reembolso; o MOS
item 24.1 confirma que as incidências do salário-paternidade só entram depois do regulamento) e
D (49, 50, avulso); 049 A (construída, depende da política da 034 para produzir); 050 C e D;
052 E corrigida (agora A).
Nenhuma pendência de classe E resta. Detalhe na seção 17 do relatório de certificação.

## 5. Painel executivo: sete indicadores separados

| # | Indicador | Situação em 17/12/2026 |
|---|---|---|
| 1 | Construção funcional original (bloco I) | 51/51 certificadas internamente |
| 2 | Engenharia operacional (R1) | 11/11 construídos, 0/11 ativados |
| 3 | Engenharia complementar da folha (R1-FOLHA) | 35 de 40 itens internos resolvidos (33 no código, 1 por norma oficial, 1 no painel); 1 pendente interno (049); 4 bloqueados por norma, ato oficial futuro ou decisão do caso. Os outros 11 dos 51 registrados são externos (8), do proprietário (2) ou teste executado só na CI (1) |
| 4 | Certificação operacional interna (R2) | 0/3, aguarda R1-FOLHA e autorização de deploy |
| 5 | Certificação comercial (R3) | 0/3, aguarda R2 e autorização de compra real |
| 6 | Homologações externas (H01–H06) | 0/6, não bloqueiam o interno |
| 7 | Expansão nacional | acompanhada no cronograma próprio da expansão; fora deste painel |

A próxima tarefa liberada passa a seguir a sequência real: enquanto houver pendência interna
ou regra bloqueada no R1-FOLHA, ela é a próxima; o painel antigo apontava o gate #625, já certificado.

## 6. Reconciliação com as PRs #705 (R0) e #706 (R1)

- Esta branch não altera arquivos das branches `docs/nfcore-v1-r0-master-v4-2` e
  `feat/nfcore-v1-r1-ops-monitoring-backup`.
- Quando o R0 for integrado, a Master v4.2 recebe: (a) a linha R1-FOLHA entre R1 e R2 na aba de
  blocos; (b) este documento como referência do bloco; (c) os sete indicadores no painel.
- A planilha nova (`NFCore_Cronograma_Master_v4_2_R1-FOLHA_2026-12-17.xlsx`) já traz essas três
  mudanças e preserva todas as abas e fórmulas da v4.2.
- Ordem sugerida de merge: #705 → #706 → esta branch. Não há arquivo em comum entre elas.
