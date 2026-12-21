# Expansão nacional — curadoria de contratos SP-13 (21/12/2026)

## Base e fronteira de autoridade

Base: main `bc222afe4e48d55deb10a9b25b7a3364b65cfb2e`, PR #713 integrada.
[CI pós-merge #4147](https://github.com/faabio3131/nf-core-v001/actions/runs/50796143601)
e [Governança #3545](https://github.com/faabio3131/nf-core-v001/actions/runs/50796143581)
SUCCESS; 10.015 Python PASS, 7 skips, 145 Playwright PASS, Mypy 610 fontes.
A certificação #713 abrange somente o ingresso documental (27 UFs / 248 polos).
T2 efetiva #2044 aprovada; nenhum ID global do ledger é promovido.

**Escopo congelado:** curadoria de evidência documental dos 13 municípios SP
que constam no dossiê de 20/12, sem alterar SP-22 histórico, catálogo nacional,
catálogo IBGE, regras fiscais, provider, runtime, API, Web, migrations ou produção.
A matriz `docs/coverage/NFCORE_SP13_DOCUMENTARY_CONTRACT_EVIDENCE_2026-12-21.json`
é evidência, não autoridade de roteamento. Os códigos são subconjunto do
catálogo nacional da #713 e todos mantêm pendência externa por operação.

## Achados

- Conferidos 13 diretórios no Drive: seis vazios no dossiê SP-13 (Jundiaí,
  Itu, Guarujá, Santos, Guarulhos e Monte Mor). Santos e Guarulhos têm,
  respectivamente, 16 e 12 arquivos no dossiê separado NFCORE_V1_NFSe_Documentacao.
  Contagem é inventário de arquivos, não prova da validade dos contratos.
- Lidos os bytes originais disponíveis no Drive de cinco XMLs (quatro WSDLs,
  um WADL) de Santana de Parnaíba, Osasco, São Vicente e Valinhos.
  SHA-256, tamanho e elemento raiz registrados no JSON; parse XML offline OK.
  Não se afirma validação de schema, assinatura, atualidade, autenticidade
  oficial, endpoint acessível, mTLS ou operação fiscal.
- O resumo do Drive chama Louveira de 100% Nacional; o documento
  `docs/municipal/LOUVEIRA_NFSE_NACIONAL_2026.md` delimita PJ/CNPJ e ressalva
  PF (art. 25). Preservar essa distinção e issue #509, sem promover PF.
- Salto: preservar o recorte Nacional existente e a dependência do decreto
  primário, conforme `docs/municipal/SALTO_NFSE_NACIONAL_2026.md`.
- Guarulhos e Santos: não inferir cobertura municipal por semelhança de família
  GISS. Contrato autenticado, operações e homologação continuam por município.
- Osasco: a disponibilidade dos WSDLs não equivale a homologação externa.
  A presença de WADL em Valinhos ou WSDL em São Vicente não habilita driver.
- Fontes consultadas: resumos/pendências SP-13 de 20/12 no Drive, diretórios
  municipais, dossiê Santos/Guarulhos, matriz de lançamento de 17/12 e docs
  municipais acima. Não reproduzir e-mails, dados pessoais ou URLs privadas.

## Gates e próxima ação

Testes dirigidos de consistência do manifesto, escopo IBGE e preservação de
bloqueios. A CI integral da candidata exige SHA próprio. Os próximos contratos
municipais devem ser confirmados por evidência primária, ambiente e operação
antes de implementação de driver; preservar prioridades vigentes e não
bloquear engenharia independente por homologação externa. Não há alteração
de main, produção, autorização fiscal ou deploy nesta candidata.

**Evidência local:** duas funções de teste executadas diretamente via Python (PASS),
compilação Python PASS; fixture isolada com o JSON nacional exato da base.
Pytest e Ruff não disponíveis neste executor; regressão integral, Ruff,
Mypy, PostgreSQL e E2E da candidata ficam para a CI remota. Classificação:
`IMPLEMENTED_NOT_CERTIFIED` até aprovação dos gates da candidata.
