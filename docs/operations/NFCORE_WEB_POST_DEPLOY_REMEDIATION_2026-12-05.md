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


## Recertificação de produção e remediação residual G-01..04 — 05/12/2026

Relatório independente `NFCore_2b8ad46_Certificacao_Web_Definitiva.md` e 23 capturas sanitizadas recebidos. [Checkpoint #654](https://github.com/faabio3131/nf-core-v001/issues/654#issuecomment-7444131593), [cronograma #447](https://github.com/faabio3131/nf-core-v001/issues/447#issuecomment-7444132155). CURRENT main 6a6be08795f241d83adf94b175863dae10ea2bcf, production 2b8ad46370dba71d0d83dd44df3fbb833db32377, #656 MERGED, CI push 47550914007 SUCCESS. WEB_CERTIFICATION_FAILED: 768×598 tem largura obrigatória reproduzida (44 linhas/946 px em 23 telas), 980×633 falha em 19. Os quatro viewports exatos completos não foram certificados. Preservar DEF-03/05/06/07 e DEF-04 observado; não modificar catálogo, preços, nomes, oito opções, nem retomar UIR antes do fechamento.

### Design congelado / mapa de impacto

- G-01: componente compartilhado topbar em styles.css; grid com linha própria para título e track de identificação nas larguras intermediárias; manter texto completo, botões, tema, sidebar e aviso de bloqueio. A regressão testa também header, não apenas workspace.
- G-02: localização nativa em app.js; nomes oficiais e labels comerciais, estados e direitos do catálogo existente; IDs, papéis, permissões, estados canônicos e trilha de auditoria permanecem inalterados. IDs desconhecidos são explicitamente identificados, não convertidos em disponibilidade. Quatro expectativas antigas de cabeçalho atualizadas apenas da palavra owner para Proprietário; tenant exato permanece.
- G-03: apresentação de datas civis sem conversão de fuso, instantes ISO válidos em pt-BR e fuso local do navegador, inválidos explícitos. Nenhuma mudança no payload, ordenação ou precisão persistida.
- G-04: somente o formulário de preparação Extrema apontado no relatório. Consulta GET à superfície tax-reform existente (PortalPermission.PORTAL_READ e unidade/ambiente autorizados; Control Plane resolve perfil fiscal vigente). Sem novo contrato, endpoint, backend ou segunda autoridade. Exigir projeção exatamente correspondente à seleção, homologação e papel/permissões preexistentes, UF MG e código 3125101; ausência/falha/divergência oculta formulário específico e mostra aviso. Descartar resposta obsoleta e impedir ação em seleção/sessão alterada. Preservar formulários gerais e operações municipais já existentes fora do defeito apontado. Teste de transporte Extrema recebe fixture de perfil canônico e mantém todos os asserts de CSRF, idempotência, payload e ausência de autorização.
- Regressão test-first em 62df269f181fa6ebd3e6cae389b4b59390f9031c: testes das 23 telas em 4 viewports efetivos e 7 larguras intermediárias, contagem de linhas/caracteres/altura/título/limites/sobreposição, botões e tema; localização em detalhes, fuso BRT, Extrema positivo/negativos/troca/concorrência/permissões. PNGs sintéticos nomeados no diretório .artifacts/p02-t07 já publicado pelo CI. Não alegar teste red executado ou green antes de evidência.

### Gates

Revisar diff limitado a frontend/testes/documentação. Executar red/green direcionados quando ambiente disponível, CI integral no HEAD, revisão e T2 efetiva, autorização específica de merge/promoção, CI pós-merge, publicação e Web autenticada real (4 dimensões medidas) antes de liberar freeze e fechar #654. Prova sintética não equivale a aceite real. Sem DDL, cofre, emissão, MFA/Economia, ajuste de trial ou cron nesta tarefa; preservar #639/#641/#642/#653. Estado inicial RESIDUAL_CANDIDATE_NOT_CERTIFIED.

### Primeira regressão executada e ajuste de densidade móvel

CI #47563186639 (HEAD 8c6c33ff5ea00c0860ff6d018957239a293421c6) reprovou exclusivamente em `tests/product/test_portal_visual_identity.py::test_mobile_premium_density_contract`: 7591 PASS, 1 FAIL, 1 skip preexistente. O contrato de quebra arbitrária do identificador longo em mobile deve permanecer. Restabelecido `overflow-wrap: anywhere` **somente no chip com largura de track integral já reservada**; a correção do colapso intrínseco de desktop permanece.

Playwright local (Chromium, servidor loopback, fixtures sintéticas) reproduziu RED no commit 62df269f: 44 linhas no chip a 768×1024, limite 2. Na primeira candidata, 14/15 testes PASS, incluindo os quatro viewports obrigatórios, localização/datas e os três testes de perfil Extrema. Falha restante 760×900 em Ambientes: título termina a 313,796875 px, limite 300. A causa compatível com o CSS é a distribuição automática de altura entre as duas linhas do grid mobile em páginas curtas. Definidas explicitamente as tracks `auto minmax(0, 1fr)` para reservar altura intrínseca ao menu e distribuir o restante ao conteúdo. Hipótese a comprovar pelo mesmo teste geométrico inalterado. Nenhum teste existente ou novo alterado, nenhum limite flexibilizado. Commander ficou offline antes de executar novo Playwright local; novo HEAD exige CI integral e evidências de navegação. Não reaproveitar PASS anterior como certificação do novo SHA.

### Segunda CI e remediação da largura de tablet

CI push #47565344210 no HEAD 7c3f5d66c6c14313845ab1825c797e010684781e: Pytest 7592 PASS, 1 skip preexistente; lint, Mypy, auditorias, frontend e build PASS. Playwright 109 PASS, 2 FAIL: G-01 a 761×900 e 768×1024, chip de autoridade com 3 linhas, limite 2. A falha anterior de densidade móvel e o caso 760×900 foram superados. Causa reproduzida em fixture geométrica isolada no Chromium Linux: largura insuficiente para fontes mais largas (DejaVu Sans e Inter), após subtração de sidebar de 286 px e padding horizontal de 80 px. O ajuste reserva sidebar de 224 px e padding principal de 20 px em cada lado exclusivamente entre 761 e 900 px; chip mantém largura integral, fonte 15 px, padding horizontal 12 px e quebra segura. Fixture Linux isolada em 761, 768 e 900 px com seis famílias tipográficas: 18/18 dentro do limite de duas linhas, sem overflow. Não equivale à execução do Portal integral no runner Linux. Testes de identidade visual existentes executados sobre CSS blob exato 6acb1efc1967276b55d78e79479109ef69cb64ab: 13/13 PASS. Reteste local do Portal em andamento; quatro viewports obrigatórios e 760/761/900/980 já passaram na coleta intermediária. Nenhuma asserção alterada. CI integral e revisão das evidências ainda obrigatórias; não confundir testes sintéticos com aceite Web produtivo. Sem mudança de API, regras fiscais, catálogo, banco ou produção. Preservar #654 aberta e freeze até aceite Web.
