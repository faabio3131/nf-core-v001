# NFCore UIR-001 / 1C-2b-5 — construção em andamento

Base certificada: main `83363acac0d337fb38f2206b01ae4c1eda7b8d6e`, PR #668, árvore `32063a7dbfb81df32378715586c03f49df0ba5e8`.
[Certificação #668](https://github.com/faabio3131/nf-core-v001/pull/668#issuecomment-7490161958).
[Autorização do proprietário](https://github.com/faabio3131/nf-core-v001/pull/668#issuecomment-7489324317).
[Checklist integral de fechamento](https://github.com/faabio3131/nf-core-v001/issues/447#issuecomment-7489264962).

## Primeiro delta (não é certificação)

- Provas HTTP parametrizadas para as cinco famílias do consumidor sintético
  já declarado em fixture, nos backends SQLite e PostgreSQL de teste.
- Semântica explícita do status atual e de transmitted=false no schema;
  teste HTTP de replay após tentativa ISSUE simulada.
- Limites de cabeçalhos do SDK Python/TS alinhados à rota, sem alterar
  os métodos legados; testes de transporte e CI executável do SDK TS.

## Gates restantes

- Executar e comprovar os novos testes, incluindo PG real e SDK TS.
- Jornadas Iron/CampaIA, negativos cruzados, revisão humana HTTP completa.
- Prova de identidade histórica da proveniência, concorrência PG real
  executor × handler legado e × revogação, colisões entre namespaces.
- Regressões, sigilo, catracas, documentação cumulativa, CI e revisão
  segregada; T2 efetiva, autorização específica de merge e pós-merge.

Matriz real permanece vazia. Sem deploy, transmissão real, DDL/migrações,
repositórios consumidores externos ou alterações nas frentes concorrentes.

## Proveniência histórica — delta candidato

- Recibo de origem selado por SHA-256 em reserva independente no ledger existente, na mesma UoW. Replay confere conteúdo e fingerprint da reserva, sem recalcular política ou capability histórica pela matriz atual. Não altera recibos legados nem DDL.
- Testes de remoção/adulteração dos sete campos de proveniência, inclusive capability_version válida sintaticamente, e mudança de capability atual com replay histórico íntegro.
- Recibo de serviço pré-selo não é promovido automaticamente: falha fechado se a prova estiver ausente. Nenhuma capability real foi liberada; não há migração/reparo automático de histórico. O selo verifica coerência entre registros, não é uma assinatura externa nem defesa contra administrador capaz de adulterar todo o banco.

## Jornadas dos packs e revisão — delta candidato

- Cinco use cases reais (Iron 3/CampaIA 2) e pack sintético, revisão humana via HTTP com sessão/CSRF e prova de MFA recente sintética, dois tomadores, negativos por use case e revogação. Preservadas as extensões reais: proposta S2S só no pack fixture com registro injetado no router humano; packs reais provisionados por humano conforme ADR §4. Vendas/Kordena sem extensão negados. Provas locais SQLite aprovadas; PostgreSQL isolado ainda depende da CI.


## Concorrência e colisão — delta candidato

- Teste real executor NFS-e × handler de preparação NFC-e, com controle
  positivo de venda válida, política pinada, assinatura de fixture, mesma
  unidade e alias de origem legado. Barreira concorrente, um único vencedor,
  um documento e uma tentativa persistidos; nenhuma transmissão.
- Dois ordenamentos preparação × revogação humana, transações independentes,
  sincronização sobre os bloqueios reais do registro. Nova origem após
  revogação negada sem mutação.
- Dois namespaces vinculados à mesma unidade: colisão de chave legada
  negada sem mutação, recibo anterior preservado e segunda origem autorizada
  por chave distinta. Nenhum rehash ou migração dos recibos históricos.

## Evidências locais de construção — 07/12/2026

| SHA testado | Bateria | Resultado observado |
|---|---|---|
| 986b61b7 | SDK Python, compatibilidade legada, cinco famílias e replay pós-ISSUE | 21 PASS, 6 SKIP PostgreSQL |
| 986b61b7 | SDK TypeScript | 3 PASS |
| 08b885cf | Proveniência e jornadas de packs / revisão humana | 24 PASS, 24 SKIP PostgreSQL |
| fb362fc0 | Handler legado real, revogação concorrente e colisão entre namespaces | 4 PASS, 4 SKIP PostgreSQL, 16 deselected |

Ruff aprovado nas baterias focadas. As correções de importação/coleção
local foram feitas sem enfraquecer asserções; para a última bateria,
PYTHONPATH=src;tests;tests/runtime em Windows. Os skips PostgreSQL decorrem
da ausência de DSN de teste dedicado, não são aprovação de PostgreSQL.
Os resultados por SHA não substituem CI integral no HEAD final.

## Matriz dos seis P3 — estado de construção

| P3 | Prova candidata | Gate |
|---|---|---|
| 668-1 replay pós-emissão | Schema e HTTP com ISSUE pendente simulado | SQLite PASS; PG/CI pendentes |
| 668-2 revisão humana e SDK | Jornadas HTTP segregadas e testes de transporte | Local PASS; PG/CI pendentes |
| 668-3 limites dos SDK | Python e TS, negativos de header | Local PASS; CI pendente |
| 667-1 proveniência histórica | Selo independente e adulterações/remoções | SQLite PASS; PG/CI pendentes |
| 667-2 concorrência real | Handler real e revogação nos dois ordenamentos | SQLite PASS; PG/CI pendentes |
| 667-3 colisão legada | Dois namespaces, mesma unidade | SQLite PASS; PG/CI pendentes |

Status: construção candidata em Draft, não certificada. Antes da retirada
de Draft: validar CI integral e revisão segregada, atualizar evidências de
completude e executar T2 efetiva. Merge requer autorização específica no SHA
auditado; pós-merge precisa de CI própria. Não liberar tráfego, matriz real,
produção, DDL ou homologação fiscal externa.
