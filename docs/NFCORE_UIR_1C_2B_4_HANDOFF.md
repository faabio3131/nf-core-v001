# NFCore UIR-001 1C-2b-4 — construção em andamento

Base certificada: main `13427f74079f3fd271a5c0bc53a51517685362c9` (PR #667, árvore `c95e3341e701dc83e1fbd9095c487ca68fb23cec`).
Autorização do proprietário: construção integral 1C-2b-4, sem merge/deploy.

## Primeiro delta interno (não é entrega final do bloco)

- Parser estrito do envelope previsto no ADR-UIR-002, convertendo fatos
  para FiscalOperationSnapshot e GovernedServiceIntent existentes.
- CPF/CNPJ canônicos com dígitos verificadores, centavos BRL em strings,
  datas ISO com offset, identidade e referências pinadas, campos fechados,
  tomador doméstico e e-mail opcional validado.
- E-mail informado entra no fingerprint imutável; sem e-mail preserva a
  identidade anterior. Nenhuma informação nova em resposta HTTP ou logs.
- Tabela oficial de Códigos dos Municípios IBGE, snapshot 07/12/2026,
  5.571 códigos únicos/27 UFs, SHA-256 `2e89cb8236b26f588fc5fc73df65bd7144d31265213b0703434215fa4c1068dd`.
  Validador offline de código, UF e nome, sem consultar serviço externo.
  A captura da tabela foi feita em dois lotes sem truncamento (2.419 e 3.152 linhas),
  cruzando o código da URL e da célula para cada município.
- Registro canônico aceita revisão reutilizável de serviço, com checagem
  de pack/use case, serviço aprovado, perfil efetivo e pin de política,
  preservando proposta/decisão humana segregada e o validador legado.
- Testes de parser, fingerprint e revisão adicionados; ainda não certificados.

## Pendências internas bloqueantes para conclusão

Injeção do cadastro nacional oficial na composição, prova HTTP
real da revisão humana reutilizável, handler/rota HTTP com
autorização e tradução segura de erros, proveniência persistida, ISSUE
independente, OpenAPI/manifesto/exemplos/schema/SDKs e testes HTTP/PG
cumulativos. O manifesto atual continua declarando a indisponibilidade;
nenhuma rota nova exposta prematuramente. Sem alegação de cobertura real.

P3 da #667 continuam rastreados até 2b-5. PR Draft, CI própria e revisão
segregada obrigatórias. Sem deploy, alterações de flags, migrations,
transmissão, merge, início de 2b-5 ou mudanças nas PRs concorrentes.

## Bridge HTTP candidate

- Route, composition, v2 request/response schema, example, manifest and SDKs now wired.
- Existing registry configuration supplies the same secret authority; no production flag or capability added.
- HTTP tests use exact authenticated scope, pinned approval, real SQLite and isolated PostgreSQL test schema.
- Simulated pending provider verifies separate ISSUE and no duplicate dispatch. No external fiscal calls.
- Default deny, malformed facts, IBGE mismatch, duplicate JSON, pins and replay conflicts are asserted.
- Historical 1C-2b-1 route-absence assertions retained pending explicit authorization to update them for 1C-2b-4. No green CI claim until every check passes.
- Draft only, no merge/deploy. Full Claude Code review remains required before certification.
