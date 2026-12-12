# ERP-07 — SDK e sandbox de certificação

**CURRENT — CANDIDATE_UNCERTIFIED.** Base certificada ERP-06: PR #679 MERGED em `5e830f0e1f8d26defd2782eee2982fa143fd5523`, CI #3972 e gov #3376 SUCCESS (8.603 PASS; 1 skip preexistente). Master 28/51 (54,90%), ERP 6/18. Proprietário autorizou execução integral da ERP-07; PR #680 Draft, única frente ativa. ERP-08 bloqueada.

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

A primeira CI #3973 no HEAD inicial `9c48044f` passou Ruff/Mypy e governança #3377, completude Draft #1822; a execução integral foi cancelada durante a ampliação da candidata, não atribuir PASS a ela. Novas provas escritas, ainda **NÃO COMPROVADAS** no HEAD final até revisão da CI. Testes focados locais Windows iniciados em clone isolado, sem DSN PostgreSQL; não atribuir resultado até retorno verificável.

Gates obrigatórios: CI integral e governança no HEAD exato, logs/critério de aceite, T2 efetiva, autorização específica de merge, identidade do conteúdo e pós-merge. Somente então Master 29/51 e ERP 7/18; ERP-08 não inicia por PASS parcial. Certificação interna não é homologação externa.

Limites: credenciais e transportes são exclusivamente sintéticos, acesso real a provedores não demonstrado; SDK não aprova manifesto, perfil, instalação ou egress, nem autoriza emissão. Bling permanece reference_only até ERP-08. Nenhum transporte de rede real, credencial produtiva, mount, deploy ou efeito fiscal. Preservar OLIST-G01–G15, 51 internas, 18 ERP, 59 IDs históricos, ERP-16 antes ERP-13, T23 após ERP-15, N2 SALES e production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff`.
