# T21 — Central de Economia Fiscal

CURRENT: base `3b13071e2f11e32b38a9268bf9433960449fe7e1`, #625 fechada após CI pós-merge #46437016960 SUCCESS. T21 autorizada. Um PR dedicado. T22 bloqueada.

## Implementação
- Reutilizar Portal e os contratos reais T10 radar, T11 simulação, T12 comparação, T13 pareceres e T15 auditoria; navegação condicionada ao bootstrap autorizado, filtros de unidade e competência.
- T17/T18/T19: adaptador de leitura HTTP no router econômico existente, em homologação interna e runtime não produtivo; prova global canônica e projeção mensal, achados atuais revalidados, ledger/casos e saldos exatos em strings de centavos. Fonte desatualizada não equivale a zero. Nenhuma execução fiscal nova.
- T20: biblioteca sobre o mesmo EconomyStore e serviço de dossiê; paginação, versão/hash, visualização da memória e manifesto, download de ZIP original integralmente validado. Exclusão lógica por marcador append-only de versão/hash/motivo/ator; sem DELETE, sem mudança de saldo. Arquivos excluídos permanecem evidência, sem preview/download na biblioteca ativa. O exportador canônico T20 pode reproduzir a evidência original por design; não reativa um item excluído. Nova versão documental é identidade distinta. Somente contador designado que gerou o dossiê, sessão, CSRF, MFA recente e filial/competência válidas.
- Reaproveitar limites certificados, inclusive comparador 2026. Não promover para operação real ou criar autoridade adicional. Flags NFCORE_COGNITIVE_ENABLED, NFCORE_ECONOMY_ENABLED, NFCORE_T20_DOSSIER_ENABLED e MFA preservadas.
- Prova objetiva: teste PostgreSQL/HTTP T21 combina recuperação/restituição sandbox, arquivo real, preview, download exato, exclusão idempotente, invariância econômica e negativa de outro contador; um Playwright de integração do transporte e navegação da Central, preservando testes existentes. T22 fará a suíte end-to-end dos seis blocos.
- CI integral do HEAD e governança exigidos, T2 efetiva, autorização específica de merge e CI pós-merge. Não alegar aprovação antes dos logs. Nenhum deploy. Sem auditoria externa por PR.
- Master B13 liberada para CERTIFICADA; planilha sob registro do proprietário, 20/51 até T21 certificada.
