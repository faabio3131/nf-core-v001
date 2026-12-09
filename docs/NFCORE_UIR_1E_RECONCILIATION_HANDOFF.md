> **CURRENT — 09/12/2026 — DONE_CERTIFIED_INTERNAL da reconciliação 1E:** #641 MERGED em `a25c87aa57d0f33d7c9bc9505db031d28123180f`; [CI pós-merge #3921](https://github.com/faabio3131/nf-core-v001/actions/runs/48333204014) SUCCESS (8.126 Python PASS/1 skip, 127 Playwright, 31 frontend, 3 SDK; 47 etapas aprovadas), governança #3325 SUCCESS. Mapa de deltas concluído e gates internos aprovados. SALES/NFS-e exige decisão N2 própria; não equivale a integração operacional real. Única PR aberta #639/T21; sem deploy.

> **HISTÓRICO — 09/12/2026 — #664 DONE_CERTIFIED_INTERNAL; #641 reconciliação final em candidata.** Main `2212f820b9f5b5247dff1fd846b2482a39391a65`, [CI pós-merge #3919](https://github.com/faabio3131/nf-core-v001/actions/runs/48293498531) SUCCESS (8.124 Python, 1 skip, 127 E2E, 31 frontend, 3 SDK), governança #3323 e Contabo #378 aprovadas. Consolidação documental encerrada; somente #641 e #639 abertas. Retomar a #641 na própria branch sobre esta base, preservar HEAD histórico e absorver seletivamente os 16 deltas: motor neutro #665–#669 e guardas #670/#671 já integrados; candidato remanescente de gateway classifica recusa certa de schema antes do A1/I/O e adiciona duas regressões duráveis. [Mapa integral e contrato de entrega](NFCORE_ATENDEVENDEIA_FISCAL_CLOSURE_HANDOFF.md) contém escopo, provas e pendências. CI do novo HEAD, T2, merge autorizado e pós-merge ainda obrigatórios. SALES continua NF-e/NFC-e conforme ADR-UIR-002; caso de serviço novo exige N2 declarativa, sem promover readiness. #639/T21 é a próxima frente após fechamento 1E; T22 permanece bloqueada pela T21. Production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` intacta; publicação anteriormente autorizada depende dos gates do host. Auditoria independente apenas ao final da V1. Snapshots abaixo históricos quanto aos fatos supervenientes; sem mudar percentuais, checkboxes, IDs, flags ou ordem canônica.

> **HISTÓRICO — 09/12/2026:** #670 e #671 integradas e aprovadas em CI pós-merge, main `aa852ea75df5a409f47fb5bb4f4b0c3dcaca29a1`, [CI #3917](https://github.com/faabio3131/nf-core-v001/actions/runs/48235278836) SUCCESS. Fatias de origem governada de serviço e venda concluídas no escopo de engenharia/testes. **#641 não encerrada**: verificar as lacunas remanescentes do mapa de impacto abaixo (gateway/pre-dispatch, regressões, SDK, decisão declarativa SALES) e só superseder com prova de absorção/resolução. A auditoria independente fica para o final da V1; não declarar parecer Gemini novo. Nenhuma nova autoridade, promoção de capacidade real ou deploy. Seguir [fila única](audit/NFCORE_PR_RECONCILIATION_LEDGER_CURRENT.md); snapshots anteriores são históricos nos fatos atualizados.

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

## R2 — correções do parecer independente R1 (07/12/2026)

O parecer R1 sobre o HEAD e66f87312cd26fa38caf5191ce88b2fcb984ab61
foi REQUEST_CHANGES apesar da CI #3904 verde.
Registro: https://github.com/faabio3131/nf-core-v001/pull/670#issuecomment-7501097764

Escopo congelado: P1-01, P1-02, P2-01, P3-01 da primeira fatia 1E.
As demais pendências da PR #641 continuam separadas.

- P1-01: a aplicação injeta a chave do registro já configurada na composição.
  O executor transmite a declaração tipada do pack no envelope interno.
  A origem usa o mesmo ledger e o arquivo canônico, confere recibo/selo, revisão
  e serviço históricos autenticados, pin de política e perfil do emissor.
  O registro lê uma revisão aprovada pinada sem depender do head mutável.
  Para primeiro ISSUE, mantém os locks existentes de autoridade, revisão,
  serviço e provider até o claim; verifica aprovação atual, perfil efetivo,
  provider habilitado, política corrente igual à pinada e vigência após locks.
  A ação fiscal também é reavaliada em instante fresco. Se revogação
  comitar antes do claim, o despacho fica bloqueado. O claim durável é a
  linearização do despacho; não se promete cancelamento retroativo de I/O.
  RECONCILE/replay não exigem aprovação corrente nem novo preparo; continuam
  exigindo escopo, pack, ação própria e integridade histórica.
- P1-02: conflitos de escopo/estado/versão recebem 409 sem distinguir documento
  inexistente de documento alheio; corrupção de recibo/selo permanece 503.
  Capability indisponível para uma jurisdição resolvida permanece 403.
  Não inferir jurisdição de documento inexistente. Contrato v2 registra Error409.
- P2-01: testes novos parametrizados SQLite/PostgreSQL: revogação de revisão
  e serviço, alteração de perfil/provider/policy, corrida de revogação durante
  preflight, expiração, grants/pack/escopo/ambiente, bindings estrangeiros
  autenticados, origem adulterada/incompleta/ausente, selo ausente,
  Portal negado, conflito de estado e concorrência ISSUE/RECONCILE.
- P3-01: identidade pura de origem compartilhada com preparo, sem alterar
  fórmula/chaves legadas. Ação exigida no use case histórico exato, não apenas
  na extensão do pack. Os helpers de testes HTTP anteriores declaram
  explicitamente ISSUE/RECONCILE no pack sintético e injetam a chave já
  existente; nenhuma asserção anterior removida ou relaxada. Nenhum pack real
  ou matriz real de capabilities foi ampliado.

Evidências locais intermediárias: regressões HTTP anteriores exit 0;
43 novos cenários SQLite PASS/43 PG skipped; complemento 12 PASS/12 PG
skipped (inclui cenários já executados); Ruff e Mypy direcionado final
7 módulos sem erros. DSN PG dedicado não disponível localmente.
CI integral no HEAD R2 e revisão independente são obrigatórias.
Não tratar selo hash não autenticado como defesa contra todo comprometimento
simultâneo do banco. A autoridade autenticada do registro é a já existente.
A versão histórica de capability é preservada no recibo selado, não inferida
da matriz atual.

Não certificar antecipadamente, retirar Draft, integrar, promover production,
alterar demais PRs, credenciais, matriz fiscal ou transmitir em ambiente real.
