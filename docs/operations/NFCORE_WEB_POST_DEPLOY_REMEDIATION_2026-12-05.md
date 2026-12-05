# NFCore — Remediação Web pós-deploy (#654)

Data: 05/12/2026. NFV1-P02-T07 — regressão de apresentação reportada na auditoria da Etapa A; não reabrir tarefas históricas nem antecipar Etapa B de produção.

CURRENT: main `e95ebe9ba6f1f592c0419cf6162533fd5210e418`; production `787a47eb46df95a8d4a5fcaea2a9bcdd8594b1a4`; #651 MERGED, CI push #47467222590 SUCCESS. Fonte: relatório integral Web de 05/12/2026 (DEF-01..07); resumo sanitizado em [#654](https://github.com/faabio3131/nf-core-v001/issues/654).

## Escopo e critérios

- DEF-01: colunas de largura limitada, badge com quebra normal, layout baseado na largura real do container, projeção por rótulo e valor sem duplicar lista inteira em badge.
- DEF-02/07: extensão de dicionários de apresentação e tradução de componentes de metadados; códigos, enum e estados do backend permanecem inalterados. A UI não concede readiness.
- DEF-03 (reclassificado por decisão expressa do proprietário em 05/12/2026, com capturas das modalidades Business mensal/anual): NÃO existe duplicidade de planos. Quatro planos têm duas periodicidades legítimas, totalizando oito opções. Manter um cartão por preço canônico, sem agrupamento ou deduplicação; apresentar nome comercial, periodicidade Mensal/Anual, valor exato em pt-BR, rótulos localizados, fonte e edição traduzidas. Identificadores técnicos permanecem íntegros. Não alterar catálogo, preços, contratos, API ou persistência. A candidata anterior com agrupamento em quatro cartões foi superada.
- DEF-04: ocultar caixas sem conteúdo e limpar projeção obsoleta em ausência/indisponibilidade de instalações, com mensagem explícita. Preservar fluxos Bling, permissões, aprovação humana e operação legada.
- DEF-05: texto contextual por superfície, mantendo aviso de aprovação Webhook no local correto.
- DEF-06: projeção inicial usa rótulos semânticos, não o primeiro booleano como título.

## Gates

Testes E2E sintéticos dirigidos em 1920x1080, 1366x768, 768x1024, 390x844: dimensão efetiva, geometria, 4 planos/8 opções independentes com periodicidades e preços localizados, estados Bling vazio/indisponível, tradução, bloqueio e ausência de promoção de readiness. Preservar teste durável de autoridade de capacidades bloqueada: expectativa textual passa a pt-BR e o código exato é conferido via API; mantém negativa de HOMOLOGATION_READY e acrescenta negativa de tradução positiva. Nenhuma autorização, política, operação fiscal ou contrato modificado.

Status inicial: CANDIDATE_NOT_CERTIFIED. CI integral, revisão e T2; autorização específica de merge/promoção quando aplicável, smoke e Web autenticada após publicação em novo SHA. Prova real de responsividade ainda pendente; capturas sintéticas não certificam produção. A1 real separado; não liberar cron, executar DDL, ativar MFA/Economia ou rotacionar cofre nesta tarefa. Não confundir complemento B da auditoria Web com Etapa B de promoção.
