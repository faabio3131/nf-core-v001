# Checkpoint R1-FOLHA — 17/12/2026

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
- (este commit) quarta rodada: R1-FOLHA-036 (S-2231, S-2298, S-2306), 037 (S-2210, S-2220,
  S-2240), 038 (conciliação dos totalizadores S-5001 a S-5013) e 044 (seletor de eventos do
  Portal); novos registros 042 (pendente interno) e 043 (bloqueado)

## Texto para a Master v4.2 e o Ledger (aplicar depois do merge da PR #705)

Estes arquivos são alterados pelas PRs #705 e #706; para evitar conflito, esta branch não os
edita. Ao integrar, acrescentar:

**Master v4.2 — aba/ seção de blocos, entre R1 e R2:**
> R1-FOLHA — Auditoria, completude e certificação da engenharia de folha. Referência:
> `docs/NFCORE_V1_R1_FOLHA_BLOCO.md`. Situação: em execução; 25 correções internas na branch;
> 1 pendência interna (042, cessão em que o cessionário paga); 6 regras
> bloqueadas por norma ou tabela oficial; 8 dependências externas; 2 decisões do proprietário. Não encerra a
> engenharia enquanto houver pendência interna. Preserva as 51 entregas e os 11 itens do R1.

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
> validados no XSD oficial, e formulários do Portal acessíveis no seletor.
> Veredito interno: NO-GO INTERNO (pendências internas registradas). Sem merge,
> sem deploy, sem transmissão real.

## Retomada

Próximo passo da engenharia: R1-FOLHA-042 (registro da cessão em que o cessionário paga, que
bloqueie o S-1200 do cedido no período, e então liberar respRemun N no S-2231). O pacote XSD fica fora do repositório; para rodar a
validação local, informar o arquivo em `NFCORE_ESOCIAL_SCHEMA_ARCHIVE` (hash conferido pela
verificação existente). Depois, as regras 032, 033, 034, 040, 041 e 043 após validação
competente ou publicação da tabela oficial.
