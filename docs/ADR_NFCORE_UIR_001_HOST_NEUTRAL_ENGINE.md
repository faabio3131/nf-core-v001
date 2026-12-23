# ADR-UIR-001 — Independência do motor fiscal em relação aos SaaS

## Estado da decisão e base de evidência

Decisão de Fábio registrada pelo supervisor Claude em 03/12/2026. A Onda 1 estabelece a neutralidade do motor, o congelamento da dívida por arquivo e a emissão em dois passos. Este bloco 1A registra a regra e instala a catraca sobre a base `574a83ea9d17fbd466bf3a75bcd954b2e7258d50`.

## Contexto

O NFCore já representa fatos comerciais com `FiscalOperationSnapshot`, registra os Product Contract Packs `fm.kordena`, `fm.iron`, `fm.vendedor-ia` e `fm.campaia`, disponibiliza SDKs e possui `validate_product_mutation_preflight`. Mesmo assim, há caminhos que decidem pelo nome do SaaS. O caminho HTTP não chama esse preflight. Há também uma divergência na emissão: `/v1/issuances` aceita apenas `document_id`, enquanto `contracts/v1` e o Iron Fit usam `operation` + `document`.

## Decisão

O NFCore é a autoridade fiscal. Cabe aos SaaS fornecer os fatos comerciais. Fora de `src/kordena_fiscal/contract_packs/`, nenhum código compara, ramifica ou autoriza por nome ou namespace de produto. Para admitir uma mutação, o NFCore exige identidade S2S autenticada, pack registrado, capability, readiness e binding fiscal. O nome alegado pelo cliente não concede autoridade.

O ingresso de um consumidor consiste em registrar seu pack e provisionar sua identidade e binding. Uma integração que exija mudar o motor para reconhecer o consumidor está reprovada. O contrato público, o runtime e os SDKs evoluem juntos. A emissão canônica tem dois passos: preparar e receber `document_id`, depois emitir com esse identificador. No bloco 1C, o formato antigo receberá erro claro que oriente a migração.

## Exceções e limites

- O Kordena mantém o motor local conforme WP-031 até decisão do proprietário.
- `fm-command-v2` está fora do escopo da Onda 1.
- A tabela legada `fm_iron_a1_delegations` passa a se chamar `fm_a1_delegations` pela migração aditiva v28 (decisão do proprietário em 21/12/2026, sem exceção na baseline). O nome antigo só permanece no DDL histórico da v23 e na própria v28. Aplicar a v28 em produção continua exigindo a aprovação de migração governada (N3).
- Bling é conector de entrada mantido pelo NFCore (como um provider), não consumidor do Fiscal Bridge.
- fm-nfcore é o namespace do próprio portal NFCore.

## Dívida congelada na base

A varredura leu 493 arquivos Python sob `src/`, excluindo apenas `src/kordena_fiscal/contract_packs/`. Cada ocorrência textual conta uma vez, inclusive em comentários, docstrings e SQL. A presença na tabela registra dívida de nomenclatura ou de implementação, sem autorizar novos usos. Os caminhos abaixo são relativos a `src/kordena_fiscal/`.

| Arquivo | Ocorrências | Motivo |
|---|---:|---|
| `persistence/iron_a1_delegation.py` | 17 | Constantes e SQL da delegação A1, incluindo o nome físico da tabela. |
| `persistence/postgres.py` | 16 | Registro da versão de esquema, imports e consultas da delegação A1. |
| `product/command_operational_usage_snapshot_api.py` | 1 | A docstring cita o repositório consumidor `iron-fit-backend`. |
| `runtime/api.py` | 3 | Composição da delegação A1 e leitura da configuração de origem do consumidor. |
| `runtime/fiscal_runtime.py` | 2 | Duas verificações explícitas do namespace na autoridade de vendas. |
| `runtime/governed_sales_bridge.py` | 2 | Descrição do adaptador e constante de namespace do consumidor. |
| `runtime/sales_preparation.py` | 1 | Condição por namespace na preparação da venda. |
| `security/s2s.py` | 1 | Restrição explícita do namespace no escopo S2S. |
| `web/app.py` | 7 | Parâmetros e montagem da delegação A1 na aplicação HTTP. |
| `web/iron_a1_delegation.py` | 36 | Rotas, configuração, identificadores e documentação da delegação A1. |
| `web/native_sale_preparation.py` | 1 | Condição por namespace na preparação nativa da venda. |

A baseline de 87 ocorrências em 11 arquivos fica em `tests/hardening/test_uir_001_host_neutral_engine.py`. Cada arquivo tem seu próprio limite. Ocorrência nova ou aumento reprova o teste. Uma redução exige baixar a contagem no mesmo bloco e remover a entrada ao chegar a zero. A catraca mede texto por arquivo; trocas com saldo idêntico, nomes construídos dinamicamente e a semântica da autorização exigem revisão de código.

## 1B — capacidades de extensão declaradas no pack

O descritor declara extensões do Bridge em um conjunto imutável de nomes de capacidade, vazio por padrão. Apenas o pack de vendas declara `fiscal.sale.prepare`, `fiscal.governance.read`, `fiscal.governance.propose` e `fiscal.sale.governed.prepare`. A fronteira S2S, o executor e os handlers consultam o registro pelo namespace exato. A ausência de pack ou de declaração nega o acesso. Homologação, grant exato e vínculo de origem continuam obrigatórios.

A catraca lexical passou de 87 para 80 ocorrências em seis arquivos. Uma segunda catraca examina por AST comparações explícitas de namespace e exige baixar o saldo quando há redução. O preflight de mutação segue para depois do bloco 1C.

## Plano da Onda 1

| Bloco | Entrega |
|---|---|
| 1B — Porteiro | Substituir decisões por nome pela declaração de extensão no pack. Reduzir a baseline à medida que as ocorrências desaparecem. |
| 1C — Contrato | Alinhar contrato público, runtime e SDKs com a emissão em dois passos e o erro de migração. |
| 1D — Consumidor sintético | Provar que um quinto consumidor entra por pack, identidade e binding, sem alteração no motor. |
| 1E — PR #641 | Retomar a integração da #641 sob a regra constitucional e verificar sua aderência. |

## 1C-1 — contrato v2 e conformidade

A versão major do contrato documenta o Bridge nas URLs existentes em `/v1/`. Emissão e reconciliação recebem a referência do documento preparado. Para um corpo legado autorizado com chave de idempotência, o Bridge devolve HTTP 400 e `CONTRACT_MIGRATION_REQUIRED`. A ausência da chave mantém precedência e produz `MISSING_IDEMPOTENCY_KEY`. A conformidade envia exemplos ao app HTTP e confere por operação a tolerância ou rejeição de campos extras.

Mudança de formato no runtime sem atualizar contracts/v2 e o teste de conformidade está reprovada.

## 1C-0a — consulta de capacidades governada

A composição conecta `queryCapabilities` e o Portal à mesma instância de `CapabilityReadinessService`, com fonte versionada de declarações inicialmente vazia. O resolvedor compartilhado deriva jurisdição do perfil efetivo no escopo fiscal autorizado. Nenhum dado de jurisdição informado pelo consumidor substitui essa autoridade. Ausência de declaração tem projeção HTTP 200 `CONTRACT_ONLY`, `capabilities=[]`, versão `undeclared` e proveniência `nfcore:capability-declarations:v<DECLARATION_VERSION>:undeclared`; no Portal, `not_declared`, `CAPABILITY_NOT_DECLARED`, `CONTRACT_ONLY`, `actions=[]`. Ausência de perfil/unidade/ambiente permanece bloqueada. Ambiguidade não equivale a ausência. `require_action` continua fail-closed. Nenhuma regra real, autorização fiscal, novo endpoint ou promoção de readiness.
