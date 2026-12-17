# NFCore V1 — Folha de Pagamento e DP: relatório de certificação integral (T23–T33)

Data: 17/12/2026 · Branch: `feat/nfcore-payroll-completeness-v1` · Base: `main` 10330c5
Referência: Master v4.2 de 17/12/2026 · Bloco: R1-FOLHA (`NFCORE_V1_R1_FOLHA_BLOCO.md`)
Escopo: auditoria e construção interna. Sem merge, deploy, produção, transmissão real,
movimentação financeira real, certificado real ou dado pessoal real.

## Parecer

**NO-GO INTERNO.** Sexta rodada (17/12/2026): com as Tabelas oficiais do eSocial S-1.3
consolidadas até a NT 08/2026, enviadas pelo proprietário (Tabelas 01, 03 e 18 completas,
extração sem cortes), foram construídas as duas regras que dependiam delas, ambas validadas
contra o XSD oficial:

- 040: S-2230 com os motivos 17 (licença-maternidade), 18 (prorrogação da Empresa Cidadã, um
  afastamento próprio que começa depois dos 120 dias), 19 (aborto não criminoso) e 21
  (licença não remunerada, com a observação que o XSD exige). Cada código só é aceito dentro da
  vigência da Tabela 18.
- 041: S-1200 do pró-labore (722 diretor não empregado e 723 sócio) e do autônomo pago por RPA
  (701), com a natureza da Tabela 03 (3506, 3508, 3501), nome, nascimento e CBO quando o
  trabalhador não tem cadastro no eSocial. A conciliação do S-5001 e do S-5002 passou a cobrir
  esses casos (código 109901 do INSS descontado e 056107 ou 058806 do IRRF).

A Tabela 18 só traz códigos de licença-paternidade a partir de 2027 (46 a 52, Lei 15.371/2026),
e o motor ainda trata a paternidade só com 5 e 20 dias. Esse caso foi separado como 046 e fica
bloqueado até as regras da nova lei serem validadas; hoje a tela recusa com aviso. Também foi
registrado e corrigido o 045 (o script de evidência do T28 não cobria os 12 eventos novos; agora
confere 22 de 22).

Continua **NO-GO INTERNO** com 0 pendência interna e 5 regras bloqueadas (032, 033, 034, 043 e
046), que dependem de validação de contador ou advogado trabalhista, não de mais código.

Quinta rodada (17/12/2026): construída a última pendência interna, a 042
(cessão em que o cessionário paga a remuneração). A cessão passou a ser um evento do DP com
recibo (início e fim, CNPJ do cessionário e quem paga). Enquanto o cessionário paga, a folha
mensal recusa pagar os dias cedidos, novos eventos do vínculo esperam o fim da cessão e o
S-2231 com `respRemun` N só é gerado ligado a esse recibo. Validado contra o XSD oficial.

Na quinta rodada restavam 6 regras bloqueadas (032, 033, 034, 040, 041 e 043); 040 e 041
foram construídas na sexta.

Quarta rodada (17/12/2026), sobre o pacote oficial eSocial S-1.3 de
14/12/2026 enviado pelo proprietário (52 XSD, SHA-256 igual ao fixado; verificação de integridade
inalterada). Foram construídos os três itens internos que restavam da terceira rodada, todos
validados contra o XSD oficial:

- 036: S-2231 (cessão em que a empresa continua pagando), S-2298 (reintegração) e S-2306
  (alteração de estágio), ligados às revisões do cadastro e aos recibos do T25.
- 037: eventos de SST S-2210 (CAT inicial), S-2220 (ASO) e S-2240 (condições ambientais), com
  as regras condicionais do XSD. Os códigos das Tabelas 13 a 17, 24, 27 e o CID são informados
  pelo profissional responsável; o eSocial confere a existência na transmissão.
- 038: leitor e conciliação dos totalizadores devolvidos S-5001, S-5002, S-5003, S-5011 e S-5013
  com a competência fechada (T24), por rota da API e tela no Portal. Nada é gravado, corrigido
  ou enviado; 13º, rescisão e períodos anteriores aparecem como "fora do escopo".

A rodada também achou e corrigiu um defeito das rodadas anteriores: os formulários eSocial do
Portal de 020, 036 e 037 existiam, mas não estavam no seletor de eventos, então ninguém
conseguia abri-los (044, com teste que falha no código anterior).

A quarta rodada deixou 1 pendência interna nova (042: cessão em que o cessionário paga),
construída na quinta rodada. Seis regras ficam bloqueadas por incerteza normativa ou falta
da tabela oficial (032, 033, 034, 040, 041 e a nova 043, efeitos da reintegração sobre as
verbas rescisórias já pagas, em que o motor hoje recusa novos eventos em vez de calcular).

Versão do leiaute: a mais recente publicada é a NT S-1.3 nº 08/2026, com o pacote de produção de
14/12/2026, o mesmo recebido. Depois dela só saíram Notas Orientativas (10, 12 e 13/2026), que
não trazem XSD novo. Não há versão posterior que precise entrar antes da certificação.

## 1. Situação antes da auditoria

- T23–T33 certificadas (296 testes da folha verdes).
- Trava estrutural: competência, eventos, CCT, provisões, informe, eSocial e lote bancário
  aceitavam só 2026 (regex `^2026-`, anos fixos). Em 01/2027 a folha pararia.
- Tabelas de INSS e IRRF embutidas no código, sem vigência nem fonte.
- Eventos (férias, 13º, afastamento, rescisão) só para CLT.

## 2. Quantidade auditada

- 18 módulos de aplicação e 6 de cálculo da folha/eSocial, 3 rotas de documentos do Portal.
- 17 arquivos de teste T23–T33 e 3 jornadas Playwright da folha (lidas, não executadas aqui).
- 6 categorias de vínculo, 10 eventos eSocial, 3 versões de tabela oficial (2025–2026).

## 3. Pendências encontradas

46 registradas individualmente (R1-FOLHA-001 a 046), ver o bloco. Por classe:
B 13 · C 8 · D 14 · E 8 · F 2 · teste não executado 1. 033 e 034 surgiram na segunda rodada,
ao separar do 012 e do 013 as regras sem fonte oficial suficiente; 035 a 041 na terceira, ao
separar do 020 e do 021 o que não foi construído e ao achar o defeito das provisões; 042 a 044
na quarta; 045 e 046 na sexta. (Classe A = o que já estava certificado e
não gerou pendência.)

## 4. Pendências corrigidas nesta branch

| ID | Correção | Commit |
|---|---|---|
| 001 | Motor de parâmetros por vigência; competência de qualquer ano com tabela oficial | 6df5e37 |
| 002 | Eventos sem trava de 2026; prazos e projeção pelo ano do evento | 6df5e37 |
| 003 | 13º de um ano não abate o do ano seguinte | 6df5e37 |
| 004 | CCT e retroativo atravessam a virada do ano | 6df5e37 |
| 005 | Provisões encadeiam dezembro→janeiro | 6df5e37 |
| 006 | Informe de rendimentos por ano (2025–2099) | 6df5e37 |
| 007 | Férias, 13º, afastamento e rescisão do aprendiz (FGTS 2%) | fb2009f |
| 008 | Lote bancário com pagamento no mês seguinte em qualquer ano | 7cc2fba |
| 009 | Provisão realizada com FGTS do aprendiz | 79dda8c |
| 011 | Auditoria previdenciária para competências de 2025 (tabela e SELIC de cada data) | f299a9d, afd1f0d |
| 012 | Licença-maternidade, prorrogação Empresa Cidadã, aborto não criminoso, paternidade e licença não remunerada | 57e6eb0 |
| 013 | Intermitente: período de convocação e férias anuais | 25fb04a, 90bcc88 |
| 014–017 | Pensão alimentícia, consignado, salário-família e contribuição assistencial no fechamento | 9380654 |
| 018 | Recesso de estágio proporcional | 6afa97e |
| 020 | Prévias S-1005, S-1298, S-2190, S-2205, S-2300 e S-2399 validadas no XSD oficial | terceira rodada |
| 021 | S-1200 de aprendiz (103), intermitente (111, dias ligados às convocações) e estagiário (901); grau de exposição | terceira rodada |
| 023 | Lançamentos contábeis da folha | 868abea |
| 035 | Provisões aceitam licenças, convocação, férias do intermitente e recesso; intermitente não acumula provisão | terceira rodada |
| 036 | S-2231 (empresa pagando), S-2298 e S-2306 validados no XSD oficial | quarta rodada |
| 037 | S-2210 (CAT inicial), S-2220 e S-2240 validados no XSD oficial | quarta rodada |
| 038 | Leitura e conciliação de S-5001, S-5002, S-5003, S-5011 e S-5013 com a folha fechada | quarta rodada |
| 044 | Formulários eSocial do Portal acessíveis no seletor de eventos | quarta rodada |
| 042 | Cessão como evento do DP com recibo; folha não paga os dias cedidos quando o cessionário paga; S-2231 `respRemun` N ligado ao recibo | quinta rodada |
| 040 | S-2230 com os motivos 17, 18, 19 e 21 da Tabela 18 oficial, com vigência e observação do 21 | sexta rodada |
| 041 | S-1200 de 722, 723 e 701 (Tabelas 01 e 03 oficiais) e conciliação do S-5001/S-5002 desses casos | sexta rodada |
| 045 | Script de evidência do T28 com os 12 eventos novos (22 de 22 no XSD oficial) | sexta rodada |
| 031 | Painel da planilha segue a sequência real | planilha nova |

O snapshot certificado de 2026 (`nfcore.payroll/2026.1`) continua idêntico byte a byte.

## 5. Novas funcionalidades

- `tax/payroll_parameters.py`: versões BR-2025.01, BR-2025.05 e BR-2026.01 com vigência, fonte
  oficial e data de consulta; validação de lacuna/sobreposição; fail-closed; versões sintéticas
  só dentro de teste.
- Snapshot fora de 2026 grava a versão da tabela e as fontes.
- Eventos do aprendiz; virada de ano em toda a cadeia da folha.
- Segunda rodada: classes novas de evento (`Absence`, `Convocation`, `Rest`, `Recess`), para
  que os digests dos eventos já certificados não mudem; `tax/worker_deductions.py` (descontos
  e salário-família no fechamento); `tax/payroll_accounting.py` (lançamentos balanceados);
  recuperação previdenciária para 2025.
- Terceira rodada: `application/esocial_dp_events.py` (S-1005, S-1298, S-2190, S-2205,
  S-2300, S-2399), categorias e `infoInterm` no S-1200, formulários no Portal para cada evento.
- Quarta rodada: S-2231, S-2298 e S-2306 em `application/esocial_dp_events.py`;
  `application/esocial_sst_events.py` (SST); `application/esocial_totalizers.py` e a rota
  `POST /payroll/esocial/totalizers/reconcile`; `xml/esocial_schema.py` passa a compilar também
  os totalizadores (`TOTALIZERS`, só leitura, nunca emitidos); telas no Portal.
- Quinta rodada: eventos `cession` e `cession_end` no T25 (só informação, sem valores, com
  termo em PDF); o fechamento mensal (T24) desconta os dias cedidos quando o cessionário paga
  (frequência, proporção e recusa `CEDED_CONTRACT` de linha que pague algo); conflitos
  `CESSION_OPEN`, `CESSION_NOT_OPEN` e `INVALID_CESSION` (cessionário da mesma raiz de CNPJ).
- Sexta rodada: S-2230 com a Tabela 18 por vigência (`TABLE_18`) e recusa
  `ESOCIAL_LEAVE_CODE_UNAVAILABLE` para motivo sem código vigente; S-1200 do contribuinte
  individual (`INDIVIDUAL_CATEGORIES`: 722, 723 e 701) com `infoComplem` e `infoComplCont`;
  conciliação do S-5001 (109901) e do S-5002 (056107 e 058806) por categoria; campos novos nos
  formulários do Portal (observação do S-2230; nascimento, CBO e confirmação de que não há
  cadastro no eSocial no S-1200).

## 6. Regras normativas verificadas

INSS 2025 e 2026 (faixas, teto, truncamento por faixa); IRRF Lei 14.848 (jan–abr/2025),
Lei 15.191 (mai–dez/2025), tabela 2026 e redução da Lei 15.270; FGTS 8% e 2% do aprendiz
(Lei 8.036); contribuição individual 11% (Lei 8.212). Incidência de IRRF no terço do abono
pecuniário ficou para revisão normativa (032): as normas da RFB divergem e a regra é certificada.
Segunda rodada: Lei 11.788/2008 arts. 12–13 (recesso), CLT art. 452-A §§6–9 e Portaria MTP
671/2021 arts. 29–39 (intermitente), Lei 9.250 art. 4º II (pensão no IRRF), Lei 10.820/2003
(consignado), Lei 8.213 arts. 65–70 e portarias de 2025/2026 (salário-família), STF Tema 935
(contribuição assistencial). Fontes e vigências na matriz (seção 3.1).
Terceira rodada: leiaute S-1.3 conferido direto no XSD oficial (categorias 103, 111 e 901,
`infoInterm`, `infoEstagiario`, `grauExp` da Tabela 02 enumerada no XSD). Os códigos das
Tabelas 01 e 18 que não estão no XSD não foram usados (040, 041).
Quarta rodada: regras condicionais de S-2231, S-2298, S-2306, S-2210, S-2220, S-2240 e dos
totalizadores lidas na documentação do próprio XSD oficial (por exemplo, `respRemun` do S-2231,
`tpCR` 108201 no S-5001 e 056107 no S-5002). Nenhum código de tabela foi inferido.
Quinta rodada: `respRemun` do S-2231 conforme a documentação do XSD (N quando o cessionário
assume a remuneração); na fase de fim, a data deve ser igual ao fim registrado no recibo.
Sexta rodada: Tabelas do eSocial S-1.3 consolidadas até a NT 08/2026 (arquivo enviado pelo proprietário em 17/12/2026, 168 páginas, SHA-256 f425f150...136a). Tabela 18: códigos 17, 18,
19 e 21 com início de vigência; o 18 é a prorrogação de 60 dias da Empresa Cidadã (Lei
11.770/2008) informada como afastamento próprio; 46 a 52 (paternidade, Lei 15.371/2026) só a
partir de 2027. Tabela 01: 701, 722 e 723. Tabela 03: naturezas 3501, 3506 e 3508. Regras do XSD
para 7XX: sem `grauExp` (salvo 731, 734 e 738, fora do escopo), `infoComplem` e `codCBO` quando
não há cadastro no eSocial, sem matrícula. A leitura do código 21 (afastamento não remunerado
"por interesse do empregado") deve ser conferida pelo contador; a incidência (`codIncCP`) das
rubricas do contribuinte individual continua na revisão do S-1010, como as demais.

## 7. Testes executados

| Verificação | Passou | Falhou | Pulado | Não executado |
|---|---|---|---|---|
| T23–T33 + R1-FOLHA (segunda rodada) | 404 | 0 | 0 | — |
| eSocial e R1-FOLHA novos com o XSD oficial (terceira rodada) | 71 | 0 | 0 | — |
| Suíte completa do repositório (sexta rodada, com o XSD oficial) | 9.578 | 0 | 4 | — |
| R1-FOLHA da quinta e sexta rodadas com o XSD oficial (5 arquivos) | 42 | 0 | 0 | — |
| Suíte completa do repositório (quinta rodada, com o XSD oficial) | 9.560 | 0 | 4 | — |
| Suíte completa do repositório (quarta rodada, com o XSD oficial, segunda execução) | 9.552 | 0 | 4 | — |
| eSocial e R1-FOLHA da quarta rodada com o XSD oficial (7 arquivos) | 92 | 0 | 0 | — |
| Suíte completa do repositório (terceira rodada, com o XSD oficial) | 9.525 | 0 | 4 | — |
| Suíte completa do repositório (primeira rodada) | 9.404 | 1 | 4 | — |
| Suíte completa do repositório (segunda rodada, DSN TCP) | 9.499 | 0 | 4 | — |
| Os 13 itens que dependiam de PostgreSQL por TCP, reexecutados com DSN 127.0.0.1 | 29 (arquivos inteiros) | 0 | 0 | — |
| Ruff (`ruff check .`) | ok | — | — | — |
| Mypy (591 arquivos de `src`, sexta rodada) | ok | — | — | — |
| Frontend `node --test` | 32 | 0 | 0 | — |
| Build do Portal | ok | — | — | — |
| ESLint e tsc | ok | — | — | — |
| Validação XSD eSocial (ramo com o arquivo oficial) | sim, terceira rodada | 0 | — | — |
| Playwright | — | — | — | sim (030) |

Quarta rodada: a primeira execução da suíte completa achou 1 falha e 52 erros em
`test_t28_esocial_schema.py`, causados pela própria rodada: o leitor de esquemas passou a exigir
os XSD dos totalizadores e o pacote sintético do teste só tinha os eventos emitidos. O pacote
sintético passou a incluir os totalizadores (o leitor continua exigindo todos) e entrou um teste
que confirma a recusa quando falta o XSD de um totalizador. A suíte foi executada de novo.

A falha e os 12 erros da primeira rodada vieram do DSN por socket (`host=/tmp`), que alguns
testes de runtime recusam por desenho; com DSN TCP local todos passaram. Os 4 pulados:
2 exigem `opentelemetry.sdk` (não listado na instalação feita), 1 exige composição de produção
e 1 exige a base V0073. Nenhum teste foi desativado.

Volume: 1, 10, 100 e 500 empregados com totais calculados à mão (menos de 1 s para 500).
Multiempresa e isolamento por tenant: testes T24/T26/T33 verdes. Bissexto: 2028 sintético.
Virada de ano: 2025→2026 oficial e 2026→2027 sintético isolado. XSD eSocial: na terceira rodada
o pacote oficial ficou fora do repositório e foi informado em `NFCORE_ESOCIAL_SCHEMA_ARCHIVE`;
o ramo de validação rodou (assinatura com A1 sintético e validação contra o XSD), com
`NFCORE_REQUIRE_T33_XSD=1`. O script `check_t28_esocial_official.py` passou 10/10 na terceira
rodada e, depois de incluir os eventos novos (045), 22/22 na sexta.

## 8. Jornadas do Portal

Pela API do Portal com PostgreSQL real isolado: fechamento de 12/2025 (versão BR-2025.05),
01/2026 (2026.1 certificado), recusa de 2027, e a jornada T33 completa. A jornada no navegador
(Playwright) não rodou nesta máquina (030): os pacotes do Portal foram instalados com sua
autorização, mas o download do navegador foi recusado pela rede. Os eventos novos (afastamentos,
convocação e férias do intermitente, recesso) entram pelo lote de eventos em JSON revisado,
o mesmo caminho dos eventos certificados; o teste do intermitente emite o recibo pela API do
Portal. A contabilização da folha ainda não tem tela própria. Terceira rodada: cada evento
eSocial novo tem formulário na tela eSocial do Portal, ligado às revisões do cadastro. Quarta
rodada: formulários de S-2231, S-2298, S-2306, S-2210, S-2220 e S-2240, tela de conciliação dos
totalizadores (colar o XML devolvido) e correção do seletor, que não listava os formulários
novos (044). Sexta rodada: campo de observação no S-2230 e campos de nascimento, CBO e
confirmação de ausência de cadastro no S-1200 do pró-labore e do RPA.

## 9. Cobertura por categoria

CLT completa no cálculo e no eSocial construído; aprendiz completo exceto rescisão
antecipada/acordo (022); intermitente com convocação, férias e S-1200 com os dias trabalhados,
rescisão pela média bloqueada (034); estagiário com bolsa, recesso, S-2300, S-2306, S-1200 e
S-2399; pró-labore (722, 723) e RPA (701) no cálculo mensal, no S-1200 e na conciliação do
S-5001/S-5002 (041); licença-maternidade, prorrogação, aborto não criminoso e não remunerada no
S-2230 (040); licença-paternidade bloqueada (046); doméstico inexistente (019, decisão sua).

## 10. Pendência interna remanescente (0) e bloqueios normativos (5)

Pendente interno: nenhum. A 042 foi construída na quinta rodada; 040, 041 e 045 na sexta.

Bloqueados: 032 IRRF sobre o terço do abono · 033 licença-adotante (quem paga e FGTS) · 034
rescisão do intermitente (quais meses entram na média) · 043 efeitos da reintegração sobre as
verbas rescisórias já pagas e o FGTS · 046 licença-paternidade da Lei 15.371/2026 (códigos 46
a 52 da Tabela 18, a partir de 2027).

## 11. Homologações externas (8)

010 tabelas 2027 (publicação oficial) · 024 FGTS rescisório (extrato oficial) · 025 benefício
do INSS · 026 eSocial real · 027 DCTFWeb/FGTS Digital · 028 banco · 029 REP/AFD · 039 S-3000,
que exige o número do recibo do governo.

## 12. Riscos

- Até cadastrar BR-2027.01, toda competência de 2027 é recusada (por desenho). A tabela deve
  entrar antes do fechamento de janeiro/2027.
- Ainda feitos fora do sistema: S-2230 da licença-paternidade (046), CAT de reabertura ou
  óbito (exige recibo da CAT original) e eventos do vínculo depois de uma reintegração (043).
- Sócio que também é empregado com FGTS (721) e cooperado (711, 712) não são calculados pelo
  motor e o S-1200 recusa essas categorias.
- A conciliação dos totalizadores não confere a cadeia de confiança da assinatura do governo
  (validação externa) e só compara valores mensais comuns.
- A validação no XSD confirma o leiaute, não a regra de negócio nem a aceitação pelo governo.
- As rotinas novas foram testadas com dados sintéticos e regras lidas na fonte oficial, mas
  não foram conferidas por um contador ou advogado trabalhista.
- PR #707 em rascunho; o CI roda no GitHub e não foi acompanhado, como pedido.

## 13. Branch e SHA

`feat/nfcore-payroll-completeness-v1`, SHA do último commit no relatório da tarefa.

## 14. Arquivos alterados

Código: `tax/payroll_parameters.py`, `tax/worker_deductions.py` e `tax/payroll_accounting.py`
(novos), `tax/monthly_payroll.py`, `tax/payroll_events.py`, `tax/payroll_provisions.py`,
`tax/payroll_recovery.py`, `application/monthly_payroll.py`, `application/payroll_events.py`,
`application/collective_payroll.py`, `application/payroll_provisions.py`,
`application/payroll_obligations.py`, `application/esocial_reviewed.py`,
`application/payroll_batches.py`, `web/payroll_documents.py`. Testes: `tests/test_r1_folha_`
`parameters`, `volume`, `deductions`, `absences`, `accounting`, `intermittent`,
`recovery_years` e `internship`. Docs: `NFCORE_V1_R1_FOLHA_BLOCO.md`,
`NFCORE_V1_R1_FOLHA_MATRIZES.md`, `NFCORE_V1_R1_FOLHA_MANUAIS.md`, este relatório e
`checkpoints/NFV1_R1_FOLHA_CHECKPOINT_2026-12-17.md`. Terceira rodada:
`application/esocial_dp_events.py` (novo), `application/esocial_payroll.py`,
`application/esocial_reviewed.py`, `application/esocial_projection.py`,
`xml/esocial_schema.py` (só a lista de eventos; integridade inalterada), `web/portal_api.py`,
`tax/payroll_provisions.py`, `portal/app.js`, testes `test_r1_folha_esocial_dp.py` e
`test_r1_folha_provision_events.py`, e ajustes em 5 testes eSocial existentes. Quarta rodada:
`application/esocial_sst_events.py` e `application/esocial_totalizers.py` (novos),
`application/esocial_dp_events.py`, `application/esocial_payroll.py`,
`application/esocial_reviewed.py`, `xml/esocial_schema.py` (eventos e totalizadores; integridade
inalterada), `web/portal_api.py`, `portal/app.js`, testes `test_r1_folha_esocial_sst.py`,
`test_r1_folha_esocial_totalizers.py`, `test_r1_folha_portal_event_menu.py`,
`test_r1_folha_esocial_dp.py`, e ajustes em `test_t28_portal.py` e
`test_t28_reviewed_events.py`. Quinta rodada: `tax/payroll_events.py`,
`application/payroll_events.py`, `application/monthly_payroll.py`,
`application/esocial_dp_events.py`, `tax/payroll_provisions.py`, `web/payroll_documents.py`,
`portal/app.js`, teste novo `test_r1_folha_cession.py` e ajuste em
`test_r1_folha_esocial_dp.py`. Sexta rodada: `application/esocial_reviewed.py`,
`application/esocial_payroll.py`, `application/esocial_totalizers.py`, `web/portal_api.py`,
`portal/app.js`, `scripts/check_t28_esocial_official.py` e
`scripts/fixtures/t28_esocial_xsd_examples.json`, testes novos `test_r1_folha_leave_codes.py`
e `test_r1_folha_individual_s1200.py` e ajuste em `test_r1_folha_esocial_totalizers.py`.

## 15. Situação na Master v4.2

Bloco I 51/51 preservado; R1 11/11 construído e não ativado, intocado; R1-FOLHA inserido entre R1
e R2, em execução com 0 pendência interna e 5 bloqueios. Master e Ledger não foram editados nesta branch
para não conflitar com #705/#706; o texto pronto está no checkpoint. Planilha nova com a aba
`R1_FOLHA_Pendencias`, próxima tarefa pela sequência real e sete indicadores separados.

## 16. Respostas

1. **A engenharia interna da folha está completa para a V1?** Não. Tudo o que podia ser
   construído sem validação foi construído, mas 5 regras essenciais aguardam validação
   de contador ou advogado trabalhista (seção 10).
2. **O contador opera tudo pelo Portal sem programação?** O cálculo, os eventos eSocial
   construídos e a conciliação dos totalizadores, sim. Os casos da seção 10 e a contabilização
   (sem tela) exigem trabalho fora do Portal.
3. **O motor está preparado para novos exercícios sem reescrita?** Sim. Novo exercício é uma nova
   versão de parâmetros com fonte oficial e testes; nenhum módulo precisa mudar.
4. **O que ainda exige construção?** As 5 regras bloqueadas, depois de validadas.
5. **O que depende só de homologação externa?** Os 8 itens da seção 11.
6. **Alguma limitação impede substituir um sistema profissional?** Sim, para escritórios que
   usam reintegração com eventos posteriores, licença-paternidade a partir de 2027,
   licença-adotante, rescisão de intermitente ou sócio empregado com FGTS. Nos demais casos da V1 o motor cobre a
   rotina, ainda sem conferência de um contador ou advogado trabalhista.

Veredito: **NO-GO INTERNO**.
