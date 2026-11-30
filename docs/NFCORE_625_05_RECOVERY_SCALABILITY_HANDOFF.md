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

## Incrementos publicados e continuidade
- PR #638 Draft, branch `fix/nfcore-625-05-recovery-scalability`. Commits `605348856d1036e8d90bae6ffe9f13715cd13c90` (governança e handoff), `d29a448189fa662c16369c005e9b8eef3268511d` (regressões PostgreSQL, isolamento concorrente entre tenants distintos, capacidade e benchmark 1/4/8 lotes x3 replays), `ba6add039ee4acc6fe0c2f5c3a21f4ed7399bf43` (limites efetivos comuns, projeção opt-in de capacidade e alertas; CLI --report --capacity). As regressões foram escritas, não certificadas. CI PR 46342229101: Ruff/Mypy e controles iniciais aprovados, Pytest em execução na última leitura; governança 46342229042 SUCCESS; completude 46342229052 SUCCESS em Draft, sem T2 efetiva. Não transferir evidências de um HEAD para outro.
- Alertas de headroom não ampliam limites e não garantem estorno. Falha segura em saturação permanece. Necessário definir admissão prospectiva e reserva para o desfazimento de exposições, incluindo T18, lotes, casos e efeitos compostos; preservar leitura/replay de históricos, sem elevar tetos artificialmente.
- Contenção global: manter SHARE NOWAIT até haver substituto comprovado. Bloqueio por linha não protege inserção de segundo perfil/unidade. TARGET a avaliar: barreira PostgreSQL transacional por tenant, compartilhada para leitores/exclusiva para escritores, enforcement no banco em todos os INSERT/UPDATE/DELETE de unidades, perfis e comandos de configuração; ordenar chaves OLD/NEW em alterações de tenant; proteger DDL/TRUNCATE; governar migration, permissões, conflitos, rollback, teste de escrita concorrente cruzada, dupla identidade e ausência de bypass. Decisão de engenharia: não introduzir migration parcial nem trocar lock sem prova. Não implementado.
- Candidatos documentais T20 negados explicitamente, testes de invariância econômica escritos. Ainda inventariar as superfícies existentes de agregação e medir resultados. T21 continua futura.
- Cronograma master R1 salvo em Library /NFCore  Commercial Launch/NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-11-29_625_05_construcao_R1.xlsx; SHA256 602d54b78d7356e55ee1bdb1b5d7a3546cf1c60d83d7387e291c8284a0068074; 6 células textuais modificadas; 277 fórmulas, caches, estilos e trava B13 PENDENTE / B14 vazia preservados. 20/51, sem certificação nova.
- Limitações: sem checkout/testes locais por DNS GitHub indisponível e terminal remoto recusado pelo controle de PowerShell; CI remota é a evidência executável. Nenhum merge #638, deploy, alteração de produção ou homologação externa. Próximo agente deve consultar a issue #625, PR #638 e HEAD real antes de continuar; não reiniciar fases certificadas.

## Aceite restante (interno)

- Benchmark reproduzível com latência/consultas e locks sob volume/concorrência, distinguir contagem de consultas de latência medida.
- Política explícita de saturação/estorno e alertas, testar limites T19 menores, concorrência real em tenants distintos e isolamento.
- Inventariar todos os agregadores presentes e preservar exclusão documental antes de T21; não alegar prova de agregador futuro inexistente.
- Reconciliar todos os demais documentos canônicos e XLSX com evidência real; Master 20/51, B13 PENDENTE.
- CI integral no HEAD exato, governança, T2 efetiva, autorização específica, merge e CI pós-merge. Nenhuma nova auditoria Gemini. Sem operação real/deploy.
