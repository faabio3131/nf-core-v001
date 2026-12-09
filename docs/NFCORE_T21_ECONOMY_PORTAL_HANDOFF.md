# T21 — reconciliação final da Central de Economia Fiscal

**CURRENT — 09/12/2026 — T21 DONE_CERTIFIED_INTERNAL; T22 em validação integrada por reaproveitamento.** Main `6b8d25fae49a7c052bb824f35ff7181cda3cc902`, árvore `6c488138756861bfe4e289d055d4aefd1da61a95`, #639 MERGED, [CI pós-merge #3923](https://github.com/faabio3131/nf-core-v001/actions/runs/48355080762) SUCCESS (8.127 Python, 1 skip, 128 Playwright, 32 frontend, 3 SDK; 47 etapas PASS/1 skip cache); governança #3327 SUCCESS. T16–T19 e #625-01..05 já integradas e certificadas; não reconstruir. T22 é validação dos seis blocos, não novo motor ou nova UI. Reutilizar os testes existentes e acrescentar somente provas das lacunas de composição HTTP/PostgreSQL. T22 IMPLEMENTED_NOT_CERTIFIED na candidata, CI própria, T2 efetiva, merge específico autorizado e pós-merge obrigatórios; ERP-01 bloqueada até esse fechamento. Master 21/51 calculado após T21, XLSX ainda sem sincronização neste commit; não alterar IDs, fórmulas, gates ou B13/B14 por inferência. #613/#616/#593 e N2 SALES preservadas. Sem alteração de código de produção, migrations, workflows, flags produtivas, deploy ou efeito fiscal real. Auditoria independente global ao final da V1. [Checkpoint e auditoria](https://github.com/faabio3131/nf-core-v001/issues/447#issuecomment-7560800899).

**HISTÓRICO — 09/12/2026: IMPLEMENTED_NOT_CERTIFIED.** #639 é a única PR aberta. Base main `a25c87aa57d0f33d7c9bc9505db031d28123180f`, árvore `0d5bcb652fcec5b99be80895b6c0fa5be6b2c31e`, [CI pós-merge #3921](https://github.com/faabio3131/nf-core-v001/actions/runs/48333204014) SUCCESS, 8.126 Python PASS/1 skip, 127 Playwright, 31 frontend, 3 SDK, governança #3325 SUCCESS. A #641 está encerrada no escopo da reconciliação 1E. O HEAD histórico T21 `673e81218ed1f9de1bca4440a133ca774447fb7b` é preservado como pai da candidata atualizada, sem force push, sem reabrir os blocos anteriores.

## Escopo congelado e causa raiz

Reaproveitar integralmente a construção T21 da #639 e as autoridades atuais de sessão, RBAC, CSRF, MFA, tenant/unidade, competência, ledger e arquivo. Única Central no Portal, radar, recuperação, regimes, pareceres e biblioteca de dossiês. Sem segundo frontend, motor fiscal, cálculo, persistência, autoridade ou migration. O fechamento T21 é interno; não promove homologação fiscal, reconhecimento de crédito ou operação de recuperação real.

A [CI histórica #3797](https://github.com/faabio3131/nf-core-v001/actions/runs/46457697591) falhou no teste frontend do assistente cognitivo (ERR_ASSERTION). A causa confirmada pelo log e pela inspeção comparativa é o recorte `script.slice(start)`: todo o sufixo do arquivo era incluído, inclusive `renderEconomyCenter`, que consulta `bootstrapState.permissions.includes("audit.read")` legitimamente para apresentação da UI. Não remover essa guarda e não modificar o payload/controle de autorização para satisfazer uma expressão regular. Delimitar o recorte entre appendCognitiveAdvisor e a função seguinte a renderCognitiveAnswer, assertar as fronteiras, manter as asserções de autoridade, idempotência, CSRF, texto e apresentação originais; preservar adicionalmente a guarda contra markup em todo o sufixo. Acrescentar prova da Central: projeção disponível, audit.read, escopo unit_id/environment/competence, nenhuma autoridade de tenant/host/role/permissions no corpo, CSRF, proteção contra respostas de seleção antiga e ausência de HTML injetado.

## Mapa de impacto e decisão

- Seis deltas sem conflito de conteúdo (dossier_library.py, recovery_lifecycle.py, cognitive/api.py, cognitive/composition.py, economy_store.py, test_t21_economy_portal.py) reutilizados dos blobs históricos exatos. Recuperação somente em homologação interna/runtime autorizado; dossiê preserva hash/versão/ator/MFA e arquivo original.
- Seis deltas sobre a base atual (portal/app.js, portal/styles.css, runtime/api.py, web/app.py, web/portal_api.py, tests/e2e/portal.spec.js): hunks do histórico reconstruídos e comparados com o HEAD original; aplicar contextos exatos e conciliar apenas os pontos que divergiram. Preservar Cadastros fiscais, fiscal_registry_router, fiscal_registry_unit_enabled, projeção fiscal_registry_units e demais mudanças atuais. Não copiar arquivos inteiros antigos sobre a main.
- tests/frontend/portal_contract.test.js: correção de fronteira e prova T21 aditiva; todas as asserções originais preservadas e guarda de markup cumulativa mantida. CI integral ainda necessária, sem alegar aprovação local integral.
- Documentação: atualizar AGENTS, cronograma mestre, cronograma Central, ledger execução/integração, registro único da fila e handoffs 1E. T21 fica IMPLEMENTED_NOT_CERTIFIED, T22 bloqueada. Preservar histórico, IDs, percentuais e XLSX; não atribuir B13/B14 estado por associação.

## Gates de fechamento

CI integral no HEAD exato, Ruff, Mypy, SQLite/PostgreSQL, integração T21 autenticada com prova de isolamento e arquivo imutável, frontend lint/typecheck/test/build, Playwright E2E, SDK, containers, segurança, backup/restore, governança e T2 efetiva. Os testes frontend de segurança não podem ser desativados. Os testes Playwright de transporte simulado não são operação fiscal real; integrar evidências reais de PostgreSQL/HTTP do bloco. Merge específico autorizado somente após gates, identidade de árvore, CI pós-merge e atualização do checkpoint. Auditoria independente consolidada ao final da V1, sem pacote Gemini por PR.

## Limites

Production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada. Não executar deploy, DDL, alteração de flags, transmissão fiscal, pagamento ou recuperação tributária real. Sem nova PR para esta tarefa. Extensão SALES NFS-e depende de N2 própria conforme ADR-UIR-002, curadoria #593 e publicação produtiva seguem gates próprios. T22 somente após T21 internamente validada. A ausência de rede para git local impede execução integral local nesta sessão: a CI remota é evidência obrigatória, não inferir PASS.

---

## HISTÓRICO — candidata T21 de 30/11/2026

# T21 — Central de Economia Fiscal

HISTÓRICO: base `3b13071e2f11e32b38a9268bf9433960449fe7e1`, #625 fechada após CI pós-merge #46437016960 SUCCESS. T21 autorizada. Um PR dedicado. T22 bloqueada.

## Implementação
- Reutilizar Portal e os contratos reais T10 radar, T11 simulação, T12 comparação, T13 pareceres e T15 auditoria; navegação condicionada ao bootstrap autorizado, filtros de unidade e competência.
- T17/T18/T19: adaptador de leitura HTTP no router econômico existente, em homologação interna e runtime não produtivo; prova global canônica e projeção mensal, achados atuais revalidados, ledger/casos e saldos exatos em strings de centavos. Fonte desatualizada não equivale a zero. Nenhuma execução fiscal nova.
- T20: biblioteca sobre o mesmo EconomyStore e serviço de dossiê; paginação, versão/hash, visualização da memória e manifesto, download de ZIP original integralmente validado. Exclusão lógica por marcador append-only de versão/hash/motivo/ator; sem DELETE, sem mudança de saldo. Arquivos excluídos permanecem evidência, sem preview/download na biblioteca ativa. O exportador canônico T20 pode reproduzir a evidência original por design; não reativa um item excluído. Nova versão documental é identidade distinta. Somente contador designado que gerou o dossiê, sessão, CSRF, MFA recente e filial/competência válidas.
- Reaproveitar limites certificados, inclusive comparador 2026. Não promover para operação real ou criar autoridade adicional. Flags NFCORE_COGNITIVE_ENABLED, NFCORE_ECONOMY_ENABLED, NFCORE_T20_DOSSIER_ENABLED e MFA preservadas.
- Prova objetiva: teste PostgreSQL/HTTP T21 combina recuperação/restituição sandbox, arquivo real, preview, download exato, exclusão idempotente, invariância econômica e negativa de outro contador; um Playwright de integração do transporte e navegação da Central, preservando testes existentes. T22 fará a suíte end-to-end dos seis blocos.
- CI integral do HEAD e governança exigidos, T2 efetiva, autorização específica de merge e CI pós-merge. Não alegar aprovação antes dos logs. Nenhum deploy. Sem auditoria externa por PR.
- Master B13 liberada para CERTIFICADA; planilha sob registro do proprietário, 20/51 até T21 certificada.
