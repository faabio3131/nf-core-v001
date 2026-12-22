# NFCore NAT — Lote 6: consolidação transversal nacional (certificado documentalmente)
Data-base 22/12/2026. Main 9f193835ef90086e8ae39395a13afd601bda6844, merge #735 com árvore idêntica à candidata f83a2789cece5088c7aceedf9f52999ea5b34ac2; CI #4204, governança #3601 e T2 #2118 PASS. Pós #4208 e governança #3605 PASS. Gate pós-merge do Lote 5 satisfeito; preparação da PR #739 (histórico). #736 integrada e pós #4203/governança #3600 PASS; cinco confirmações preservadas no registro canônico. Master, cronograma e fila sincronizados nesta candidata.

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
- #736 integrada: cinco confirmações oficiais recebidas (Ipojuca, Abreu e Lima, Navegantes, Cachoeirinha e Três Lagoas) preservadas no [registro canônico](../coverage/NFCORE_MUNICIPAL_OFFICIAL_CONFIRMATIONS_2026-12-22.md), pós #4203 PASS. Não alteram os números ou a autoridade do catálogo. #737 (roteamento RS) permanece separada. #738 (UI) integrada paralelamente, sem sobreposição com o delta documental do Lote 6; #740 permanece separada. Não copiar conteúdo de e-mail privado ou promover fatos sem validação.

## Gates da preparação (histórico)
Três testes de partição, inventário e referência das cinco confirmações executados diretamente em Python isolado PASS. Teste de integridade de bytes aguarda checkout integral/CI. Nenhuma homologação fiscal real; E2E NÃO COMPROVADO. Sem deploy, provedor ativado, monitoramento automático, transmissão ou PII. Preparar atualização dos sites somente após conclusão e aprovação humana da matriz documental versus operacional.

## Correção de CI — 22/12/2026
CI [#4209](https://github.com/faabio3131/nf-core-v001/actions/runs/51160419073) do HEAD `e52a383dc8ae1383bbd44ba2461e72c0e3a5600a`: quality FAIL no Ruff I001 (ordem dos imports do teste documental), tenant-rls PASS; governança #3606 e completude Draft #2125 PASS. Correção restrita à ordem indicada pelo Ruff, sem retirar testes, relaxar regras ou modificar a integridade de bytes. Main avançou para `580abd1d5a47fa15e3be731a92b8690bd124bb8e` (UI #738), onze caminhos sem sobreposição com os sete da candidata. Nova CI integral obrigatória; nenhuma homologação ou ativação.

## Integração — 22/12/2026
HEAD `71125ef2ef8e7edfb89c25c16625ab7fad8e2380`: CI integral [#4212](https://github.com/faabio3131/nf-core-v001/actions/runs/51163446780), governança #3609 e T2 [#2129](https://github.com/faabio3131/nf-core-v001/actions/runs/51171635299) PASS. Quality: Ruff PASS; Pytest 10.316 PASS, 9 skips registrados (nenhum do Lote 6); Playwright 145 PASS. Tenant-RLS PASS. Merge autorizado `455ed7c5d953d9809e22890d2c8b5bb78f5fad54`, árvore idêntica `2ef0c6d2ba2643608d5bbfb1efe9500f3c3a169b`. [Pós-merge #4215](https://github.com/faabio3131/nf-core-v001/actions/runs/51174707026) e [governança #3611](https://github.com/faabio3131/nf-core-v001/actions/runs/51174706949) concluídos PASS no SHA integrado; quality, tenant-rls e execution-plan verdes. Os seis lotes estão integrados; 298 códigos únicos, 27 UFs, 38 grupos; 128 docs_audited, 116 docs_ready_audit_pending, 54 requires_br_network_check, zero promoção. Nenhum deploy, ativação ou monitoramento automático. Certificação final documental confirmada em 22/12/2026. Pytest pós-merge 10.316 PASS, 9 skips registrados (nenhum do Lote 6); Playwright 145 PASS; PostgreSQL/RLS 1.508 PASS, 9 skips, uma advertência. Não somar suítes sobrepostas. Teste do Lote 6 de SHA-256 dos bytes foi incluído no Pytest integral, sem skip do Lote 6. Main avançou paralelamente para ad32e486ca874204f15390828bb5358a795e2b83 em nove caminhos da interface/testes Web, sem sobreposição com os quatro documentos de fechamento. Próxima ação: revisão humana da matriz abaixo antes de atualização de sites, lotes de evidências externas conforme recebimento. #737 segue candidata separada; sem promoção de status.

## Parecer documental versus operacional — para decisão humana
- GO: reconciliação do recorte prioritário documental, seis lotes, 298/298 IBGE, 27/27 UFs, 38 grupos. Integridade e rastreabilidade aprovadas no SHA integrado, sem faltantes, duplicações, dependência concorrente ou autoridade de runtime concedida.
- PENDÊNCIAS: 128 docs_audited, 116 docs_ready_audit_pending, 54 requires_br_network_check; 37 municípios com evidência primária no recurso existente, nenhum com seis campos completos. 19 encerramentos declarados pelo proprietário e 24 pendências externas no recorte SP/MG não equivalem a homologação.
- NO-GO: afirmar que todos os 298 municípios estão habilitados para emissão real ou que todos os municípios do Brasil estão cobertos operacionalmente. Homologação, provas de rede BR/A1/mTLS, respostas municipais e segurança de produção têm gates próprios. Não atualizar sites, transmitir ou ativar provedores sem autorização e evidência.
- Publicar/curar novos documentos por lote consolidado sempre que possível; agrupar por região, UF ou família de provedor, deduplicar por hash e atualizar Master/fila/cronograma no mesmo incremento. Não mascarar bloqueios; não monitorar CI automaticamente.
