# Checkpoint R1-FOLHA — 17/12/2026 (atualizado em 18/12/2026)

Branch `feat/nfcore-payroll-completeness-v1`, base `main` 10330c5.

## Commits

- 6df5e37 R1-FOLHA-001..006: parâmetros por vigência e fim das travas de 2026
- fb2009f R1-FOLHA-007: eventos do aprendiz
- 7cc2fba R1-FOLHA-008: data do lote bancário segue a competência
- 79dda8c R1-FOLHA-009: FGTS realizado do aprendiz nas provisões
- e128c55 testes de volume e ano bissexto
- 364e292 documentação do bloco R1-FOLHA e relatório final (primeira rodada)
- 9380654 R1-FOLHA-014..017: pensão, consignado, salário-família e contribuição assistencial
- 57e6eb0 R1-FOLHA-012: maternidade, aborto não criminoso, paternidade e licença não remunerada
- 868abea R1-FOLHA-023: lançamentos contábeis da folha
- 25fb04a R1-FOLHA-013: período de convocação do intermitente
- f299a9d, afd1f0d R1-FOLHA-011: auditoria previdenciária de 2025
- 6afa97e R1-FOLHA-018: recesso de estágio
- 90bcc88 R1-FOLHA-013: férias do intermitente
- 4381238 documentação da segunda rodada
- 1d9dfd5 terceira rodada: R1-FOLHA-020 (S-1005, S-1298, S-2190, S-2205, S-2300, S-2399),
  R1-FOLHA-021 (S-1200 de aprendiz, intermitente e estagiário, grau de exposição) e
  R1-FOLHA-035 (provisões com os eventos novos), validados contra o XSD oficial S-1.3
- 444d233 quarta rodada: R1-FOLHA-036 (S-2231, S-2298, S-2306), 037 (S-2210, S-2220,
  S-2240), 038 (conciliação dos totalizadores S-5001 a S-5013) e 044 (seletor de eventos do
  Portal); novos registros 042 (pendente interno) e 043 (bloqueado)
- quinta rodada: R1-FOLHA-042 (cessão em que o cessionário paga: evento do DP com
  recibo, folha mensal sem os dias cedidos, S-2231 respRemun N ligado ao recibo)
- (este commit, com a quinta) sexta rodada: R1-FOLHA-040 (S-2230 motivos 17, 18, 19 e 21 da
  Tabela 18 oficial), 041 (S-1200 de 722, 723 e 701 e conciliação do S-5001/S-5002), 045
  (script de evidência 22/22) e novo registro 046 (licença-paternidade de 2027, bloqueado)
- 2243ea9 sétima rodada: Mypy da CI #4110 (dois `type: ignore` sem uso) e XSD oficial no
  workflow T28 desta branch
- 2aec4af sétima rodada: 032 resolvida pela SC Cosit 209/2021 (teste fixa a regra), 046
  construída (Lei 15.371/2026, 2027 e 2028, S-2230 46 e 47), novos registros 047 e 048
- 02bccef oitava rodada, missão complementar sobre o HEAD 2aec4af: 033 licença-adotante
  (pagamento direto, FGTS, motivo 20, naturezas 9930/9931), 043 reintegração do vínculo com
  S-2298 conferido, 047 dobra no IRRF para recibos novos com bloqueio dos antigos, 048
  paternidade do MEI e equiparação (48, 51 e 52) e tributação do Parecer SEI 4140/2026, 034
  motor da média com política governada e recusado até revisão; matriz de incidências do
  S-1010; novos registros 049 (pendente interno), 050 e 051 (bloqueados)
- (este commit) nona rodada, com os quatro documentos oficiais enviados pelo proprietário em
  18/12/2026: 049 S-2299 do intermitente construído e validado no XSD (recusado até a política
  da 034); duração do aviso do intermitente governada na política; 033 conferida no MOS
  S-1010 itens 7.1 e 7.2; incidências da prorrogação da Empresa Cidadã (motivo 18) no recibo;
  orientação oficial do MOS S-2298 item 4 e do FGTS Digital v1.70 no recibo da reintegração;
  052 (achado novo): S-2299 do celetista passa a informar {pensAlim}, obrigatório no XSD
- 7190467 nona rodada (commit acima)
- (este commit) décima rodada, diretriz do proprietário de 18/12/2026 (V1 sem clientes ativos):
  051 encerrada sem registro real afetado (a folha só abre em homologação, o módulo é opt-in e
  nenhum script de implantação o liga; `tests/test_r1_folha_051_closure.py` mantém as três
  condições); pendências classificadas em cinco categorias; travas de bloqueio conferidas;
  veredito GO DE ENGENHARIA INTERNA — 100% CONCLUÍDA, NO-GO de homologação externa e comercial

## Texto para a Master v4.2 e o Ledger (aplicar depois do merge da PR #705)

Estes arquivos são alterados pelas PRs #705 e #706; para evitar conflito, esta branch não os
edita. Ao integrar, acrescentar:

**Master v4.2 — aba/ seção de blocos, entre R1 e R2:**
> R1-FOLHA — Auditoria, completude e certificação da engenharia de folha. Referência:
> `docs/NFCORE_V1_R1_FOLHA_BLOCO.md` e `docs/NFCORE_V1_FOLHA_CERTIFICACAO_INTEGRAL.md` (seção 18).
> Situação em 18/12/2026: engenharia interna 100% concluída (52/52 itens com engenharia
> encerrada ou fora do escopo); homologação externa 0/6. Três operações ficam bloqueadas com
> controle até parecer profissional, ato oficial ou decisão do caso (034/049, 048 em parte,
> 050). Preserva as 51 entregas e os 11 itens do R1. Próximo bloco: R2.

**Ledger — nova entrada:**
> 2026-12-17 · R1-FOLHA · branch `feat/nfcore-payroll-completeness-v1` · auditoria da folha
> T23–T33; motor de parâmetros por vigência (BR-2025.01, BR-2025.05, BR-2026.01), fail-closed
> para exercícios sem tabela oficial; travas de 2026 removidas da folha mensal, eventos, CCT,
> provisões, informe, eSocial e lote bancário; eventos do aprendiz; FGTS do aprendiz nas
> provisões; segunda rodada: afastamentos, intermitente, descontos do trabalhador,
> salário-família, recesso de estágio, contabilização e auditoria previdenciária de 2025;
> terceira rodada: eventos eSocial do DP e S-1200 por categoria validados no XSD oficial S-1.3
> (pacote de 14/12/2026, hash conferido), correção das provisões com os eventos novos;
> quarta rodada: cessão, reintegração, alteração de estágio, SST e conciliação dos totalizadores
> validados no XSD oficial, e formulários do Portal acessíveis no seletor; quinta rodada:
> cessão em que o cessionário paga (folha sem os dias cedidos, S-2231 N); sexta rodada: S-2230
> das licenças da Tabela 18 e S-1200 de pró-labore e RPA com as Tabelas oficiais NT 08/2026;
> sétima rodada: Mypy da CI corrigido, XSD oficial executado na CI da branch, IRRF do terço do
> abono confirmado pela SC Cosit 209/2021 e licença-paternidade da Lei 15.371/2026 (2027 e 2028);
> oitava rodada: licença-adotante, reintegração do vínculo, dobra de férias no IRRF,
> paternidade do MEI e equiparação construídas; média do intermitente com política governada
> e bloqueada até revisão; nona rodada: S-2299 do intermitente construído e fontes oficiais do
> MOS, do Manual Web Geral, do FGTS Digital v1.70 e da Lei 8.213 conferidas na origem.
> décima rodada (18/12/2026): diretriz do proprietário (V1 sem clientes ativos); 051 encerrada
> sem registro real afetado; pendências classificadas em engenharia interna, validação
> profissional, regulamentação futura, homologação externa e decisão do caso.
> Veredito: GO DE ENGENHARIA INTERNA — 100% CONCLUÍDA; NO-GO de homologação externa (0/6) e
> NO-GO comercial. Sem merge, sem deploy, sem transmissão real.

**Cronograma Master (planilha) — linha do bloco R1-FOLHA:**
> Status "ENGENHARIA INTERNA 100% CONCLUÍDA"; indicador 3 (engenharia interna da folha) 52/52;
> indicador 3b (homologação externa da folha) 0/6; próxima tarefa: R2, com a validação
> profissional da 034 e da 050 em paralelo. A planilha atualizada fica em
> `/mnt/project-files/nfcore-folha-20261217/NFCore_Cronograma_Master_v4_2_R1-FOLHA_2026-12-17.xlsx`.

## Retomada

Engenharia interna da folha encerrada em 18/12/2026. O que resta não é engenharia:
- validação profissional: política da média do intermitente com a duração do aviso (034, que
  libera a 049), contrato do aprendiz (022) e parte da 048 e da 050;
- regulamentação futura: tabelas oficiais de 2027 em diante (010) e o ato da paternidade de 2029 (048);
- homologação externa: 024, 026, 027, 028, 029 e 039;
- decisão do caso: abono da reintegração por decisão judicial (025, 050).
Cada operação dependente segue recusada pelo código até a entrada correspondente.
A regra antiga da dobra continua em `main` até o merge desta PR; se a folha for ligada fora
de homologação antes disso, a 051 tem de ser reaberta.

Os quatro documentos oficiais da nona rodada ficam em
`/mnt/project-files/nfcore-folha-20261217/fontes/`, fora do repositório, com o SHA-256 de cada um
no relatório (seção 17). O pacote XSD fica fora do repositório; para rodar a validação local,
informar o arquivo em `NFCORE_ESOCIAL_SCHEMA_ARCHIVE` (hash conferido pela verificação
existente). As Tabelas oficiais (NT 08/2026) ficam em
`/mnt/project-files/nfcore-folha-20261217/tabelas/` fora do repositório.
