# NFCore NAT — Lote 3 Centro-Oeste (GO/MT/MS/DF)
Data-base 22/12/2026. Base main 5ca114115771cc7a3abf89eb86e1faf4fffc41cf; #730 integrada com árvore idêntica à candidata; CI #4187, governança #3585, T2 #2097, pós-merge #4189 e governança #3587 PASS.

## Current → Target
Reconciliar 49 polos no Centro-Oeste com o catálogo nacional existente. Nenhuma alteração de runtime ou promoção de status fiscal. Preservar todos os bloqueios e o total 298 IBGE / 27 UFs / 38 grupos.

## Resultado
- GO, MT, MS: 16 municípios cada, 48 mantidos docs_ready_audit_pending. DF/Brasília (5300108): requires_br_network_check.
- 54 subpastas consultadas, 49 sem arquivos diretos visíveis (sem erro/paginação); 14 relatórios estaduais e 4 ocorrências de referências nativas lidos. Ausência de arquivo visível não comprova pasta vazia.
- Anápolis (5201108) XLSX 513.425 bytes, Barra do Garças (5101803) PDF 1.803.298 bytes: hashes recalculados exatamente iguais à curadoria #724. Os originais permanecem no Drive e o manifesto anterior registra revisão documental, não materialização. Não promover o XLSX a regra fiscal nem manual de fornecedor genérico a contrato municipal auditado.
- Três ocorrências do resumo NotaControl (Goiânia, Anápolis e Brasília), uma referência IN 15/2026 DF. Referências secundárias não substituem documentos oficiais auditados.
- Campo Grande (5002704): comunicado RPS original já na main via #730; referência cruzada única, sem duplicação.
- Nenhum município encerrado documentalmente neste incremento; solicitações e respostas externas continuam registradas e bloqueios de rede preservados.

## Gates
3 testes documentais direcionados executados diretamente em Python isolado (catálogo, inventário/hashes prévios, referência cruzada); CI #4190 do HEAD `f8fa713b4ddbafe4db16431b2687b8a7c42faad2` concluída FAIL: quality PASS, tenant-rls FAIL (PostgreSQL deadlock em setup ERP/Odoo, `DROP POLICY` concorrente com autovacuum ANALYZE; 1.492 pass, 9 skip, 1 erro); governança #3588 e completude Draft #2100 PASS. Causa observada em log; revalidação integral obrigatória no HEAD da atualização documental, sem alterar RLS/CI ou desabilitar testes. [Cronograma nacional](../coverage/NFCORE_NATIONAL_DOCUMENTARY_EXECUTION_SCHEDULE_2026-12-22.md). Nenhum deploy, ativação, alteração de runtime, transmissão ou monitoramento automático. T2 efetiva e merge somente após gates verdes e autorização específica.

## Integração — 22/12/2026
CI #4193 e governança #3591 PASS; T2 efetiva #2105 PASS; PR #732 merge `1d96cddb2060d364fe0a1d91782fad88517fdddb`. A main havia avançado pela #731, certificada no pós #4194; nenhum conflito e o delta do merge #732 em relação à main anterior corresponde exatamente aos oito caminhos/blobs da PR. [Pós-merge #4195](https://github.com/faabio3131/nf-core-v001/actions/runs/51064011089) e [governança #3593](https://github.com/faabio3131/nf-core-v001/actions/runs/51064010828) concluídos PASS no SHA integrado (quality, tenant-rls, execution-plan). Lote 3 CERTIFIED_DOCUMENTARY_RECONCILIATION; gate liberado para a candidata Draft do Lote 4. Nenhuma promoção fiscal.
