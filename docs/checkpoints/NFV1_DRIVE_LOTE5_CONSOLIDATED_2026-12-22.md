# NFCore NAT — Lote 5 Norte (AC/AM/AP/PA/RO/RR/TO)
Data-base 22/12/2026; base main a81ed25aec67ddc2c90c33c4d2ec07f7bd792c77 (merge #733, árvore idêntica à candidata). CI #4196, governança #3594 e T2 efetiva #2109 PASS; pós-merge #4199 e governança #3596 PASS. Gate pós-merge do Lote 4 satisfeito. Main atual 654bbd5a4c399dc13f9acb2bf06d3f206c02845b (merge #734); os 18 caminhos da #734 não se sobrepõem aos sete do Lote 5. Candidata para PR Draft, CI integral pendente.

## Current → Target
Reconciliar 42 códigos IBGE da Região Norte já catalogados, seis em cada UF, sem alteração de runtime ou promoção fiscal.

## Resultado
- 49 subpastas diretas (42 municipais, sete SEFAZ) listadas sem arquivos visíveis, erros ou paginação. Não inferir que estejam vazias; possíveis limitações de visibilidade, atalhos ou organização por relatórios.
- 14 relatórios estaduais nativos lidos; cada município consta por código IBGE ou nome nos dois relatórios de sua UF. Manifesto nominal registra caminhos, referências e status; nenhum novo original direto visível, nenhuma reprodução do conteúdo privado.
- 6 TO docs_audited; 12 AM/PA docs_ready_audit_pending; 24 AC/AP/RO/RR requires_br_network_check. Zero novos encerramentos, zero campos operacionais comprovados no catálogo existente neste recorte, zero autoridade runtime. Preservar solicitações externas e não inventar parâmetros.
- Catálogo 298 IBGE / 27 UFs / 38 grupos. Lote 6 será consolidação transversal, sem novos códigos. Nenhuma ativação, deploy, transmissão, homologação ou monitoramento automático.

## Gates
Dois testes documentais direcionados em Python isolado: PASS; CI integral, T2 efetiva e merge da candidata ainda não executados. [Cronograma nacional](../coverage/NFCORE_NATIONAL_DOCUMENTARY_EXECUTION_SCHEDULE_2026-12-22.md).

## Reconciliação concorrente — 22/12/2026
CI #4201, governança #3598 e T2 efetiva #2115 PASS no HEAD `255752ca6cadf9b81030ee49d1c3f2eca8cc934e`. #736 foi integrada na main `5b8cea5cfd3277a32e6a072a1e34dfcea43af01b` com cinco confirmações oficiais e alterações nos dois documentos comuns. Governança pós #3600 PASS; CI #4203 em execução na consulta. A candidata incorpora a main atual, preserva as confirmações e toda a matriz do Norte, altera somente o delta documental já autorizado. HEAD novo exige CI integral, governança e T2 efetiva; sem merge antes dos gates. Lote 6 preparado em branch separada, com dois testes de consolidação PASS, verificação integral de bytes pendente.

## Integração — 22/12/2026
HEAD reconciliado `f83a2789cece5088c7aceedf9f52999ea5b34ac2`: CI [#4204](https://github.com/faabio3131/nf-core-v001/actions/runs/51125419683), governança #3601, T2 #2118 PASS. Merge autorizado `9f193835ef90086e8ae39395a13afd601bda6844`, árvore idêntica `ae92e547082b407d5fa0589fb2c7ca252af78f4d`. Pós-merge [#4208](https://github.com/faabio3131/nf-core-v001/actions/runs/51149423843) e governança #3605 PASS (quality, tenant-rls, execution-plan). Lote 5 CERTIFIED_DOCUMENTARY_RECONCILIATION. #736 pós-merge #4203 e governança #3600 PASS, cinco confirmações preservadas, nenhuma promoção. Gate liberado para a candidata Draft do Lote 6.
