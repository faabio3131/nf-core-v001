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
