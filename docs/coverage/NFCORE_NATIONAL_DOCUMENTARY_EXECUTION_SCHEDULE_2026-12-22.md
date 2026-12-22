# NFCore — cronograma de execução documental da cobertura nacional

CURRENT em 22/12/2026: main `654bbd5` (após #733 e #734); referência subordinada à Master v4.2. Escopo exclusivamente documental, sem autoridade de runtime, sem alterar a ordem de implementação/homologação comercial da Master, sem promover IDs do ledger.

## Controle único dos seis lotes

| Lote | Escopo | IBGE únicos | Situação | Evidências e próximo gate |
| --- | --- | ---: | --- | --- |
| 1 | SP, MG | 43 | CERTIFIED_DOCUMENTARY_RECONCILIATION | #728 merge `dce68a904759ba8e0ea3a850970bb97f02054afd`; CI #4178, gov #3576, T2 #2088, pós #4181 PASS. [Checkpoint](../checkpoints/NFV1_DRIVE_SP_MG_CONSOLIDATED_AVAILABILITY_2026-12-21.md). 19 encerramentos declarados pelo proprietário, 24 pendências externas; nenhuma homologação ou promoção. |
| 2 | ES, RJ, PR, SC, RS | 80 | CERTIFIED_DOCUMENTARY_RECONCILIATION | #730 merge `5ca114115771cc7a3abf89eb86e1faf4fffc41cf`; CI #4187, gov #3585, T2 #2097, pós #4189, gov #3587 PASS. [Checkpoint](../checkpoints/NFV1_DRIVE_LOTE2_CONSOLIDATED_2026-12-21.md). 11/11 residuais materializados; nenhuma promoção. |
| 3 | GO, MT, MS, DF | 49 | CERTIFIED_DOCUMENTARY_RECONCILIATION | #732 merge `1d96cddb2060d364fe0a1d91782fad88517fdddb`; CI #4193, gov #3591, T2 #2105 PASS; pós #4195 e gov #3593 PASS. Delta de oito blobs idêntico ao diff da PR sobre a main anterior. [Checkpoint](../checkpoints/NFV1_DRIVE_LOTE3_CONSOLIDATED_2026-12-22.md). |
| 4 | Nordeste: AL, BA, CE, MA, PB, PE, PI, RN, SE | 84 | CERTIFIED_DOCUMENTARY_RECONCILIATION | #733 merge `a81ed25aec67ddc2c90c33c4d2ec07f7bd792c77`; CI #4196, gov #3594, T2 #2109 PASS no HEAD `cde69b4`; pós #4199 e gov #3596 PASS. A execução T2 anterior no mesmo HEAD reprovou porque a PR saiu de Draft sem a seção E2E; a descrição foi completada antes do merge. [Checkpoint](../checkpoints/NFV1_DRIVE_LOTE4_CONSOLIDATED_2026-12-22.md). 52 auditados, 26 pendentes, seis PI rede BR preservados. |
| 5 | Norte: AC, AM, AP, PA, RO, RR, TO | 42 | PLANEJADO | Reconciliar pacotes e hashes; preservar AC/AP/RO/RR em rede BR e AM/PA em auditoria pendente. |
| 6 | Reconciliação transversal nacional, resíduos e evidências compartilhadas | 0 adicionais | PLANEJADO | Conferir 298 códigos sem duplicação; matriz de pendências, provas, documentação e preparação da atualização dos sites para aprovação posterior; sem publicação de cobertura operacional não comprovada. |

A divisão regional dos lotes 4–6 é a organização proposta de continuidade dos seis lotes aprovados; não é nova decisão de ativação ou data de entrega. Lotes 1–5 particionam exatamente os 298 IBGE em 27 UFs, sem sobreposição; lote 6 não adiciona códigos.

## Indicadores — escopo documental, não comercial

- Catálogo: 298 códigos, 27 UFs, 38 grupos.
- Reconciliação de disponibilidade integrada e certificada: 256/298 (85,91%), lotes 1–4. Remanescente regional: 42 códigos do Lote 5, mais consolidação transversal Lote 6.
- Status do catálogo inalterado: 128 municípios (18 grupos) docs_audited; 116 (13 grupos, 9 UFs) docs_ready_audit_pending; 54 (7 grupos, 7 UFs) requires_br_network_check. Os 298 mantêm a necessidade de comprovação operacional dos cinco campos; catalogado/reconciliado não significa homologado.
- Sete UFs em rede BR: AC, AP, DF, PI, RO, RR, SP. Nenhum provedor ativado. PI e as UFs do Norte preservam a classificação vigente. GO Onda 2 continua docs_ready_audit_pending.
- Fila nominal e evidência por campo: [fila municipal canônica](NFCORE_NATIONAL_MUNICIPAL_EVIDENCE_QUEUE_2026-12-21.md). Não duplicar status nem lista IBGE do catálogo. Confirmações oficiais por e-mail de 22/12: [registro próprio](NFCORE_MUNICIPAL_OFFICIAL_CONFIRMATIONS_2026-12-22.md).

## Adendo em revisão para o lote 2

[RS, vigências e histórico](NFCORE_RS_NFSE_2026-12-22.md), base #736.
Dois registros consultivos revistos. Nenhuma promoção, troca de fase ou
materialização de contrato municipal. A candidata técnica requer aprovação
para publicação e CI própria. O aceite documental anterior permanece restrito
à disponibilidade dos arquivos auditados.

## Procedimento de atualização obrigatório por incremento

1. Confirmar main e HEAD atuais, consultar catálogo e manifestos; ler pacotes originais do Drive com deduplicação e SHA-256. Não copiar credenciais/PII, nem presumir pastas vazias por ausência de listagem.
2. Registrar por PR o delta real, nomes/IBGE recém-encerrados (ou nenhum), arquivos materializados, excluídos e pendências externas; manter as comprovações no checkpoint e manifesto do lote. Respostas de prefeitura/provedor só encerram bloqueio com evidência oficial correspondente ao município e competência.
3. Atualizar este cronograma e a fila canônica no mesmo incremento elegível; estados de engenharia e comercial da Master/ledger permanecem distintos. Evitar PRs exclusivas de status e repetir CIs desnecessariamente.
4. CI integral verde, governança, T2 efetiva, autorização específica, merge e CI pós-merge com identidade de árvore; registrar hashes dos HEADs/runs. A CI de HEAD anterior não certifica HEAD novo. Nenhum monitoramento automático; somente consulta pontual autorizada.
5. Após o lote 6, apresentar matriz de cobertura documental versus operacional para revisão humana antes de qualquer atualização dos sites FM/NFCore. Sem deploy ou ativação de provedores.
