# NFCore V1 — checkpoint R1-RTC (reforma tributária)

Data: 17/12/2026. Autorização: Fábio autorizou iniciar a missão R1-RTC e executar
o prompt `docs/prompts/NFCORE_R1_RTC_CLAUDE_CODE.md` (branch `docs/nfcore-r1-rtc-prompt`),
sem monitoramento automático de CI, merge ou deploy.
Base: `main@10330c57b6c79394facbc438c8f7e11c73cfd436`. Branch local `feat/nfcore-r1-rtc-adequacao`,
não publicada. PRs #705, #706 e #707 abertas e não tocadas.

## Entregue

- Achados F1–F6 da supervisão corrigidos, com prova antes/depois em `docs/evidence/r1-rtc/`.
- Cronograma versionado da transição 2026–2033 (`tax/rtc_transition.py`).
- Fundo de Compensação do ICMS: triagem, alertas de prazo, dossiê, revisão humana e marcos
  (requerimento, decisão, direito, valor, conciliação) em snapshots imutáveis com RLS.
- Linha do tempo 2026–2033 por empresa, sem alíquota inventada.

## Parecer

NO-GO interno consolidado. Achados e Fundo (domínio e registro): GO interno com ressalvas.
Matriz, cobertura, lacunas, bloqueios e listas separadas em `docs/NFCORE_R1_RTC_CONFORMIDADE.md`.

## Não feito

Sem push, PR, merge, deploy, migration produtiva, transmissão ou credencial real.
Ledger, cronograma central e Master não editados por conflito com #705/#706 abertas;
entradas prontas na seção 9 do relatório de conformidade.
