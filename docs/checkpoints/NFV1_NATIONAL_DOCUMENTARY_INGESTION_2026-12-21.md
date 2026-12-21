# Expansão nacional — ingresso documental 2026-12-21

**Classificação:** IMPLEMENTED_NOT_CERTIFIED (candidata documental, não runtime).

- Base CURRENT auditada: `main@5588402be1e4df6aa758763adab40da6b471b26f`.
- #712 já integrada, preservada. Nenhuma mudança em sua trilha RTC.
- Escopo congelado: indexar os dossiês estaduais, seis ondas adicionais e base nacional.
  A pesquisa externa, contratos, schemas, homologação e execução fiscal não mudam.
- Fonte: pastas de cobertura no Drive; resumos e registros de pendências
  identificados por título no JSON. Para SP, o snapshot SP22 existente mais Cajamar
  e o dossiê dos 13 restantes. Para DF, o resumo unificado de Brasília.
  A seleção não reproduz conteúdo privado, e-mails, URLs de conta, tokens ou PII.
  Os documentos originais permanecem no Drive; não se afirma download de binários.
- Projeção: 27 UFs, 248 códigos IBGE únicos, 33 grupos UF/onda;
  SP 23, MG 20, DF 1; seis UFs com 16 polos (6+10), demais com seis.
- `national_priority_inventory.py` preserva a autoridade de pesquisa dos cinco
  pilotos NAT-01; o novo catálogo indexa apenas escopo documental, valida
  códigos contra `ibge_municipality_catalog.py` e referencia seus pilotos.
  `DurableProviderBindingResolver` e toda a composição fiscal ficam intactos.
- JSON empacotado em `runtime/official` pelo glob existente de package-data,
  carregado offline via importlib.resources, SHA-256 fixo e retorno imutável.
- GO Onda 2: `docs_ready_audit_pending`, ofícios/auditoria ainda pendentes.
  PI/RO/AC/RR/AP: `requires_br_network_check`, mesmo quando auditoria
  documental consta como aprovada. SP e DF também mantêm pendências de
  rede BR/mTLS. Para outros dossiês sem confirmação inequívoca, manter
  `docs_ready_audit_pending`; `docs_audited` é exclusivamente documental
  e não implica ausência de pendências externas.
- Nenhum provedor foi habilitado. Não se altera readiness, tenant, RBAC,
  binding, transporte, API, UI, migrations, segredos, main ou produção.
- Gates: testes locais de catálogo, inventário e IBGE; Ruff, Mypy direcionado,
  governança e CI integral obrigatória. A certificação depende do HEAD e
  da CI; nenhum ID do ledger é promovido.
- Próximo passo: certificação do Draft e curadoria de contratos por célula,
  preservando priorização e homologações externas.

A situação documental dos dossiês não constitui certificação independente dos
atos fiscais nem comprovação de emissão/autorização em qualquer município.

## Evidencia local

30 passed in 7.63s (catalogo novo + NAT-01 + IBGE); Ruff direcionado PASS; plano 59 tarefas PASS. Mypy, regressao integral, PostgreSQL, E2E e CI final nao certificados nesta etapa. A colisao preexistente de nomes dos templates GitHub em Windows foi excluida do diff.

## Certificação interna pós-merge — 21/12/2026

PR #713 integrada em `bc222afe4e48d55deb10a9b25b7a3364b65cfb2e`.
HEAD da candidata: `6c8234f4a289989e5ce33b74edb3e519e0733800`;
comparação de árvores sem diferença. CI da candidata #4146 e T2 efetiva
#2044 aprovadas. CI pós-merge [#4147](https://github.com/faabio3131/nf-core-v001/actions/runs/50796143601)
e Governança [#3545](https://github.com/faabio3131/nf-core-v001/actions/runs/50796143581) PASS.
Pytest: 10.015 PASS, 7 skips; Playwright: 145 PASS; Mypy: 610 fontes.
Classificação atual: `CERTIFIED_INTERNAL` somente para ingresso documental;
nenhuma promoção de ID global, readiness operacional ou homologação externa.
GO Onda 2, PI/RO/AC/RR/AP e demais bloqueios preservados.
Próximo bloco: [curadoria SP-13](NFV1_SP13_DOCUMENTARY_CONTRACT_CURATION_2026-12-21.md).
