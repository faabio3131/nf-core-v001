# NFCore NAT — Lote 4 Nordeste (AL/BA/CE/MA/PB/PE/PI/RN/SE)
Data-base 22/12/2026; base main 1d96cddb2060d364fe0a1d91782fad88517fdddb (merge #732). CI #4193, governança #3591, T2 efetiva #2105 PASS; pós-merge #4195 e governança #3593 PASS, reconfirmados no SHA integrado. O delta do merge em relação à main anterior (#731) corresponde exatamente aos oito blobs da #732. Gate pós-merge do Lote 3 satisfeito; candidata consolidada na branch `docs/nfcore-drive-lote4-nordeste-consolidated-20261222` para abertura em Draft.

## Current → Target
Reconciliar os 84 códigos IBGE do Nordeste já catalogados, usando o material do Drive, sem alteração do catálogo/runtime ou promoção fiscal.

## Resultado
- AL 6, BA 16, CE 16, MA 6, PB 6, PE 16, PI 6, RN 6, SE 6. 93 listagens diretas (84 municipais e nove comuns) sem arquivos visíveis, sem erros/paginação; não inferir que estão vazias.
- 24 relatórios estaduais nativos lidos e cruzados por IBGE/nome com os dois relatórios por município. Nenhum original direto novo visível; nenhuma reprodução de conteúdo privado. Relatórios não são provas primárias.
- 52 docs_audited preservados; 26 docs_ready_audit_pending (16 CE, 10 PE onda 2); seis PI requires_br_network_check. Nenhum município recém-encerrado. Os seis campos técnicos permanecem não comprovados neste recorte pelo catálogo existente; nenhuma URL, provedor ou parâmetro inferido.
- A matriz nominal de todos os 84 municípios, fonte e pendências está no manifesto; pedidos externos permanecem abertos. Materializar originais quando disponíveis e comprovados; não preencher defaults.
- Catálogo 298 IBGE/27 UFs/38 grupos, zero autoridade de runtime. Sem deploy, ativação, homologação ou monitoramento.

## Gates
Dois testes documentais direcionados executados diretamente em Python isolado: PASS; CI integral da candidata Draft pendente; T2 efetiva e merge não executados. [Cronograma nacional](../coverage/NFCORE_NATIONAL_DOCUMENTARY_EXECUTION_SCHEDULE_2026-12-22.md).
