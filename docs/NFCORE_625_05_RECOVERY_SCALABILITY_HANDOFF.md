# #625-05 — Escalabilidade e integridade de recuperação

Estado: IMPLEMENTATION_IN_PROGRESS. Base main 5e91fea033adf0946e91a4ee5eb2e3aeda33a67d; #625-04 certificada por CI pós-merge #46339462243 e governança #46339462242. Decisão do proprietário em 29/11/2026: auditoria independente Claude Code consolidada no fim da construção interna V1; não exigir Gemini por PR. #625 permanece aberta, T21 bloqueada.

## CURRENT → TARGET

- CURRENT: T19 verifica o escopo completo antes de reler caso e lote; T20 repete a verificação completa ao obter histórico do lote. TARGET: reutilizar exclusivamente a prova já obtida sob lock, antes de qualquer mutação. Preservar nova prova global pós-postagem, validação de fonte e fallback de identidade ausente, sem cache de autoridade entre transações.
- CURRENT: limites rígidos de replay podem bloquear estornos; SHARE NOWAIT protege predicados de identidade inclusive inserções. TARGET: medir custo, contenção, definir política de capacidade e alerta operacional com recuperação governada sem relaxar integridade. Não substituir lock global sem coordenar todos os escritores e provar proteção equivalente.
- CURRENT: dossiê possui oportunidade documental para FK T01; não constitui crédito ou benefício. TARGET: negativa explícita na projeção cognitiva, prova de invariância dos totais T18/T19; futuras agregações T21 devem excluir schema documental e aceitar apenas fontes elegíveis.

## Primeiro incremento

- Commit f73535ebcda24d8d7862254c246df20d91569c30: guardar resultados de case_history (incluindo settlement) dentro de VerifiedRecoveryScope, indexados por identidade e competência verificadas; reusar somente em _apply antes da escrita. Projeções internas _report_verified e _history_verified permitem exportar T20 com uma única verificação global. A prova de bijeção, fontes e links permanece integral; nenhum bypass, nenhuma nova persistência. Negar schema documental na leitura cognitiva, independentemente de campos opcionais.
- Commit bc2630384af00297d275be5a8edeb27b0aceb5c5: regressões PostgreSQL escritas para contagem de leituras por transação e replay T19/T20, link booleano com hash válido, órfão em competência distinta, dossiê persistido não elegível a candidatos e relatórios econômicos invariantes.
- Nenhum teste executado neste novo HEAD até CI remota. DNS GitHub indisponível no container; terminal remoto recusou comando após timeout de verificação de PowerShell. Não presumir aprovação.

## Aceite restante (interno)

- Benchmark reproduzível com latência/consultas e locks sob volume/concorrência, distinguir contagem de consultas de latência medida.
- Política explícita de saturação/estorno e alertas, testar limites T19 menores, concorrência real em tenants distintos e isolamento.
- Inventariar todos os agregadores presentes e preservar exclusão documental antes de T21; não alegar prova de agregador futuro inexistente.
- Reconciliar todos os demais documentos canônicos e XLSX com evidência real; Master 20/51, B13 PENDENTE.
- CI integral no HEAD exato, governança, T2 efetiva, autorização específica, merge e CI pós-merge. Nenhuma nova auditoria Gemini. Sem operação real/deploy.
