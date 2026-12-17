# Checkpoint R1-FOLHA — 17/12/2026

Branch `feat/nfcore-payroll-completeness-v1`, base `main` 10330c5.

## Commits

- 6df5e37 R1-FOLHA-001..006: parâmetros por vigência e fim das travas de 2026
- fb2009f R1-FOLHA-007: eventos do aprendiz
- 7cc2fba R1-FOLHA-008: data do lote bancário segue a competência
- 79dda8c R1-FOLHA-009: FGTS realizado do aprendiz nas provisões
- e128c55 testes de volume e ano bissexto
- (este commit) documentação do bloco R1-FOLHA e relatório final

## Texto para a Master v4.2 e o Ledger (aplicar depois do merge da PR #705)

Estes arquivos são alterados pelas PRs #705 e #706; para evitar conflito, esta branch não os
edita. Ao integrar, acrescentar:

**Master v4.2 — aba/ seção de blocos, entre R1 e R2:**
> R1-FOLHA — Auditoria, completude e certificação da engenharia de folha. Referência:
> `docs/NFCORE_V1_R1_FOLHA_BLOCO.md`. Situação: em execução; 9 correções internas na branch;
> 12 pendências internas; 7 dependências externas; 2 decisões do proprietário. Não encerra a
> engenharia enquanto houver pendência interna. Preserva as 51 entregas e os 11 itens do R1.

**Ledger — nova entrada:**
> 2026-12-17 · R1-FOLHA · branch `feat/nfcore-payroll-completeness-v1` · auditoria da folha
> T23–T33; motor de parâmetros por vigência (BR-2025.01, BR-2025.05, BR-2026.01), fail-closed
> para exercícios sem tabela oficial; travas de 2026 removidas da folha mensal, eventos, CCT,
> provisões, informe, eSocial e lote bancário; eventos do aprendiz; FGTS do aprendiz nas
> provisões. Veredito interno: NO-GO INTERNO (pendências internas registradas). Sem merge,
> sem deploy, sem transmissão real.

## Retomada

Próximo passo da engenharia: R1-FOLHA-012 (maternidade e afastamentos), 014 (pensão
alimentícia) e 020 (eventos eSocial), nessa ordem de impacto no dia a dia do DP.
