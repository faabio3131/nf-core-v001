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
- (este commit) documentação da segunda rodada

## Texto para a Master v4.2 e o Ledger (aplicar depois do merge da PR #705)

Estes arquivos são alterados pelas PRs #705 e #706; para evitar conflito, esta branch não os
edita. Ao integrar, acrescentar:

**Master v4.2 — aba/ seção de blocos, entre R1 e R2:**
> R1-FOLHA — Auditoria, completude e certificação da engenharia de folha. Referência:
> `docs/NFCORE_V1_R1_FOLHA_BLOCO.md`. Situação: em execução; 18 correções internas na branch;
> 2 pendências internas (eventos e prévias eSocial, dependem do XSD S-1.3); 3 regras bloqueadas
> por incerteza normativa; 7 dependências externas; 2 decisões do proprietário. Não encerra a
> engenharia enquanto houver pendência interna. Preserva as 51 entregas e os 11 itens do R1.

**Ledger — nova entrada:**
> 2026-12-17 · R1-FOLHA · branch `feat/nfcore-payroll-completeness-v1` · auditoria da folha
> T23–T33; motor de parâmetros por vigência (BR-2025.01, BR-2025.05, BR-2026.01), fail-closed
> para exercícios sem tabela oficial; travas de 2026 removidas da folha mensal, eventos, CCT,
> provisões, informe, eSocial e lote bancário; eventos do aprendiz; FGTS do aprendiz nas
> provisões; segunda rodada: afastamentos, intermitente, descontos do trabalhador,
> salário-família, recesso de estágio, contabilização e auditoria previdenciária de 2025.
> Veredito interno: NO-GO INTERNO (pendências internas registradas). Sem merge,
> sem deploy, sem transmissão real.

## Retomada

Próximo passo da engenharia: R1-FOLHA-020 e 021 (eventos e prévias eSocial) assim que o XSD
oficial S-1.3 estiver disponível nesta máquina (liberar www.gov.br ou fornecer o arquivo
oficial com o hash registrado). Depois, as regras 032, 033 e 034 após validação competente.
