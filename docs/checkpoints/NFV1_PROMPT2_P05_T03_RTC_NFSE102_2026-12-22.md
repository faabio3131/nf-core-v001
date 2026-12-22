# NFCore V1 — Prompt 2: P05-T03, pré-auditoria NF-e/RTC, ABNT/SELIC e NFS-e 1.02 (22/12/2026)

**Base:** `main` `1d96cddb2060d364fe0a1d91782fad88517fdddb` (merge da #732), sem PR aberta.
**Regras do proprietário:** sem deploy, sem ativar provedor em produção, sem alterar o
FORCE RLS, sem tocar em `contracts/official/` nem `national_expansion_*.json`. PR em rascunho.

## 1. R1-RTC — P05-T03 (smoke da release)

**Escopo confirmado** (cronograma mestre, `NFV1-P05-T03`, e Master v4.2, R2/C1): liveness,
readiness, login, recovery, portal bootstrap, onboarding, Worker e DB, na release atual. O
`scripts/ci/staging_smoke.sh` cobria só os passos 1 a 3 do roteiro de 8 verificações.

**O que faltava e foi implementado:** `scripts/ci/release_smoke.py` executa as 8 verificações
contra uma API/Portal implantados, só por HTTPS, com credenciais apenas em variáveis de
ambiente, e grava um JSON de evidência. Qualquer verificação não executada reprova o smoke.

| # | Verificação | Critério |
|---|---|---|
| 1 | `/health/live` e `/health/ready` | 200 |
| 2 | `/runtime/profile` | ambiente esperado, PostgreSQL, produção fiscal desligada |
| 3 | Portal `/` e bootstrap anônimo | 200 e 401 |
| 4 | login de duas contas (tenants A e B) | bootstrap 200 em cada, tenants distintos, nenhuma unidade compartilhada |
| 5 | recuperação de senha | 202 e corpo idêntico para conta existente e inexistente; não abre sessão |
| 6 | onboarding de unidade pelo Portal | sem CSRF 403 e nada criado; com CSRF 200; reenvio idempotente; invisível no tenant B |
| 7 | Worker | ciclo durável do outbox canônico no banco alvo, em partição exclusiva do smoke e sem chamada externa; comando de saúde do Worker implantado (opcional) |
| 8 | banco | migrations 27 e 28; catálogo FORCE RLS conforme; pool sem tenant recusado; papel do tenant sem `app.tenant_id` não vê linhas |

Se um Worker implantado sem partição pegar o item do smoke antes, ele precisa recusá-lo
fechado (operação desconhecida, `dead_letter`, nenhuma chamada); qualquer outro estado reprova.

**Ensaio local executado (22/12/2026):** base nova `nfcore_p05_smoke` em PostgreSQL 16,
`migration_guard.py --apply` em `staging` até a v28 com `NFCORE_TENANT_RLS_ENABLED=true` e os
papéis restritos; dois tenants sintéticos com conta OWNER; API (`uvicorn`) e Portal
(`dist/portal` do build oficial) em TLS próprio em `127.0.0.1`; Worker no modo ONESHOT como
comando de saúde. Resultado: **8/8 PASS** (detalhe na seção 6). A API ficou pronta em cerca
de 2,1 s. Nenhum erro ou acesso sem tenant no log da API.

**Limite:** é prova interna da release. O ID `NFV1-P05-T03` continua pendente no ledger até
a mesma execução no staging da release atual, que depende de ensaio/deploy autorizado.

## 2. NF-e / RTC / pré-auditoria / ABNT / SELIC

**Lacunas fechadas (pré-auditoria, `tax/rtc_nfe_preaudit.py`, chamada pelo `nfe_builder`
antes do cálculo de cada item):**

- cClassTrib conferido na tabela oficial pinada (IT 2025.002 v1.71): existência, CST,
  aceitação no modelo (indNFe/indNFCe) e vigência. Antes, `000999` (inexistente), `000002`
  (só NFS-e Via) e os `400001`–`400004` (nenhum vale para NF-e/NFC-e na v1.71) eram aceitos.
- CST 200: as reduções declaradas têm de ser exatamente `pRedIBS`/`pRedCBS` da linha oficial.
  Antes, `200030` (60%) aceitava 100% (tributo zerado) e `200003` (100%) aceitava 60%.
- Modo `informational_2026`: alíquotas só IBS UF 0,1%, IBS municipal 0% e CBS 0,9% (LC 214,
  arts. 343, 346 e 348). Fonte única em `tax/rtc_2026_reference.py`, usada também pela
  prévia `compliance/rtc_calculation_preview.py`.
- NFS-e (`compliance/nfse_preaudit.py`): a faixa de 2% a 5% do ISS passa a ser conferida em
  dinheiro (`iss_within_statutory_band`). Antes a alíquota era arredondada antes da
  comparação: 1,995% sobre R$ 1.000,00 passava e 5% legítimo sobre R$ 0,30 era recusado.
- Teste existente corrigido: `test_bling_canonical` usava `200001` (só NFS-e) como código de
  NF-e; passou a `200030`. O caso CST 400 saiu do teste de XML porque nenhum código 400 vale
  para NF-e na v1.71 (a recusa está coberta nos testes novos).

**Arredondamento (ABNT):** o repositório não adota a NBR 5891 como regra; a única regra
escrita para o RTC (`NFCORE_RTC_04_ART12_BASE_2026-11-01.md`) proíbe trocar o modo sem a NT
pinada. Por isso nenhum modo foi trocado. Testes de borda garantem o que vale para qualquer
modo: nenhum `float`, `round()` ou `math` nos 21 módulos monetários/fiscais (guarda
estática), `Money` e `NfeRateParameters` recusam float/NaN/infinito, empate exato em
Decimal, um único arredondamento da alíquota efetiva e da faixa do ISS. Divergência com
"meio para par" está documentada abaixo como decisão pendente.

**SELIC:** regra mantida (soma simples das taxas mensais, mês seguinte ao pagamento até o
anterior à avaliação, 1% no mês da avaliação, arredondamento único em centavos inteiros,
sem projeção fora da tabela). Testes de borda novos: mesmo mês, último dia/primeiro dia,
29/02, arredondamento único, entradas inválidas, horizonte das tabelas de nov e dez/2026,
série de dezembro sem 2025, igualdade das duas versões no período comum, versão
desconhecida, memória adulterada.

**Não fechado aqui (decisão ou dado externo):**

- Tabela SELIC pinada termina em 11/2026 (dez/2026 só 02–11/2026). A partir de 01/2027 toda
  avaliação retorna "mês SELIC oficial ausente" até pinar a nova série do Sicalc.
- `federal_interest_from_memory` não confere a memória contra a tabela pinada (depende do
  chamador autenticar a memória).
- Modo de arredondamento do IBS/CBS (meio para cima hoje; meio para par daria 1 centavo a
  menos em empates como vBC 5,00 / 25,00 / 125,00) e o duplo arredondamento via `pAliqEfet`:
  aguardam a regra da NT 2025.002 pinada e o contador do piloto.
- A auditoria de XML de terceiros (T15) ainda não lê os grupos IBSCBS/IBSCBSTot.

## 3. NFS-e Nacional 1.02 (somente leitura)

**Feito, isolado e aditivo:**

- Recibo: `validate_official_nfse_receipt`/`validate_national_nfse_xml` aceitam o perfil
  `nfse-nacional-1.02-20261208`, que fixa `versao="1.02"` e valida no XSD 1.02 pinado. O perfil
  é conferido antes de ler o XML. Os perfis 1.01 recusam recibo 1.02 e vice-versa.
- Eventos: `validate_national_event_xml(..., schema_version="1.02")` valida `pedRegEvento` e
  `evento` 1.02 em homologação; em produção a seleção de perfil recusa antes de carregar o XSD.
  O construtor do cancelamento continua emitindo 1.01.
- Consulta: continua 1.01 (evidência de despacho e consulta legada por data não mudaram).
- Defeito latente fechado: o transporte legado `NfseNationalHomologationTransport` enviaria
  uma DPS 1.02 à SEFIN e só depois recusaria o recibo; agora recusa antes do envio.

**Fica para homologação externa:**

- Pacote da Release 4 (24/12/2026) baixado do gov.br e comparado com
  `NFSE_1_02_OFFICIAL_HASHES`; o pacote atual é cópia do repositório
  (`offline_validation_only`).
- Recibo, evento e consulta 1.02 reais com A1 real, pins do assinante e cadeia ICP-Brasil.
- Chave de acesso alfanumérica da 1.02 (posições 46–49) em recibo, consulta, eventos,
  serviço, DANFSe e persistência.
- Evento nacional e105102 e demais eventos além do 101101, se necessários.
- Revisão do portão de produção (`PRODUCTION_REVIEW_FROM`, que desde 01/12/2026 fecha também
  a produção 1.01) e do portão 1.02.

## 4. Mypy (folha)

Os dois erros citados (`esocial_totalizers.py:68`, `esocial_reviewed.py:127`) **não se
reproduzem** na `main` 1d96cdd: Mypy estrito limpo (617 arquivos) com o Mypy 1.20.2 do
lockfile, com o Mypy 2.3.1 e com Python 3.13 e dependências mais novas, também com
`--no-incremental`. Eram do ambiente local antigo (cache incremental). Nada foi alterado na folha.

## 5. Verificações locais (HEAD da PR, Linux, Python 3.11, PostgreSQL 16)

| Gate | Resultado |
|---|---|
| `pytest -ra` completo com PostgreSQL | 10.305 aprovados, 10 pulados, 2 falhas **só de ambiente** (ver abaixo) |
| mesmos 2 testes em checkout limpo da branch | aprovados |
| `main` 1d96cdd, mesma máquina, checkout limpo | 10.155 aprovados, 9 pulados, 0 falhas |
| passada tenant-RLS (66 suítes, `NFCORE_TEST_TENANT_RLS=true`, papéis restritos) | 1.508 aprovados, 9 pulados, 0 falhas |
| Ruff | limpo |
| Mypy estrito (`--no-incremental`) | limpo, 619 arquivos |
| `check_nfcore_plan.py` | OK, 59 IDs, próximo `NFV1-P05-T03` |
| `migration_guard.py --check-policy` | PASS (v1–v28, Cakto 3) |
| `check_repository_secrets.py` | PASS |

As 2 falhas de ambiente (`test_v2_12_closure` e `test_v2_14_closure`) varrem o diretório do
repositório atrás de arquivos de certificado e acharam os `cacert.pem`/`roots.pem` do
ambiente virtual criado dentro do clone (`.venv`). Em checkout limpo, sem `.venv`, passam.
Os pulados novos: 1 teste do smoke que só roda na passada tenant-RLS (lá aprovado).
Os demais pulados são os mesmos da `main` (eSocial XSD e V0073 montados só na CI; composição
produtiva). Playwright/E2E e imagens Docker não rodaram nesta máquina (sem Docker); ficam
com a CI da PR.

## 6. Evidência do smoke (ensaio local, HEAD da PR)

Execução de 22/12/2026 13:53:56 UTC, 2,5 s no total, resultado **PASS**:

| Verificação | Resultado | Detalhe |
|---|---|---|
| 1 saúde da API | PASS | live 200, ready 200 |
| 2 perfil | PASS | staging, postgres, produção fiscal desligada, HTTPS exigido, segredos externos |
| 3 Portal e bootstrap anônimo | PASS | 200 e 401 |
| 4 login A e B | PASS | bootstrap 200 nos dois, tenants distintos, 0 unidade compartilhada |
| 5 recuperação | PASS | 202/202, respostas idênticas |
| 6 onboarding | PASS | sem CSRF 403; criada 200; reenvio 200; invisível em B |
| 7 Worker | PASS | ONESHOT saída 0; item do smoke `succeeded`, 1 tentativa, ciclo seguinte vazio |
| 8 banco | PASS | v28 aplicada, catálogo FORCE RLS ok, pool sem tenant recusado, papel sem tenant vê 0 linhas |

Um ensaio anterior, com as variáveis do Worker e do banco ausentes por engano, reprovou as
verificações 7 e 8 (comando de saúde com código 1; banco não informado): o smoke não
pula verificação silenciosamente. A API reiniciada ficou pronta em 1,3 s.

## 7. Resultado dos gates remotos

Registrados na descrição da PR (CI, governança e completude no SHA exato).
