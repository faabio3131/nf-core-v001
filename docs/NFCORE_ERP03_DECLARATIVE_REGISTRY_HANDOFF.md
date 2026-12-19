# ERP-03 — Registry e runtime declarativo de conectores

**Estado:** DONE_CERTIFIED_INTERNAL — #676 integrada em `0f4c23d63cccf94e2d87a299c7556631d32005c6`, árvore `fc0de6fbb9a060a396aa759257fb8c3a28de9b4b` idêntica; CI #3935, T2 #1776, gov #3339, CI pós-merge #3936 e gov #3340 SUCCESS. 8.238 Python, 128 Playwright, 32 frontend, 3 SDK TS (8.401 PASS), 1 skip preexistente, 48 passos PASS/1 skip condicional. ERP-04 liberada sob autorização expressa; escopo externo permanece não homologado. Base original `592eae0967a410e418592d32c3691efda01a37cf`.

## CURRENT → TARGET e mapa de impacto

CURRENT: ProductContractPackRegistry é a autoridade de declarações de produtos FM e não deve virar cadastro de ERPs; BlingInstallationRepository e os ports de integração Bling permanecem a autoridade existente do fluxo Bling. ERP-02 fornece ExecutionScope/ErpInstallationBinding, schema de fatos e validate_erp_ingress. O novo registry é um catálogo declarativo de **fornecedores ERP**, não outra identidade, autorização ou persistência. A resolução exige um port da autoridade de instalação existente/composta, sem aceitar claims do JSON. A implementação concreta universal de credenciais/instalação e seus controles transacionais pertence a ERP-04/06/08; não alegar que o port já foi conectado à produção.

| Artefato | Responsabilidade |
|---|---|
| contracts/erp/v1/schemas/connector-manifest.schema.json | Manifesto v1 fechado: provider/product/product_version/revision, engine, source contract pin, configuration profile/schema, operations/capability/protocol/delivery/schema/record kinds |
| contracts/erp/v1/schemas/installation-selection.schema.json | Projeção read-only da configuração selecionada; nunca desserializar como autoridade |
| src/kordena_fiscal/integrations/erp_contracts/*.json | Cópias empacotadas, igualdade byte a byte |
| integrations/erp_registry.py | ErpConnectorRegistry, ErpConnectorKey, descritores imutáveis, ErpInstallationSelection, ErpInstallationAuthority, ErpConnectorRuntime |
| contracts/erp/v1/examples/connector-manifests.json | Dois provedores sintéticos por configuração + referência Bling v3 baseada no contrato pinado existente |
| tests/contracts/test_erp_connector_registry.py | Provas de extensão, versões/pins, configuração, isolamento, revogação e fail-closed |
| Dockerfile.api/worker e CI | Extra erp instalado nas imagens, auditoria adicional do grupo extra, verificação dos dois validadores empacotados; nenhum gate removido |

## Invariantes e decisões

- Manifesto bytes UTF-8 até 64 KiB, JSON fechado e chaves únicas; reutiliza canonical_erp_json, sem float/NaN/controle/Unicode inválido. Hash SHA-256 exato dos bytes deve ser informado pela composição confiável; referência/hash do contrato de origem deve coincidir com pins aprovados, sem resolver URL, path ou schema arbitrário. O exemplo sintético fixa SHA-256 do schema ERP-02; Bling fixa OpenAPI oficial já versionado no contrato existente. Não declarar prova de atualização externa.
- Catálogo imutável por chave exata (provider, product, product_version), sem latest, fallback, aliases ou duplicidade; cada operação é única, capabilities e protocolos explícitos. Alterar manifesto exige nova composição e pin de instalação correspondente, não atualização silenciosa. A referência Bling registra apenas operações pinadas + ingresso de eventos existente, sem substituir runtime atual.
- Seleção de instalação vem de ErpInstallationAuthority.resolve_active(scope), que deve resolver uma instalação ativa única por partição canônica; binding devolvido deve corresponder exatamente a host/tenant/unidade/ambiente/correlation e installation_id. Pin, profile e conjunto de operações habilitadas devem corresponder ao catálogo. Configuration_reference é opaca (não segredo, URL ou path), revision positiva; projection read-only não autoriza criação/ativação. O runtime reconsulta a autoridade em toda chamada, sem cache de seleção. Persistência, fencing e prova de revogação concorrente durável ficam ERP-04/06.
- Engine permitido no runtime: canonical_facts_sandbox (somente facts.validation; protocolo in_process) ou reference_only (sem execução). Sandbox explicitamente habilitado e ambiente fiscal homologation; desativado por padrão, nunca executa em production. Chama o único validate_erp_ingress de ERP-02 e verifica modo e kind permitidos. Sem eval/exec/dynamic import por configuração, rede, leitura arbitrária de arquivos, autorização fiscal, retorno externo, persistência ou efeito. Receipt continua validated_not_persisted. ErpInstallationAuthority não é nova implementação de identidade.
- O novo provedor sintético é provado com outro manifesto e seleção autorizada, sem mudar Core, engine ou validador; não é conector real. ERP-07 prova harness/SDK e ERP-08 integra Bling. Não antecipar OAuth/segredos (ERP-04), mapeamento (05), sincronização (06), conectores reais (08–12), exportação, Portal, escala ou certificação externa.
- Dependência ERP opcional isolada conforme correção #3932; imagens API/Worker declaram o extra e CI mantém pip-audit base, acrescenta auditoria estrita das dependências ERP a partir de pyproject e smoke import/schema dos dois validadores nas imagens. Não alterar as quatro dependências base nem teste V2-12. Mudança de pipeline é extensão de segurança específica, não redução de gates. Referência pública do pip-audit: https://github.com/pypa/pip-audit.

## Gate e evidências

Testes novos: schema público/empacotado e projeção; dois provedores sintéticos; seleção exata de versões, hash, operação e referência Bling; scripts, URLs, segredos, capabilities fiscais, versões/protocolos/schema desconhecidos, duplicatas e limites; identidade/instalação/estado/configuração/pin/revogação e operação por escopo; modo e tipo de registro, claims de conta, sandbox disabled/production. A CI remota deve comprovar execução; testes escritos não são resultado. E2E deste bloco é composição de registry → seleção → validador → receipt em sandbox in-process. E2E HTTP/DB/ERP real, autenticação/credenciais, persistência de instalação, efeitos externos e homologação: NÃO COMPROVADO; fases respectivas. CI/T2 efetiva/merge específico/pós-merge obrigatórios. Master 24/51, ERP 2/18 até certificação; depois 25/51 (49,02%), ERP 3/18. ERP-04 permanece bloqueada. Sem deploy.

## Fechamento definitivo — 10/12/2026

[CI pós-merge #3936](https://github.com/faabio3131/nf-core-v001/actions/runs/48628888318) e [gov #3340](https://github.com/faabio3131/nf-core-v001/actions/runs/48628888535) SUCCESS. Master 25/51, ERP 3/18. ERP-04 em candidata: [handoff](NFCORE_ERP04_CREDENTIAL_GATEWAY_HANDOFF.md). Nenhuma mudança de produção.
