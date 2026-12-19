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

## Fase 2 (17–18/12/2026)

Autorização do Fábio em 17/12/2026: publicar a branch e abrir a PR em rascunho para a CI,
continuar as lacunas internas por prioridade e separar os bloqueios para o supervisor.
PR #708 aberta em rascunho. Sem merge, deploy ou monitoramento automático da CI.

- A5: devolução, estorno e ajuste de período anterior usam a competência do fato original.
- A10: ICMS-ST em 2029–2032 = alíquota da lei × fator do ADCT 128; FCP e DIFAL seguem recusados.
- B9: jornada do Fundo de Compensação do ICMS na API (`economy/icms-fund`) e na Central de
  Economia do Portal, com contador designado, MFA e step-up para gravar.
- C6 reclassificado: a comparação sombra com a calculadora oficial da RFB já existia (RTC-RFB-06).
- A8, A9 e A15 auditados: mecanismo de redução existe; crédito presumido, monofásico, IS e ZFM
  são recusados na emissão (falha segura).
- E3: XSD oficial PL_010g e build do Portal executados localmente; Playwright fica com a CI.
- A6: linha do tempo por regime. Presumido e Real no regime regular (LC 214 art. 41 §1); Simples
  em 2026 sem efeito, a partir de 2027 exige prova da opção (unificado ou regular separado); MEI
  nunca presumido. Comparação anual recusa anos após 2026 com mensagem clara.
- C1: NF-e de devolução (finNFe 4) com NFref, CFOP de devolução e tPag 90, válida no XSD oficial;
  devolução que atravessa a extinção do PIS/Cofins é recusada. Débito/crédito, CC-e e eventos
  de IBS/CBS dependem dos schemas oficiais (C2).
- C3 (dee6030): o guarda da IA recusa ordem de mudar competência, finalidade, redutor ou data de origem; simulações não escrevem; a devolução vinda do ERP exige a venda original e não traz tributo.
- C5 (b75734f): rota somente leitura e aba “Linha do tempo da reforma” na Central de Economia, com jornada PostgreSQL real.
- Cobertura 33/40. Lacunas restantes (A8, A9, A15) dependem de dados oficiais de C2. Parecer continua NO-GO interno.
- Bloqueios e dúvidas para o supervisor: `docs/NFCORE_R1_RTC_BLOQUEIOS_SUPERVISOR.md`.

## Reconciliação (19/12/2026)

- Base: PR #708 em `b2fc8b5`, com a V3 de 18/12 (A8, A9, A15, C2 parcial) e as correções E2E de `34cd6ad`. CI integral aprovada nesse SHA: Python 9924, Playwright 143.
- Cobertura 34/40, sem lacuna interna: A8 com ressalva; A9, A13, A14, A15, C2 e D1 bloqueados por dado, norma ou decisão externa. Parecer continua NO-GO interno.
- Acrescentados os 10 testes do regime do C5. A candidata local antiga (`f7966c7`) foi superada e não será publicada.
