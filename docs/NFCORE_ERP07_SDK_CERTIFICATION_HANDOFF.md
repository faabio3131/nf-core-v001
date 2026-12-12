# ERP-07 — SDK e sandbox de certificação

**CURRENT — 12/12/2026 — ERP-07 DONE_CERTIFIED_INTERNAL; ERP-08 em execução.** #680 MERGED na main `989da84ba58ee7244609a9ddff971efea29d6660`, candidata `a03a5b31ec272202e0b07fcea153765c6b180a12`, identidade de conteúdo confirmada. CI pré-merge #3990, gov #3394, T2 efetiva #1842, [CI pós-merge #3991](https://github.com/faabio3131/nf-core-v001/actions/runs/48920870403) e gov #3395 SUCCESS. 8.455 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS (8.618 PASS), Mypy 528, 48 passos PASS/1 skip RFB cache HIT; auditorias de dependências verdes. Master 29/51 (56,86%), ERP 7/18, Central 22/22, externas 0/6. ERP-08 autorizada e única frente ativa na branch `feat/nfcore-erp08-bling-universal`: fatia nativa inicial, manifesto Bling v3 pinado e registry fechado, projeção da instalação canônica, gates de webhook/worker/OAuth ativo, provas SQLite/PostgreSQL escritas. Ainda não certificada: CI, auditoria completa de composições/ciclo/capacidades, T2, autorização e pós-merge pendentes. Pin OpenAPI histórico preservado; drift externo não comprovado nesta sessão. ERP-09 bloqueada. Master XLSX `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-12-12_ERP07_CERTIFICADA.xlsx` SHA-256 `b09831666e7532f7d631a18eaf69f3ed10a8276d2102dd347b7b16f6f9855730`, 277 fórmulas preservadas, 0 violações de trava. Preservar OLIST-G01–G15, 51 internas, 18 ERP, 59 IDs históricos, ERP-16 antes ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. Production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada. Sem deploy.

**Handoff ERP-08:** [Bling universal](NFCORE_ERP08_BLING_UNIVERSAL_HANDOFF.md).

## Implementação e mapa de impacto

| Critério | Implementação e prova escrita |
|---|---|
| SDK e templates executáveis | erp_sdk.py, erp_sdk_cli.py; geração de bytes canônicos e digest candidato, pin de fonte independente; comando e fixture versionada; saída sem aprovação automática, rejeição de versão/estrutura/pin inválidos |
| Registry e compatibilidade | ErpConnectorRegistry existente; comparação conservadora de identidade, engine, fonte, perfil, operações/capacidades/protocolo/modo/record kinds; nova versão explícita; alteração incompatível exige revisão |
| Mapping | build_mapping_candidate compõe ERP-05 com resolução ativa, manifesto/source/config pins; compila motor existente; prova de inversão e mapeamento v1/v2; perfil obsoleto recusado |
| Transportes simulados | FixturePullTransport limitado por operação/seleção/páginas/bytes, falha única e assinatura existente; FixtureMirrorTransport vinculado a grant/digest/key, confirmação e perda de ack; in-process, sem I/O real |
| Onboarding e upgrade | tests/contracts/test_erp_sdk.py: novo ERP por declaração, duas versões, pull após timeout, HTTP mapped event, idempotência semântica entre versões, replay, conflito, assinatura, rejeição de mapping incompleto e revogação, worker único e SQLite/PostgreSQL |
| Credenciais | tests/contracts/test_erp_credentials.py: SDK gera manifestos v1/v2, gateway ERP-04 real com S2S/vault/egress/consentimento e nova referência versionada; grant e segredo anteriores não servem; aprovação explícita de novo binding; mapping, fechamento de material, revogação; tenant sintético único no PostgreSQL |
| Espelho | tests/contracts/test_erp_mirror.py: reutiliza arquivo, projeção, grant, outbox e worker reais; transportes rejeitam grant/chave/digest divergentes e confirmam publicação única depois de ack perdido; SQLite/PostgreSQL |
| Bling referência | contrato pinado v3 e fixture ERP-02 já existentes; valida referência de venda e total, sem execução de referência-only ou alteração de Bling; provider_xml_import=false preservado |
| Guia | [SDK e instruções reproduzíveis](../sdks/erp/README.md), contrato/fixture versionados, comando CLI, composição de portas e suites |
| Áreas protegidas | TaxRuleEngine, regras fiscais, produção, schemas/migrations, autenticação/RBAC, autoridade tenant/unidade, Bling runtime e integrações reais: nenhum delta funcional autorizado |

## Evidência

A primeira CI #3973 no HEAD inicial `9c48044f` passou Ruff/Mypy e governança #3377, completude Draft #1822; a execução integral foi cancelada durante a ampliação da candidata, não atribuir PASS a ela. Provas escritas posteriormente aprovadas no HEAD final pela CI #3990 e pós-merge #3991, incluindo SQLite/PostgreSQL. Testes focados locais Windows iniciados em clone isolado, sem DSN PostgreSQL; não atribuir resultado até retorno verificável.

Fechamento: CI #3990, governança #3394, T2 #1842 e autorização expressa; merge #680 com conteúdo idêntico; CI pós-merge #3991 e governança #3395 SUCCESS. 8.618 PASS, 0 FAIL. ERP-07 certificada internamente; ERP-08 liberada. Certificação interna não é homologação externa.

Limites: credenciais e transportes são exclusivamente sintéticos, acesso real a provedores não demonstrado; SDK não aprova manifesto, perfil, instalação ou egress, nem autoriza emissão. O manifesto Bling de referência histórica permanece reference_only; ERP-08 evolui a composição nativa em candidata. Nenhum transporte de rede real, credencial produtiva, mount, deploy ou efeito fiscal. Preservar OLIST-G01–G15, 51 internas, 18 ERP, 59 IDs históricos, ERP-16 antes ERP-13, T23 após ERP-15, N2 SALES e production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff`.
