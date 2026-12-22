# NFCore NAT — Lote 6: consolidação transversal nacional (preparação)
Data-base 22/12/2026. Fonte candidata Lote 5 #735 HEAD `255752ca6cadf9b81030ee49d1c3f2eca8cc934e`, CI #4201 e governança #3598 PASS; T2 efetiva #2115 aguardando execução na consulta autorizada. Main atual `654bbd5a4c399dc13f9acb2bf06d3f206c02845b`. Não declarar integração ou certificação até o gate. Após merge e pós-merge do Lote 5, reconciliar esta preparação com main e atualizar Master/cronograma/fila no mesmo incremento, incluindo decisão e evidências da #736 sem perda de conteúdo. Não abrir PR antes do gate anterior.

## Current → Target
Consolidar os cinco manifestos regionais como controle derivado, sem duplicar a autoridade do catálogo, sem incluir novos IBGE, sem alterar runtime. A união dos manifestos corresponde exatamente ao catálogo e ao recurso de evidência municipal: 298 códigos distintos, 27 UFs, 38 grupos; nenhum código faltante, excedente, duplicado ou divergência de UF/classificação; nenhuma autoridade runtime. Nenhum novo encerramento municipal.

| UF | Total | docs_audited | docs_ready_audit_pending | requires_br_network_check |
| --- | ---: | ---: | ---: | ---: |
| AC | 6 | 0 | 0 | 6 |
| AL | 6 | 6 | 0 | 0 |
| AM | 6 | 0 | 6 | 0 |
| AP | 6 | 0 | 0 | 6 |
| BA | 16 | 16 | 0 | 0 |
| CE | 16 | 0 | 16 | 0 |
| DF | 1 | 0 | 0 | 1 |
| ES | 16 | 6 | 10 | 0 |
| GO | 16 | 0 | 16 | 0 |
| MA | 6 | 6 | 0 | 0 |
| MG | 20 | 0 | 20 | 0 |
| MS | 16 | 0 | 16 | 0 |
| MT | 16 | 0 | 16 | 0 |
| PA | 6 | 0 | 6 | 0 |
| PB | 6 | 6 | 0 | 0 |
| PE | 16 | 6 | 10 | 0 |
| PI | 6 | 0 | 0 | 6 |
| PR | 16 | 16 | 0 | 0 |
| RJ | 16 | 16 | 0 | 0 |
| RN | 6 | 6 | 0 | 0 |
| RO | 6 | 0 | 0 | 6 |
| RR | 6 | 0 | 0 | 6 |
| RS | 16 | 16 | 0 | 0 |
| SC | 16 | 16 | 0 | 0 |
| SE | 6 | 6 | 0 | 0 |
| SP | 23 | 0 | 0 | 23 |
| TO | 6 | 6 | 0 | 0 |
| Total | 298 | 128 | 116 | 54 |

A fila nominal canônica permanece [aqui](../coverage/NFCORE_NATIONAL_MUNICIPAL_EVIDENCE_QUEUE_2026-12-21.md); não duplicar nem promover status. Os rótulos documentais não equivalem a emissão habilitada, homologação ou prontidão comercial.

## Evidências e limites
- 101 hashes classificados (43 prioridade SP, 4 prioridade MG, 33 SP/MG declarados encerrados, 17 compartilhados/nacionais, 4 outras UFs); 91 revisados/inventariados, 10 em quarentena preventiva, zero sem classificação. A prioridade documental não implica status fiscal. 87 XSDs distintos, 74 arquivados, 12 preexistentes, um excluído por DTD/entidades.
- 11 residuais Lote 2 materializados: os 11 caminhos e tamanhos conferem com a listagem GitHub no HEAD fonte. Novo teste de SHA-256 de bytes dos residuais, dez XSDs 1.02 e 86 XSDs publicados/preexistentes preparado para execução em checkout integral/CI; NÃO COMPROVADO neste teste local isolado (sem todos os bytes).
- 37 municípios com 48 ocorrências de evidência primária no recurso existente; presença de campo não comprova operação: provedor 26, série RPS 1, tipo RPS 1, arredondamento 0, cancelamento 7, roteamento duplo 11. Nenhum município reúne os seis campos. Não preencher valores presumidos.
- #736 (separada, Draft) declara cinco confirmações oficiais recebidas: Ipojuca, Abreu e Lima, Navegantes, Cachoeirinha e Três Lagoas. Não incluídas como integradas neste HEAD; decisão e merge próprios, revisão da fila e cronograma sem apagar evidências. Não copiar conteúdo de e-mail privado ou promover fatos sem validação.

## Gates
Dois testes de partição e inventário executados diretamente em Python isolado PASS. Terceiro teste de integridade de bytes aguarda checkout integral/CI. Nenhuma homologação fiscal real; E2E NÃO COMPROVADO. Sem deploy, provedor ativado, monitoramento automático, transmissão ou PII. Preparar atualização dos sites somente após conclusão e aprovação humana da matriz documental versus operacional.
