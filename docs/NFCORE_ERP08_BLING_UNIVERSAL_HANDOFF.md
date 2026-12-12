# ERP-08 — Bling na arquitetura universal

**CURRENT — DONE_CERTIFIED_INTERNAL / #681 MERGED.** Base certificada ERP-07:
PR #680 MERGED em `989da84ba58ee7244609a9ddff971efea29d6660`;
CI #3991 e governança #3395 SUCCESS, 8.618 testes PASS, zero falhas,
1 skip Python preexistente. Proprietário autorizou ERP-08 após a certificação.
Master 29/51 (56,86%), ERP 7/18. ERP-09 liberada após certificação abaixo.

## Reconciliação documental — 12/12/2026

- Master corrente: `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-12-12_ERP08_EM_VALIDACAO.xlsx`.
- SHA-256: `0b7158aa3ea7515f8e960f76b66b0a4965b71aa40d607c7a5d3234befbced89f`; 45.728 bytes; biblioteca
  `libfile_74737cab6b64819186b95ed6b4f97225`.
- A planilha identifica a candidata técnica `483d5db0d5eb867b3e7d7f31ee4579e1a1856bf9` e a
  [CI #3995](https://github.com/faabio3131/nf-core-v001/actions/runs/48977801571);
  não é evidência de aprovação do próximo commit documental.
- Base anterior certificada preservada: `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-12-12_ERP07_CERTIFICADA.xlsx`,
  SHA-256 `b09831666e7532f7d631a18eaf69f3ed10a8276d2102dd347b7b16f6f9855730`.
- 7 abas, 277 fórmulas e caches preservados, zero violações de trava;
  validação estrutural, sem inspeção visual no Excel. Quatro células de
  metadados atualizadas; ERP-08 EM EXECUÇÃO e data de entrega vazia.
- Evidências e limites: [auditoria documental #620](https://github.com/faabio3131/nf-core-v001/issues/620#issuecomment-7652223915).
  Governança #3399 e completudes Draft #1846/#1847 SUCCESS na candidata
  técnica; CI integral e T2 efetiva ainda não certificadas.
- Este ajuste é somente documental. O HEAD subsequente exige seus próprios
  checks, sem substituir evidência de execução por identidade de código.
  Sem merge, deploy, alteração fiscal ou antecipação de ERP-09.

## Current → Target e mapa de impacto

O Bling já possui cliente HTTPS v3, OAuth com state/session e AES-GCM/CAS,
webhook HMAC do corpo bruto, autoridade de instalação/empresa, normalizador,
snapshots, política fiscal, revisão, emissão por caminho canônico e outbox de
status. Não criar segunda persistência, auth, endpoint, fila, worker ou
motor fiscal. A evolução é conectar esses ativos ao registry ERP-03/SDK
ERP-07 por um adaptador nativo específico e pinado, sem converter
manifesto reference-only em executor genérico.

| Componente | Candidata inicial |
|---|---|
| Manifesto | `native_bling_v3` em erp_contracts/bling-native-v3.json, revisão 2.0.0, mesma chave bling/Bling ERP/v3; pin SHA-256 69d74168f5a59149d76c0b39f456fcc3fec5b53dfb5f61131a5f699f4b2198de |
| Contrato | Pin OpenAPI já versionado acadd51a045644fd8f87577f3f89cfdfaef9449c8372d93b78173f35536486bb; fetch_order, set_status, verify_oauth_company, receive_order_event, sem operações novas |
| Registry | Schema e validação fechada de identidade e tuplas de operação; reference_only histórico preservado; runtime genérico de fatos/mirror continua rejeitando execução nativa |
| Instalação | BlingUniversalInstallationAuthority projeta instalação CONNECTED, empresa, revisão e escopo do repositório e binding existentes; nenhuma tabela ou credencial nova; status exige policy ativa |
| Ingress | HMAC/empresa e resolução fiscal continuam existentes; novo gate de operação antes de persistir no inbox/outbox existente |
| Worker | Composição multi-tenant verifica contrato/instalação antes do preflight OAuth e antes/depois de obter credencial para GET/PATCH; usa handlers e claim existentes; caminho single-company legado não migrado nesta fatia |
| OAuth | Acesso/refresh de instalação ativa revalidam contrato/seleção, sem alterar state, AAD, lease, verificação da empresa ou persistência |
| Testes | Novo contrato/pins negativos; jornadas SQLite e PostgreSQL de seleção, isolamento, HMAC/replay, revisão e pausa; regressão das suítes Bling existentes na CI |

A projeção usa IDs externos do host account/unit já vinculados como aliases
de escopo no binding universal. Não afirma que sejam IDs de filiais físicas
ou contas independentes fornecidos pela API Bling. A seleção é condição
necessária, não autorização suficiente para despacho; OAuth/HMAC/consentimento,
política, sessão, revisões e fiscal path permanecem autoridades efetivas.

## Capacidades e limites comprováveis

Fonte interna: contracts/integrations/bling-v3.json v2, contrato OpenAPI
verificado e pinado em 09/11/2026. Consulta pública ao portal oficial em
12/12/2026 confirma REST/JSON e OAuth2: https://developer.bling.com.br/bling-api .
A URL histórica do JSON OpenAPI não ficou acessível nesta sessão; não foi
possível comparar o hash atual do provedor. Preservar o pin já versionado;
não ampliar operações até validar drift e obter contrato aplicável.

- API: GET pedido e empresa; PATCH situação configurada. HMAC eventos de pedido.
- Fiscal: preparação e aprovação de snapshot/política, NF-e modelo 55 em
  homologação interna, nunca emissão automática a partir de evento.
- Resultado: consulta S2S e webhook de resultado existentes, status via outbox.
- XML importado do provedor: false no contrato. Não declarar NFC-e, NFS-e,
  importação XML, outros objetos, histórico 60 meses ou homologação real.
- Projeções fiscais ERP-02 que exijam campos de negócio/identidade não
  demonstrados no contrato continuam bloqueadas; não preencher por inferência.
- Sem ativação de produção, URLs dinâmicas, novos protocolos, segredos ou chamadas reais.
- Ingress nativo fiscal production é rejeitado, coerente com o contrato
  homologation-only e com o bloqueio já existente no worker.

## Incidente de CI e correção — 12/12/2026

[CI #3992](https://github.com/faabio3131/nf-core-v001/actions/runs/48927582939) no SHA
`057c1b1a7f800ebf1b912ca22a72222bac052e0d`: FAILURE, 8.462 Python PASS,
1 FAIL, 1 skip preexistente; Ruff, Mypy e governança PASS. Causa comprovada:
`test_namespace_comparisons_in_engine` detectou uma comparação literal de
namespace adicionada em `runtime/bling_universal.py` (ADR-UIR-001 0 → 1).
O adaptador passa a derivar o namespace do binding de instalação canônico,
recusar scope incompatível antes da consulta escopada e conservar a resolução
fiscal integral, revisão, estado e revalidação final. Provas adicionais de
binding ausente/divergente na jornada SQLite/PostgreSQL. Não alterar baseline,
ADR, política de segurança ou motor fiscal. Nova CI obrigatória; prova local
limitada às três asserções isoladas do detector AST, sem suíte integral local.
O Master conserva 29/51 e 7/18; nenhum critério certificado nesta correção.

## Segunda fatia — 12/12/2026

CI #3993, governança #3397 e completude Draft #1844 SUCCESS no SHA
`3e52a20866dc786ae81e7b9dd9858c4a76c0b815`, 8.463 Python PASS/1 skip,
128 Playwright, Mypy 529; evidências de correção no [checkpoint](https://github.com/faabio3131/nf-core-v001/issues/620#issuecomment-7651959381).
Essa prova pertence à primeira fatia, não à candidata nova.

- Bootstrap OAuth: manifesto pinado e binding exato antes do início e do
  callback; revalidação antes/depois de verificar empresa, sem tornar uma
  instalação inativa apta ao runtime. State/session, CAS, AES-GCM preservados.
- Recuperação: mesmos handlers/portas e operações declaradas para GET
  individual; revisão exata antes/depois de I/O, sem emissão automática.
  B-02 histórico possui busca paginada documentada, mas não no manifesto
  nativo pinado. Preservar compatibilidade existente; não declará-la como
  operação universal validada. EXTERNAL_CONTRACT_GAP: revalidar artefato
  oficial e evidência de versão para listagem /pedidos/vendas, responsável
  integração Bling; teste de contrato positivo/negativo antes de promover.
- Resultado S2S: reutilizar a URL e fiscal.query existentes no modo
  multi-instalação, com binding exato e nenhuma inferência quando existem
  múltiplas instalações/históricos na partição. Nenhuma consulta de
  credencial ou efeito fiscal; compatibilidade single-company preservada.
- Testes escritos: bootstrap/reconexão e drift durante OAuth em SQLite/PG,
  resultado S2S autenticado e isolamento/ambiguidade SQLite/PG, recuperação
  rejeitada após mudança de revisão (SQLite). Não alegar execução local.
- Pendências: revisar concorrência restante do ciclo OAuth/revogação,
  caminhos Portal/revisão/retorno de status e legado, fixtures e evidências
  completas. Não alterar a política fiscal nem promover T2 nesta fatia.

## Terceira fatia — fechamento de concorrência e compatibilidade

- State OAuth de uso único mantém 64 caracteres hexadecimais e 208 bits
  aleatórios, incluindo versão e revisão da instalação autenticadas pelo
  digest existente. State anterior à mudança/pausa/reconexão não autoriza
  troca de código; flows do formato anterior devem reiniciar (TTL de 5 min).
  Nenhuma migration. Erro de refresh obsoleto não altera uma pausa mais
  recente; CAS de refresh/revogação inclui revisão e escopo, sem apagar
  credencial de reconexão concorrente. A revogação no provedor real ainda
  depende de homologação do comportamento externo.
- Modo legado continua exclusivo e sem instalação fictícia: ingress e
  worker consultam as operações declaradas no mesmo manifesto pinado;
  preservam binding explícito e HMAC/OAuth existentes. Retorno de status
  revalida receipt e binding antes de PATCH. S2S multi exige também o
  host scope autenticado exato, não apenas a partição fiscal resolvida.
- Fixture sintética versionada de GET/PATCH/empresa/HMAC e operações
  não declaradas: contracts/erp/v1/examples/bling-native-v3-fixtures.json.
  Discovery B-02 preservado como compatibilidade histórica, não
  certificação do OpenAPI externo; XML importado, NFC-e/NFS-e e demais
  capacidades não demonstradas não são promovidas.
- Novas provas escritas: state obsoleto antes de exchange, mudança
  durante exchange, reauth obsoleta, revogação/reconexão concorrente,
  recuperação com drift (SQLite/PG), retorno fiscal com snapshot
  alterado (SQLite/PG), fixture/pin e HMAC. Portal reutiliza RBAC,
  CSRF, revisão/prepare/approve e fila canônica; worker continua sendo
  a única autorização para despacho externo. Revisão histórica não
  implica instalação conectada ou autorização fiscal.
- CI #3994 observada em execução no SHA da segunda fatia; nova CI
  cumulativa obrigatória no HEAD final. Revisar evidências, verificar
  testes E2E/legado/Portal, governança e T2 efetiva antes de declarar
  candidata completa ou solicitar autorização de merge.

## Revisão adversarial pós-CI #3996 — 12/12/2026

- [CI #3996](https://github.com/faabio3131/nf-core-v001/actions/runs/48978787074) SUCCESS
  na candidata documental `a89820ed4d924eba910bfd40045b3145885abc77`: 8.473 Python PASS/1 skip
  preexistente, 128 Playwright, 32 frontend, 3 SDK TS (8.636 PASS),
  Mypy 529, 48 passos SUCCESS/1 RFB cache HIT skip. Gov #3400 e
  completude Draft #1849 SUCCESS. Checkout sintético da PR
  `b86aa335c4a6082f7ff39588fa891a5e5e2f7907` tem a mesma árvore
  `058109546430e1bc712d122838e6abe8923ca1d6`, pais main certificada e candidata.
- A jornada HTTP/worker/status histórica e testes de isolamento, OAuth,
  Portal, HMAC e S2S passaram; Playwright usa mocks das APIs, não
  homologação real. Na auditoria da composição positiva multi-instalação,
  teste anterior substitui scoped_factory. Além disso, o processamento
  recebia GET do provedor sem revalidar binding antes de stage/dispatch.
- Correção mínima em BlingProcessingHandler: revalidar a autoridade já
  existente após GET antes de stage e antes de execute(issueFiscalDocument).
  Sem nova autoridade, contrato, regra, migration, motor ou workflow.
- Novo teste parametrizado SQLite/PostgreSQL: OAuth real do serviço com
  transporte sintético, HMAC com segredo de teste cifrado, inbox/outbox,
  composição default do worker, GET/PATCH simulados, sessão/RBAC/CSRF,
  aprovação explícita, handler canônico de emissão com transportes
  sintéticos e replay; duas regressões de pausa durante GET (intake/issue)
  sem snapshot indevido ou autorização fiscal. Testes escritos, não
  executados localmente; a CI do novo SHA deverá comprová-los.
- OpenAPI atual e comportamento externo de revoke continuam externos.
  ERP-08 permanece IN_PROGRESS e Master 29/51; ERP-09 bloqueada.

## Gates e próximas ações

- [x] Confirmar main, #680, CI #3991/gov #3395, nenhuma PR concorrente.
- [x] Reconciliar AGENTS, cronogramas, ledgers, handoffs e Master.
- [x] Implementar primeira fatia nativa na mesma linha de execução.
- [x] Escrever provas de seleção, drift, isolamento, HMAC/replay e pins.
- [x] CI integral no HEAD exato e revisão das provas; #3997 SUCCESS.
- [x] Completar auditoria de todas as composições/rotas Bling (incluindo
  OAuth inicial, recuperação, Portal e retorno S2S), comprovar regressão
  integral de ciclo e cobertura das capacidades com fixtures versionadas.
- [x] T2 efetiva #1853, autorização específica, merge, pós-merge #3998/gov #3402 e atualização Master.

ERP-08 certificada internamente; ERP-09 liberada. Não alterar TaxRuleEngine,
migrations, UI fiscal, OLIST-G01–G15, 51 internas/18 ERP/59 IDs, ERP-16 antes
ERP-13, T23 após ERP-15, N2 SALES ou production
`a489cfb090f52ac40ecaa0a8da47ed697c6db8ff`.

## Certificação final — 12/12/2026, 13h50 BRT

> **CURRENT — 12/12/2026 — ERP-08 DONE_CERTIFIED_INTERNAL; ERP-09 em execução.** PR #681 MERGED na main `7ea8634a7e2447dd15fe035fa5a19fa4b57714d2`, HEAD autorizado `beadbac4b13860fcf904f428eb12ab0717096bbe`, árvore idêntica `69aebd948425434977b1231cd7a96f903b6a405e`. CI pré #3997, gov #3401, T2 efetiva #1853, [CI pós-merge #3998](https://github.com/faabio3131/nf-core-v001/actions/runs/48997639584) e gov #3402 SUCCESS. 8.479 Python PASS/1 skip preexistente, 128 Playwright, 32 frontend, 3 SDK TS = 8.642 PASS; Mypy 529; segurança, containers e restore PASS. Master 30/51 (58,82%), ERP 8/18 (44,44%), Central 22/22, externas 0/6. Master certificado `NFCore_Cronograma_Master_v4_1_ERP_Universal_2026-12-12_ERP08_CERTIFICADA.xlsx`, SHA-256 `63d8760f82988ff5c4642c446c4705d6ccc93eeb692a6f3bbba711041564708a`, 45.734 bytes, biblioteca `libfile_49ebed9386d88191b28194369887b5c7`; 7 abas/277 fórmulas preservadas, validação estrutural, não visual. [Checkpoint de certificação](https://github.com/faabio3131/nf-core-v001/issues/620#issuecomment-7657271807) e [Master](https://github.com/faabio3131/nf-core-v001/issues/620#issuecomment-7657306089). ERP-09 autorizada e única frente ativa na branch `feat/nfcore-erp09-olist-v3-universal`: extrato oficial revisado Olist v3 pinado localmente (não OpenAPI bruto), cliente read-only TLS e OAuth wire, projeção ERP-02, registry/ingress sandbox ERP-03/06 e testes escritos. Candidata parcial, IN_PROGRESS; persistência governada OAuth, identidade conta/filial, polling/recovery duráveis, mapeamentos adicionais e provas PG ainda pendentes, nenhuma ativação real. Preservar OLIST-G01–G15, 51 internas/18 ERP/59 IDs, ERP-16 antes ERP-13, T23 após ERP-15, #593/#613/#616 e N2 SALES. ERP-10 bloqueada; production `a489cfb090f52ac40ecaa0a8da47ed697c6db8ff` preservada.

Limites externos da ERP-08 preservados. Sem produção ou homologação real.
