# UIR-001 — reconciliação 1E da PR #641

Checkpoint: 2026-12-07. **Candidata de construção, não certificada.**
Autoridade: ADR-UIR-001, ADR-UIR-002, AGENTS.md, código e evidências GitHub.

## CURRENT e escopo congelado

- main: `db68b498ef747108e1eccebcbba5172f8c64cfa9`, PR #669 integrada.
- CI pós-merge: [47938444165](https://github.com/faabio3131/nf-core-v001/actions/runs/47938444165);
  governança [47938444265](https://github.com/faabio3131/nf-core-v001/actions/runs/47938444265).
- Certificação: [#447, checkpoint 7499265050](https://github.com/faabio3131/nf-core-v001/issues/447#issuecomment-7499265050).
- production: `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff`, preservada.
- #641: OPEN/Draft, HEAD `30273674480cde9b6af6a04b08ca5a63f03fdad8`, somente leitura.
- Preservar #639, #641, #642, #653, #664 e a preparação da cobertura nacional.
- Nenhum merge amplo/cherry-pick da #641; nenhum deploy, migration, credencial real,
  transmissão real, alteração de SDK externo, promoção de capability ou produção.

## Reconciliação da ordem

| Bloco | Autoridade / situação |
|---|---|
| 1A | #645, guarda constitucional |
| 1B | #646, admission declarativa |
| 1C-1 / capabilities | #647 / #648 |
| 1C-2a | #649, ADR-UIR-002 |
| 1C-2b-1 a 5 | #665 a #669, preparação neutra e provas cumulativas |
| 1D | Prova absorvida em #669: quinto pack sintético e cinco famílias, sem novo motor. Não reconstruir. |
| 1E | Reconciliar #641 seletivamente sobre main certificada; em construção. |

## Mapa de impacto da #641

| Delta histórico | Decisão de reconciliação |
|---|---|
| contracts/v1/extensions/sales-governance.schema.json | Não expandir venda a NFS-e; preservar extensão genérica v2 e contrato legado. |
| application/service.py | Callback de preparação substituído pelo UoW canônico da #667. Aproveitar guarda de ciclo de vida sem nome de consumidor. |
| runtime/governed_nfse_preparation.py | Núcleo paralelo supersedido por nfse_preparation_core.py / atomic_service_preparation.py / governed_service_nfse.py. |
| runtime/governed_sale_review.py | Preservar classificação da venda; revisão reutilizável de serviço já implementada. |
| runtime/governed_sales_bridge.py | Não portar flag específica nem despacho por nome; classificação-only permanece. |
| runtime/governed_sale_origin.py | Reutilizar conceito de origem histórica; para serviço usar recibo e selo já existentes, não criar ledger/HMAC paralelo. Origem das vendas legadas requer delta separado. |
| runtime/provider_issuance_handler.py | Reutilizar ISSUE e RECONCILE canônicos com autoridade autenticada, sem roteamento por produto. |
| runtime/fiscal_runtime.py | Somente envelope interno tipado, nunca aceito como autoridade do cliente. |
| security/s2s.py | Não portar decisões por namespace; grant exato na admissão de documento governado. |
| runtime/canonical_fiscal_composition.py / provider_operation_wiring.py | Reutilizar wiring atual; não introduzir segredo de governança específico no caminho genérico. |
| gateway/nfse_nacional_homologation.py | Não transportar exceções cegamente; verificar regressão de pre-dispatch e equivalência em bloco de gateway próprio. |
| tests/runtime/test_governed_sales_http.py / test_p2_nfse_production_gate.py / tests/web/test_native_nfse_preparation_http.py | Reconciliar cenários remanescentes sem substituir testes certificados nem promover fixtures. |
| Handoff histórico #641 | Mantido como referência; não equivale à certificação. |

## Primeira fatia de 1E — origem de serviço e recuperação independente

CURRENT: ISSUE exige ação fiscal declarada, mas o vínculo externo original não é
reconstituído do recibo selado na fronteira de ciclo de vida. RECONCILE já
recupera resultados incertos sem nova emissão, porém falta admissão específica
do documento de serviço governado equivalente à de ISSUE.

TARGET desta fatia: HTTP recebe apenas document_id, chave e escopo autorizado.
Executor exige pack registrado com extensão de preparação, grant S2S exato,
homologação e capability de ciclo de vida correspondente. Autoridade tipada
interna alcança o mesmo handler e aplicação existentes. Documento preparado,
binding exato, chave canônica de origem, fingerprint e selo são lidos do
arquivo/ledger existentes. Ausência, inconsistência ou escopo divergente
bloqueiam sem reconstruir recibo. ISSUE revalida no preview e na transação de
claim; RECONCILE exige declaração independente antes de consulta e revalida
antes de persistir resultado. Recuperação não depende da vigência da revisão
de preparação e não transmite novamente. Nenhum documento legado tem o
contrato alterado nesta fatia; matriz real permanece vazia.

Aceite: regressões de 1C-2b-4/5 e recuperação legada, catraca de neutralidade,
contrato v2, testes SQLite e PostgreSQL isolado, matriz de grant/ação/escopo,
selo ausente/corrompido, recuperação autorizada/rejeitada/pendente e replay,
nenhum novo número/reserva nem nova autoridade. CI integral, revisão segregada,
T2 e autorização expressa precedem qualquer merge.

## Pendências explícitas

- Completar as provas da primeira fatia no HEAD da candidata (inclusive PG real,
  falhas de concorrência/alias, regressões cumulativas, revisão independente).
- Reconciliar origem histórica e ciclo de vida de vendas NF-e/NFC-e sem exigir
  prefixos/flags de consumidor como autorização, sem duplicar autoridade de
  preparação e sem alterar dados legados.
- Reconciliar revalidação de revisão/policy/provider no primeiro despacho
  (não confundir autorização de nova emissão com recuperação histórica);
  especificar política para cada ação/pack e recuperação após revogação.
- Decisão explícita para eventual novo caso de serviço no pack SALES, conforme
  ADR-UIR-002. Não declarar integração fiscal da contraparte concluída.
- Reconciliar provas de gateway, NF-e/NFC-e/NFS-e, SDK e compatibilidade da #641
  antes de decidir se pode ser superseded. #641 permanece intacta.
- Aviso Node20 já conhecido e não bloqueante; nenhuma homologação fiscal real.
- Certificação independente consolidada Claude Code permanece obrigatória.

Este handoff não declara DONE_CERTIFIED_INTERNAL para 1E nem encerra #447.

## Evidências locais da candidata

- Ruff nos quatro módulos alterados e no novo teste: PASS.
- `git diff --check` no delta de código/contrato: PASS.
- `test_uir_1e_service_lifecycle.py`: nove cenários SQLite passaram;
  nove variantes PostgreSQL skipped por DSN dedicado indisponível na sessão.
- Regressão 1C-2b-4, 1C-2b-5, recuperação NFS-e e catraca host-neutral:
  execução local exit 0 (variantes PG sem DSN skipped).
- Mypy e CI remota são gates separados; resultado local não certifica a PR.
- Template local de PR estava modificado antes da edição; excluído do escopo.
