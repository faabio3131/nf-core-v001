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
- Validação de nome/UF/IBGE exige autoridade de cadastro injetada, sem
  aceitar apenas prefixos nem consultar serviço externo durante a emissão.
- Registro canônico aceita revisão reutilizável de serviço, com checagem
  de pack/use case, serviço aprovado, perfil efetivo e pin de política,
  preservando proposta/decisão humana segregada e o validador legado.
- Testes de parser, fingerprint e revisão adicionados; ainda não certificados.

## Pendências internas bloqueantes para conclusão

Cadastro nacional oficial versionado, injeção na composição, prova HTTP
real da revisão humana reutilizável, handler/rota HTTP com
autorização e tradução segura de erros, proveniência persistida, ISSUE
independente, OpenAPI/manifesto/exemplos/schema/SDKs e testes HTTP/PG
cumulativos. O manifesto atual continua declarando a indisponibilidade;
nenhuma rota nova exposta prematuramente. Sem alegação de cobertura real.

P3 da #667 continuam rastreados até 2b-5. PR Draft, CI própria e revisão
segregada obrigatórias. Sem deploy, alterações de flags, migrations,
transmissão, merge, início de 2b-5 ou mudanças nas PRs concorrentes.
