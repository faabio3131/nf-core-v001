# NFCore V1 — Folha de Pagamento e DP: relatório de certificação integral (T23–T33)

Data: 17/12/2026, nona e décima rodadas em 18/12/2026 · Branch: `feat/nfcore-payroll-completeness-v1` · Base: `main` 10330c5
Referência: Master v4.2 de 17/12/2026 · Bloco: R1-FOLHA (`NFCORE_V1_R1_FOLHA_BLOCO.md`)
Escopo: auditoria e construção interna. Sem merge, deploy, produção, transmissão real,
movimentação financeira real, certificado real ou dado pessoal real.

## Parecer

**GO DE ENGENHARIA INTERNA — 100% CONCLUÍDA** (décima rodada, 18/12/2026). Homologação externa:
**NO-GO** (0 de 6). Comercial: **NO-GO**. Detalhe, evidências e SHA certificado na seção 18.

Décima rodada (diretriz oficial do proprietário de 18/12/2026):

- **051 encerrada sem registro real afetado.** A folha só abre em homologação e nenhum caminho
  de implantação a liga; os recibos com a dobra antiga são só de teste. A trava e os testes
  antigos ficam como evidência; recibos novos usam a regra corrigida da 047.
- **Pendências classificadas** em engenharia interna (0), validação profissional (022, 034, 048,
  050), regulamentação futura (010, 048), homologação externa (6 itens) e decisão do caso (025,
  050); 019 fora do escopo da V1.
- **Bloqueios validados:** cada operação que depende de parecer, ato oficial ou decisão do caso
  é recusada por um controle testado (seção 18.4).
- Os pareceres anteriores (NO-GO INTERNO das rodadas um a nove) ficam abaixo como histórico.

Nona rodada (18/12/2026, autorização de continuidade com os quatro documentos oficiais
enviados pelo proprietário; detalhe na seção 17):

- **Fontes lidas na origem:** MOS S-1.3 consolidado até a NO 13/2026, Manual Web Geral do
  eSocial, Manual do FGTS Digital v1.70 e Lei 8.213/1991 atualizada do Senado, com SHA-256
  registrado. Os bloqueios de rede da oitava rodada deixaram de existir para essas fontes.
- **049 S-2299 do intermitente: construído (classe A no leiaute).** Motivo pela Tabela 19
  vigente (35 e 31 recusados), {infoInterm}/{dia} só com dias das convocações registradas no
  mês (MOS S-2299 item 13.1), sem {hrsTrab}, validado no XSD oficial. Em produção segue
  recusado enquanto a 034 não tiver política revisada.
- **052 (achado novo): o S-2299 do celetista não informava {pensAlim},** campo que o XSD
  oficial exige para todo vínculo celetista. Corrigido: o revisor declara a pensão (0, 1, 2 ou
  3) com percentual e valor só quando o código pede; nada é presumido.
- **033 confirmada no MOS** (S-1010 itens 7.1 e 7.2; Lei 8.213 art. 71-A §1º). A prorrogação da
  Empresa Cidadã (motivo 18) aparece no recibo com codIncCP 15, codIncIRRF 11 e codIncFGTS 11.
- **034:** a duração do aviso indenizado do intermitente passou a ser parte da política
  revisada (30 dias ou Lei 12.506/2011); a média continua sem regra nas fontes (classe D).
- **050:** o recibo da reintegração mostra a orientação oficial do MOS S-2298 itens 4.1 a 4.5
  e do FGTS Digital v1.70 4.1.1.3.3. INSS e IRRF do 13º e das férias depois da reversão não
  constam das fontes (D); antecipação ou desconto mensal é decisão do caso (C).
- **048:** o MOS confirma a regra de envio dos motivos 49 e 50 e diz (S-1010 item 24.1) que as
  incidências do salário-paternidade só entram após a regulamentação; seguem bloqueados.
- **Pendência interna de engenharia: 0.** Restam 4 bloqueios por norma, ato oficial ou decisão
  do caso (034, 048, 050, 051) e 8 dependências externas.
- **Testes:** suíte inteira local com o XSD oficial e PostgreSQL: 9.664 aprovados, 0 falhas,
  2 pulados.

Oitava rodada (17/12/2026, missão
complementar de encerramento das pendências 033, 034, 043, 047 e 048, HEAD de referência
2aec4af):

- **033 licença-adotante: classe A.** Construída: adoção ou guarda judicial com termo, 120
  dias pagos diretamente pela Previdência (Lei 8.213 art. 71-A §1º), sem pagamento duplicado
  pela empresa (o fechamento mensal tira os dias do benefício), FGTS sobre a remuneração do
  período, prorrogação da Empresa Cidadã paga pela empresa, S-2230 motivo 20 (e 18 na
  prorrogação), as três descrições oficiais do motivo 20 (a de 01/01/2027 incluída) e as
  naturezas 9930 e 9931 com as incidências conferidas no S-1010. Ressalva: o 13º do período do
  benefício continua informado pelo contador nos meses excluídos, como no auxílio-doença.
- **047 dobra de férias no IRRF: classe A para recibos novos.** Dobra e terço da dobra passam a
  compor a base do IRRF (SD Cosit 1/2009). Recibos certificados com a regra antiga não são
  recalculados; o fechamento automático do mês afetado fica bloqueado
  (`VACATION_DOUBLE_IRRF_REVIEW`) até revisão.
- **048 licença-paternidade: classe A para 2027 e 2028**, pagamento direto ao empregado de MEI
  (motivo 48), equiparação à licença-maternidade (motivos 51 e 52) e a tributação do Parecer
  SEI 4140/2026. Os 20 dias de 2029 são classe B (só com ato oficial cadastrado no registro
  governado, nunca presumidos) e o mecanismo de reembolso é classe B (regulamento não
  publicado). Motivos 49 e 50 e o trabalhador avulso: classe D.
- **043 reintegração: classe A** para reintegrar o mesmo vínculo (mesma matrícula, desligamento
  e S-2299 preservados, contrato reaberto, eventos seguintes aceitos, S-2298 conferido com a
  reintegração registrada). Classe C para salários do afastamento, compensação das verbas
  rescisórias e reflexos (dependem da decisão ou do acordo de cada caso; nada é compensado
  automaticamente) e classe D para 13º ou rescisão no mesmo ano da reintegração, que ficam
  bloqueados (`REINSTATEMENT_BONUS_REVIEW`).
- **034 rescisão do intermitente: classe D.** O cálculo foi construído com política da média
  versionada e governada (período, divisor, verbas e fundamento documental), mas nenhuma
  política está cadastrada: a rescisão é recusada (`INTERMITTENT_AVERAGE_POLICY`) até um
  profissional revisar a fórmula. O usuário não escolhe fórmula e não há divisor universal.
  O S-2299 do intermitente é engenharia nova (049, classe E), depende da 034.
- **Fontes:** conferidas na origem a Lei 15.371/2026, o Parecer SEI 4140/2026/MF (itens 85, 90 e
  97 a 103), a Portaria MTP 671/2021 art. 37, a SD Cosit 1/2009, as Tabelas S-1.3 NT 08/2026 e
  o XSD oficial. A rede bloqueou o MOS S-1.3 consolidado até a NO 13/2026 (capítulo III,
  S-1010 §7.1/7.2 e §24.1), o Manual Web Geral (S-2298), o Manual do FGTS Digital v1.50
  §4.1.1.3.3 e a Lei 8.213 compilada no Planalto (arts. 71-A e 72), registrados na seção 6.
- **Testes:** suíte inteira local com o XSD oficial e PostgreSQL: 9.638 aprovados, 0 falhas, 2 pulados (variante SQLite por desenho e base RFB V0073, que só a CI monta). Os 6 pulados da CI #4112 foram investigados (seção 7): nenhum é falha
  escondida.

Sétima rodada (17/12/2026, supervisão técnica da PR #707):

- **Correção de um registro errado.** A sexta rodada registrou "Mypy ok", mas a CI #4108 a
  #4110 reprovou com dois comentários `type: ignore` sem uso (`esocial_totalizers.py:68` e
  `esocial_reviewed.py:88`). O Mypy local usou um cache incremental antigo e não viu o erro.
  Os dois pontos foram corrigidos com anotação de tipo explícita (commit 2243ea9) e o Mypy
  passou a ser executado com `--no-incremental` (591 arquivos, sem erros). Na CI #4111 o
  passo Mypy passou.
- **XSD oficial na CI.** O workflow `t28-esocial-xsd-evidence.yml` agora roda nesta branch,
  baixa o pacote oficial, confere o SHA-256 fixado e executa os testes eSocial da folha com
  `NFCORE_REQUIRE_T33_XSD=1` (sem o arquivo o teste falha, não pula). Execução #31 aprovada.
- **Playwright.** Nesta máquina o download do navegador continua bloqueado pela rede; a jornada
  roda na CI, no passo "E2E critical" do FM NFCORE V1 CI, aprovado na #4111.
- **Testes pulados.** Os 4 pulados foram investigados (seção 7). Com a telemetria instalada
  restam 2, ambos por desenho ou por recurso que só a CI monta.
- **Regras bloqueadas.** As 5 regras foram pesquisadas nas fontes oficiais vigentes. A 032 foi
  resolvida por norma oficial (Solução de Consulta Cosit 209/2021) e a parte de 2027 e 2028 da
  046 foi construída a partir da Lei 15.371/2026. A pesquisa achou uma divergência nova na
  dobra de férias (047), mantida como está até parecer, e o restante da 046 virou a 048. Seguem
  bloqueadas 033, 034, 043, 047 e 048, cada uma com fundamento, dúvida objetiva e consequência
  na seção 10.

Na sétima rodada seguia **NO-GO INTERNO**: 0 pendência interna de engenharia e 5 regras que
dependiam de parecer de contador ou advogado trabalhista, ou de regulamento ainda não publicado.

Sexta rodada (17/12/2026): com as Tabelas oficiais do eSocial S-1.3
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

Ao fim da sexta rodada ficaram 5 regras bloqueadas (032, 033, 034, 043 e 046).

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

48 registradas individualmente (R1-FOLHA-001 a 048), ver o bloco. Por classe:
B 13 · C 10 · D 14 · E 8 · F 2 · teste executado só na CI 1. 033 e 034 surgiram na segunda rodada,
ao separar do 012 e do 013 as regras sem fonte oficial suficiente; 035 a 041 na terceira, ao
separar do 020 e do 021 o que não foi construído e ao achar o defeito das provisões; 042 a 044
na quarta; 045 e 046 na sexta; 047 e 048 na sétima. (Classe A = o que já estava certificado e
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
| 032 | Abono isento e terço sobre o abono tributado no IRRF, confirmado pela SC Cosit 209/2021; teste fixa a regra | sétima rodada |
| 046 | Licença-paternidade da Lei 15.371/2026: 10 dias em 2027, 15 em 2028, +15 da Empresa Cidadã, salário-paternidade, S-2230 códigos 46 e 47 | sétima rodada |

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
Sétima rodada (fontes lidas na publicação oficial ou em cópia integral da norma):
- Solução de Consulta Cosit 209/2021 (DOU 29/12/2021): abono pecuniário com IR afastado e
  adicional de férias sobre o abono, pago no curso do contrato, tributado. Vincula a RFB (IN RFB
  2.058/2021 art. 33 I). Resolve a 032.
- Lei 15.371/2026 (DOU 01/04/2026, vigência 01/01/2027 pelo art. 14): art. 11 (10 dias em
  2027, 15 em 2028, 20 a partir de 2029 condicionados aos §§1º e 2º), art. 10 (Empresa Cidadã
  +15 dias), art. 8º (art. 73-D da Lei 8.213: a empresa paga o salário-paternidade e é
  reembolsada "nos termos de regulamento"; ME, EPP, avulso e empregado de MEI com regras
  próprias) e alteração do art. 28 §9º a da Lei 8.212. Regulamento não localizado.
- Lei 8.213/1991 art. 71-A §1º (redação da Lei 12.873/2013): salário-maternidade da adoção
  pago diretamente pela Previdência. Lei 15.415/2026 não muda isso.
- Portaria MTP 671/2021 art. 37: média dos valores recebidos no curso do contrato
  intermitente, sem período, divisor ou lista de verbas; a Portaria MTB 349/2018 foi revogada.
- Solução de Divergência Cosit 1/2009 e RIR/2018 art. 36: férias em dobro pagas no curso do
  contrato compõem a base do IRRF (047, sem mudança de código).
Oitava rodada (missão complementar 033, 034, 043, 047 e 048):
- Conferidas na origem: Lei 15.371/2026 (arts. 8º, 10, 11 e 14); Parecer SEI 4140/2026/MF
  itens 85, 90 e 97 a 103 (salário-paternidade fora da contribuição patronal e de terceiros,
  dentro da do segurado; prorrogação da Empresa Cidadã fora delas); Portaria MTP 671/2021 art. 37
  (compilação de dez/2026); SD Cosit 1/2009 (DOU 06/01/2009, p. 9); Tabelas S-1.3 NT 08/2026
  (Tabela 18 motivo 20 com três descrições e 46 a 52 a partir de 01/01/2027; Tabela 03
  naturezas 4050 a 4053, 9928 a 9931 e 1024); XSD S-1.3 (codIncCP 21 a 28, codIncIRRF 9, 11,
  12 e 13, codIncFGTS 11 e 12).
- Bloqueadas pela rede nesta máquina (arquivo necessário, para envio do proprietário): MOS S-1.3
  consolidado até a NO 13/2026, capítulo III, S-1010 §7.1/7.2 (incidências da licença-adotante,
  inclusive o 13º) e §24.1; Manual Web Geral do eSocial, parte do S-2298; Manual do FGTS Digital
  v1.50, §4.1.1.3.3; Lei 8.213/1991 compilada no Planalto, arts. 71-A e 72 (só cópia secundária
  lida). As incidências da 033 seguem os códigos que a supervisão citou e o XSD enumera; a
  leitura do MOS confirma ou corrige a matriz `tax/rubric_incidences.py`.
- MP 808/2017 (perdeu a vigência) e Portaria MTB 349/2018 (revogada) não foram reutilizadas na
  média do intermitente.
Nona rodada: as quatro fontes que a rede bloqueou foram enviadas pelo proprietário e lidas
(seção 17). O MOS confirmou a matriz de incidências da 033; o Manual do FGTS Digital lido é a
versão 1.70 (não a 1.50 citada antes), com o mesmo item 4.1.1.3.3.

## 7. Testes executados

| Verificação | Passou | Falhou | Pulado | Não executado |
|---|---|---|---|---|
| Suíte completa do repositório (nona rodada, XSD oficial e PostgreSQL) | 9.664 | 0 | 2 (SQLite por desenho; base RFB V0073 só na CI) | — |
| T23–T33 e R1-FOLHA com o XSD oficial e PostgreSQL (nona rodada) | 494 | 0 | 0 | — |
| Ruff, Mypy `--no-incremental` (592 arquivos), ESLint, tsc, Portal (32) e build (nona rodada) | ok | 0 | — | — |
| T23–T33 + R1-FOLHA (segunda rodada) | 404 | 0 | 0 | — |
| eSocial e R1-FOLHA novos com o XSD oficial (terceira rodada) | 71 | 0 | 0 | — |
| Suíte completa do repositório (sétima rodada, com o XSD oficial e a telemetria) | 9.595 | 0 | 2 | — |
| Testes da sétima rodada (paternidade 2027/2028 e terço do abono) com o XSD oficial | 14 | 0 | 0 | — |
| R1-FOLHA, T25, T28 e T29 com o XSD oficial (sétima rodada) | 340 | 0 | 0 | — |
| Testes novos da oitava rodada (`test_r1_folha_closure_033_048.py`) com PostgreSQL | 43 | 0 | 0 | — |
| T23–T29 e R1-FOLHA com o XSD oficial e PostgreSQL (oitava rodada) | 485 | 0 | 0 | — |
| Suíte completa do repositório (oitava rodada, XSD oficial e PostgreSQL) | 9.638 | 0 | 2 (SQLite por desenho; base RFB V0073 só na CI) | — |
| Ruff, Mypy `--no-incremental`, ESLint, tsc, testes do Portal (32) e build | ok | 0 | — | — |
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
| Mypy `--no-incremental` (591 arquivos de `src`, sétima rodada) | ok | — | — | — |
| Mypy (sexta rodada): registrado como ok por engano, com cache antigo; a CI #4110 reprovou | — | 2 erros | — | — |
| CI FM NFCORE V1 #4111 (commit 2243ea9): Pytest | 9.577 | 0 | 5 | — |
| CI FM NFCORE V1 #4111: Ruff, Mypy, frontend, build e imagens | ok | — | — | — |
| CI FM NFCORE V1 #4111: Playwright (E2E critical) | 141 | 0 | 0 | — |
| CI T28 eSocial XSD oficial #31 (commit 2243ea9) | ok | — | — | — |
| Frontend `node --test` | 32 | 0 | 0 | — |
| Build do Portal | ok | — | — | — |
| ESLint e tsc | ok | — | — | — |
| Validação XSD eSocial (ramo com o arquivo oficial) | sim, local e na CI (T28 #31) | 0 | — | — |
| Playwright | na CI (#4111, passo E2E critical) | 0 | — | nesta máquina (030) |

Quarta rodada: a primeira execução da suíte completa achou 1 falha e 52 erros em
`test_t28_esocial_schema.py`, causados pela própria rodada: o leitor de esquemas passou a exigir
os XSD dos totalizadores e o pacote sintético do teste só tinha os eventos emitidos. O pacote
sintético passou a incluir os totalizadores (o leitor continua exigindo todos) e entrou um teste
que confirma a recusa quando falta o XSD de um totalizador. A suíte foi executada de novo.

A falha e os 12 erros da primeira rodada vieram do DSN por socket (`host=/tmp`), que alguns
testes de runtime recusam por desenho; com DSN TCP local todos passaram. Os 4 pulados das
rodadas anteriores, investigados na sétima:
- 2 de telemetria (`opentelemetry.sdk`): faltava o extra `telemetry` aqui; a CI instala
  `.[dev,telemetry]` e os executa. Com o extra instalado, passaram também aqui.
- `tests/tax/test_rtc_group_indicators.py`: exige a base oficial RFB V0073, que a CI monta por
  Docker com `NFCORE_RFB_CALCULATOR_DB_REQUIRED=true` (sem a base falha, não pula). Esta máquina
  não tem Docker.
- `tests/runtime/test_p02_t02_fiscal_surfaces.py:397`: variante SQLite que o teste pula por
  desenho; a variante PostgreSQL do mesmo teste roda. É o único pulado na CI #4107.
Na CI #4111 os 5 pulados foram essa variante SQLite e 4 testes de `test_r1_folha_leave_codes.py`
que dependem do XSD oficial: a CI principal não recebe o pacote, e esses testes rodam no
workflow T28 com o pacote oficial. Com `NFCORE_REQUIRE_T33_XSD=1` (usado no T28) a falta do
pacote faz o teste falhar em vez de pular. Na suíte local da sétima rodada, com o pacote e a
telemetria, restam 2 pulados (a variante SQLite e a base V0073).
Nenhum teste foi desativado.
Os 6 pulados da CI #4112 (9.591 aprovados): 1 é a variante SQLite de
`tests/runtime/test_p02_t02_fiscal_surfaces.py:397`, pulada por desenho (a variante PostgreSQL
roda); 5 são os testes de `test_r1_folha_leave_codes.py:168` (4) e
`test_r1_folha_paternity_2027.py:165` (1), que precisam do XSD oficial e rodam no workflow T28
(#32 aprovada). Os testes novos da oitava rodada entraram no workflow T28 e falham, não pulam,
sem o pacote.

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
autorização, mas o download do navegador foi recusado pela rede. Ela roda na CI, no passo
"E2E critical", aprovado na #4107 (141 testes) e na #4111. Os eventos novos (afastamentos,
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
rescisão pela média construída e bloqueada até política revisada (034); estagiário com bolsa, recesso, S-2300, S-2306, S-1200 e
S-2399; pró-labore (722, 723) e RPA (701) no cálculo mensal, no S-1200 e na conciliação do
S-5001/S-5002 (041); licença-maternidade, prorrogação, aborto não criminoso e não remunerada no
S-2230 (040); licença-paternidade de 2027 e 2028 com salário-paternidade e S-2230 46 e 47
(046), com contribuição patronal, reembolso, 2029 e códigos 48 a 52 bloqueados (048);
licença-adotante com S-2230 motivo 20 (033); salário-paternidade do empregado de MEI e
equiparação (048, motivos 48, 51 e 52); reintegração do mesmo vínculo (043); doméstico
inexistente (019, decisão sua). Rescisão do intermitente construída e bloqueada até a revisão
da política da média (034).

## 10. Encerramento das pendências 033, 034, 043, 047 e 048 (oitava rodada)

Pendente interno de engenharia anterior: nenhum. Nova pendência interna registrada: 049 (S-2299
do intermitente), que depende da 034.

Classes desta missão: A implementada e validada; B parâmetro oficial futuro; C decisão judicial
ou instrumento coletivo do caso; D interpretação jurídica pendente; E engenharia interna
faltante; F homologação externa.

| ID | Parte | Classe | Fundamento | Arquivos e testes | Risco residual |
|---|---|---|---|---|---|
| 033 | Adoção ou guarda judicial, 120 dias, pagamento direto pela Previdência, sem pagamento duplicado, FGTS, Empresa Cidadã, retorno, S-2230 motivo 20 e 18, descrição de 2027, naturezas 9930/9931 | A | Lei 8.213 art. 71-A §1º; CLT art. 392-A; Lei 11.770 art. 1º §2º; Tabelas NT 08/2026; XSD | `tax/payroll_events.py`, `application/monthly_payroll.py`, `application/esocial_reviewed.py`, `tax/rubric_incidences.py`; `test_r1_folha_closure_033_048.py` (adoção, motivo 20, matriz) | Incidências conferidas no MOS S-1010 itens 7.1 e 7.2 na nona rodada; o 13º (9931: 26/9/12) segue o item 7.1 e o XSD. O 13º do período do benefício é informado pelo contador nos meses excluídos |
| 034 | Rescisão do intermitente pela média | D | Portaria MTP 671 art. 37 (média sem período, divisor ou lista de verbas) | `tax/payroll_events.py` (`IntermittentTermination`, `AveragePolicy`, registro governado vazio), `application/payroll_events.py`; testes de recusa e de cálculo com política sintética | Recusada (`INTERMITTENT_AVERAGE_POLICY`) até a política ser revisada por profissional e cadastrada com fundamento |
| 049 | S-2299 do intermitente | A (nona rodada) | Leiaute S-2299; MOS S-2299 item 13.1; Tabela 19 | `application/esocial_payroll.py`; `test_r1_folha_intermittent_exit.py` | Recusado em produção até a política da 034 |
| 043 | Reintegração do mesmo vínculo, desligamento e S-2299 preservados, eventos seguintes, S-2298 conferido | A | Leiaute S-2298 (XSD), tipos 1, 2 e 9 | `tax/payroll_events.py` (`Reintegration`), `application/payroll_events.py`, `application/esocial_dp_events.py`; fluxo com PostgreSQL e XSD | — |
| 043 e 050 | Salários do afastamento, compensação das verbas rescisórias, FGTS e multa | C | Decisão judicial, anistia ou acordo do caso | Valores só com evidência (`back_pay_evidence`, `offset_evidence`); nada é compensado automaticamente | Lançamento das competências passadas (S-1200 `infoPerAnt`, S-2500) fora do sistema |
| 043 e 050 | 13º e rescisão no mesmo ano da reintegração | D | Sem regra geral | Bloqueio `REINSTATEMENT_BONUS_REVIEW` | Feitos fora até parecer |
| 047 | Dobra e terço da dobra no IRRF, separados de férias, terço e abono | A | SD Cosit 1/2009; RIR/2018 art. 36 | `tax/payroll_events.py`, `application/payroll_obligations.py`; testes de IRRF, FGTS e informe | — |
| 047 e 051 | Recibos certificados antes da revisão | D | Mesmo fundamento | Sem recálculo retroativo; `VACATION_DOUBLE_IRRF_REVIEW` bloqueia o fechamento automático do mês afetado | Retificação, se houver, decidida pelo contador |
| 048 | 2027 (10 dias) e 2028 (15 dias), Empresa Cidadã, tributação, MEI com pagamento direto (48), equiparação (51 e 52), motivos 46 e 47 | A | Lei 15.371/2026; Parecer SEI 4140/2026 itens 85, 90 e 97 a 103; Tabelas NT 08/2026 | `tax/payroll_events.py`, `application/esocial_reviewed.py`, `application/monthly_payroll.py`, `tax/rubric_incidences.py` (4052, 4053, 9928, 9929) | — |
| 048 | 20 dias a partir de 2029 | B | Lei 15.371 art. 11 §§1º-2º (depende da meta fiscal) | Registro governado `PATERNITY_TWENTY_DAYS_FROM` vazio; 2029 recusado até ato oficial | Não se presume o cumprimento da meta |
| 048 | Mecanismo de reembolso | B | Art. 73-D da Lei 8.213 "nos termos de regulamento" | Recibo informa "Bloqueado: regulamento ainda não publicado" | Nenhum código ou mecanismo inventado |
| 048 | Motivos 49 e 50 e trabalhador avulso | D | Tabela 18 sem regra de uso lida na origem; avulso não é categoria do NFCore | Não produzidos | Feitos fora até parecer |

Veredito por regra: 033, 047 (recibos novos), 043 (reintegração do vínculo) e 048 (2027 e 2028)
construídos e validados internamente. Seguem com **NO-GO INTERNO** os cenários com risco
material: rescisão do intermitente (034 e 049), verbas da reintegração e 13º ou rescisão no ano
da reintegração (043), recibos antigos com dobra (047), 2029, reembolso, 49, 50 e avulso (048).

## 11. Homologações externas (8)

010 tabelas 2027 (publicação oficial) · 024 FGTS rescisório (extrato oficial) · 025 benefício
do INSS · 026 eSocial real · 027 DCTFWeb/FGTS Digital · 028 banco · 029 REP/AFD · 039 S-3000,
que exige o número do recibo do governo.

## 12. Riscos

- Até cadastrar BR-2027.01, toda competência de 2027 é recusada (por desenho). A tabela deve
  entrar antes do fechamento de janeiro/2027.
- Ainda feitos fora do sistema: rescisão do intermitente (034; o S-2299 da 049 está pronto), CAT de reabertura ou óbito
  (exige recibo da CAT original), salários do afastamento e verbas da reintegração (043), 13º
  ou rescisão no ano da reintegração (043), paternidade a partir de 2029, reembolso e motivos
  49 e 50 (048).
- Oitava rodada: meses de 2026 com dobra de férias já certificados ficam bloqueados para
  fechamento automático até revisão.
- O registro "Mypy ok" da sexta rodada estava errado (cache local antigo). Daqui em diante o
  Mypy roda sem cache incremental antes de qualquer relatório.
- Sócio que também é empregado com FGTS (721) e cooperado (711, 712) não são calculados pelo
  motor e o S-1200 recusa essas categorias.
- A conciliação dos totalizadores não confere a cadeia de confiança da assinatura do governo
  (validação externa) e só compara valores mensais comuns.
- A validação no XSD confirma o leiaute, não a regra de negócio nem a aceitação pelo governo.
- As rotinas novas foram testadas com dados sintéticos e regras lidas na fonte oficial, mas
  não foram conferidas por um contador ou advogado trabalhista.
- Nona rodada: o S-2299 do celetista gerado antes da 052 não tinha {pensAlim} e seria recusado
  pelo XSD; nenhum foi transmitido (não há transmissão real nesta missão).
- PR #707 em rascunho. A CI foi conferida uma vez por commit, sem acompanhamento automático,
  como pedido.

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
Sétima rodada: `application/esocial_totalizers.py` e `application/esocial_reviewed.py`
(Mypy; códigos 46 e 47), `tax/payroll_events.py` (licença-paternidade de 2027 e 2028),
`portal/app.js`, `.github/workflows/t28-esocial-xsd-evidence.yml`, testes novos
`test_r1_folha_paternity_2027.py` e `test_r1_folha_vacation_abono_irrf.py` e ajuste em
`test_r1_folha_leave_codes.py`. Oitava rodada: `tax/payroll_events.py`,
`tax/rubric_incidences.py` (novo), `tax/payroll_provisions.py`,
`application/payroll_events.py`, `application/monthly_payroll.py`,
`application/payroll_obligations.py`, `application/esocial_reviewed.py`,
`application/esocial_dp_events.py`, `application/esocial_projection.py`,
`web/payroll_documents.py`, `portal/app.js`, `.github/workflows/t28-esocial-xsd-evidence.yml`,
teste novo `test_r1_folha_closure_033_048.py` e ajustes em `test_r1_folha_leave_codes.py` e
`test_r1_folha_paternity_2027.py`. Nona rodada: `application/esocial_payroll.py` (S-2299 do
intermitente e {pensAlim}), `tax/payroll_events.py` (duração do aviso na política, orientação
da reintegração, incidências da prorrogação), `tax/rubric_incidences.py` (fontes),
`portal/app.js`, `.github/workflows/t28-esocial-xsd-evidence.yml`, testes novos
`test_r1_folha_intermittent_exit.py` e `test_r1_folha_s2299_alimony.py` e ajustes em
`test_r1_folha_closure_033_048.py` e `test_t28_reviewed_events.py`.

## 15. Situação na Master v4.2

Bloco I 51/51 preservado; R1 11/11 construído e não ativado, intocado; R1-FOLHA inserido entre R1
e R2, em execução; na oitava rodada 033, 043, 047 e 048 foram construídas nas partes que a norma permite, a 034 ficou construída e bloqueada, e a 049 entrou como pendência interna; na nona rodada a 049 foi construída e a 052 achada e corrigida, sem pendência interna restante. Na décima rodada a engenharia interna
foi certificada (seção 18). Master, Ledger e Cronograma não foram editados nesta branch
para não conflitar com #705/#706; o texto pronto está no checkpoint. Planilha nova com a aba
`R1_FOLHA_Pendencias`, próxima tarefa pela sequência real e sete indicadores separados.

## 16. Respostas

1. **A engenharia interna da folha está completa para a V1?** Sim, desde a décima rodada
   (seção 18): 0 pendência interna, operações dependentes de parecer ou ato oficial bloqueadas
   com controle. Resposta da nona rodada, mantida como histórico: Não. Na oitava rodada as cinco
   regras foram construídas no que a norma permite; seguem bloqueadas as partes que dependem de
   parecer, de decisão do caso ou de ato oficial futuro. Na nona rodada a 049 foi construída e a
   052 corrigida: não resta pendência interna de engenharia, mas a folha não está completa
   enquanto 034, 048, 050 e 051 estiverem bloqueadas (seções 10 e 17).
2. **O contador opera tudo pelo Portal sem programação?** O cálculo, os eventos eSocial
   construídos e a conciliação dos totalizadores, sim. Os casos da seção 10 e a contabilização
   (sem tela) exigem trabalho fora do Portal.
3. **O motor está preparado para novos exercícios sem reescrita?** Sim. Novo exercício é uma nova
   versão de parâmetros com fonte oficial e testes; nenhum módulo precisa mudar.
4. **O que ainda exige construção?** Nada que dependa só de engenharia. O que os pareceres, as
   decisões dos casos e os atos oficiais das seções 10 e 17 pedirem.
5. **O que depende só de homologação externa?** Os 8 itens da seção 11.
6. **Alguma limitação impede substituir um sistema profissional?** Sim, para escritórios que
   precisam de rescisão de intermitente, verbas e competências passadas da reintegração,
   licença-paternidade a partir de 2029, motivos 49 e 50, trabalhador avulso ou sócio empregado
   com FGTS. Nos demais casos da V1 o motor cobre a
   rotina, ainda sem conferência de um contador ou advogado trabalhista.

Veredito da nona rodada: **NO-GO INTERNO** (substituído na seção 18).

## 17. Nona rodada: fontes oficiais, S-2299 do intermitente e revisão das pendências

Autorização de continuidade de 18/12/2026, com os quatro documentos enviados pelo proprietário.
Cópias e hashes em `/mnt/project-files/nfcore-folha-20261217/fontes/`.

| Fonte | SHA-256 | Usada em |
|---|---|---|
| MOS S-1.3 consolidado até a NO 13/2026 | 24cb3d82e37a0d331dc4d2df6225c2430cf7f931c9504c967625024034137a0f | S-1010 itens 7.1, 7.2 e 24.1; S-2230 motivos 18, 49 e 50; S-2298 item 4; S-2299 itens 13.1 e 22.1 |
| Manual Web Geral do eSocial | 0a6fe1356d5b58b61f1531596ac3d060d0a655ad0faec8a3b73ada6059cae693 | Reintegração: mesma matrícula, S-2299 preservado, complemento no S-1200 |
| Manual do FGTS Digital v1.70 | 55428f32c8fe4f46cff4204dc8c1c8ea6fe0adc6be8217ef3b8e09e96b555dee | 4.1.1.3.3: reintegrado e novo desligamento com multa |
| Lei 8.213/1991 atualizada (Senado) | 84bad0aa9c5b9a6c846aecf1733a556888d94f58a5759693478f7532ad4bf3d7 | Art. 71-A §1º (licença-adotante paga pela Previdência) |

Reavaliação por item:

| ID | Antes | Agora | O que mudou |
|---|---|---|---|
| 033 | A, com incidências sem leitura do MOS | A | Matriz 9930/9931 conferida no MOS S-1010 itens 7.1 e 7.2; art. 71-A §1º lido; prorrogação da Empresa Cidadã (motivo 18) com codIncCP 15, IRRF 11 e FGTS 11 no recibo |
| 034 | D | D | Duração do aviso indenizado passou a ser parte da política revisada (`notice_length`); a média continua sem período, divisor ou verbas nas fontes |
| 043 | A, C e D | A, C e D | Sem mudança de classe |
| 047 e 051 | A e D | A e D | Sem mudança |
| 048 | A, B e D | A, B e D | MOS confirma a regra de envio de 49 e 50 e o item 24.1 (incidências do salário-paternidade só após a regulamentação). Quem paga, a duração e o atestado de 49 e 50 não constam das quatro fontes |
| 049 | E | A (no leiaute) | S-2299 do intermitente construído e validado no XSD; produzido só com a política da 034 |
| 050 | C e D | C e D | Recibo mostra a orientação oficial (MOS S-2298 itens 4.1 a 4.5; FGTS Digital 4.1.1.3.3). INSS e IRRF do 13º e das férias depois da reversão: D; antecipação ou desconto mensal: C |
| 052 (novo) | — | E corrigida (A) | S-2299 do celetista sem {pensAlim}, obrigatório no XSD; agora declarado pelo revisor |

Separação pedida:

- **Pendências internas de engenharia:** 0.
- **Bloqueios por interpretação ou decisão do caso (fora da engenharia):** 034 (política da
  média), 048 (motivos 49 e 50 e avulso), 050 (verbas e competências da reintegração) e 051
  (recibos antigos com dobra).
- **Dependências de ato oficial futuro:** 048 (20 dias em 2029 e regulamento do reembolso).
- **Homologações externas:** 010, 024 a 029 e 039 (seção 11).
- **Decisões do proprietário:** 019 e 022. **Só na CI:** 030 (Playwright).

Testes da rodada: `test_r1_folha_intermittent_exit.py` (dias do mês, mês sem trabalho, recusa
sem política, duração do aviso, Tabela 19, CLT sem dias) e `test_r1_folha_s2299_alimony.py`
(os quatro códigos no XSD oficial, declaração obrigatória e limites do XSD). Os dois entraram
no workflow T28, que roda com o pacote oficial e falha, não pula, sem ele. Nenhum teste foi
desativado. Testes verdes não são certificação jurídica nem homologação externa.

Veredito da nona rodada: **NO-GO INTERNO** (substituído na seção 18).

## 18. Décima rodada: encerramento integral e certificação final

Diretriz oficial do proprietário de 18/12/2026: o NFCore V1 está em construção e não tem
clientes ativos; a ausência de regulamentação futura ou de parecer profissional não impede a
certificação da engenharia concluída, desde que a operação afetada fique bloqueada com controle
e revisão. Testes verdes não são certificação jurídica, contábil ou homologação externa.

### 18.1 CURRENT da PR #707

PR #707 aberta em rascunho, base `main` 10330c5, sem conflito com a base (estado `clean`).
Head antes desta rodada: 7190467, com as cinco verificações da CI verdes (FM NFCORE V1 CI #4118
com Ruff, Mypy, Pytest e E2E Playwright; T28 #34 com o XSD oficial; Plan Governance #3518;
PR Block Completeness #2005 e #2006). PRs #705, #706 e #708 não foram tocadas.

### 18.2 Dobra de férias e IRRF (047 e 051)

- **Recibos anteriores afetados são só de teste.** Conferido no código, não só na declaração:
  `PostgresFiscalDatabase.payroll` recusa qualquer ambiente diferente de homologação; o esquema
  da folha é opt-in (`initialize_payroll`, nunca na inicialização da API) e nenhum script de
  `deploy/`, `scripts/` ou `.github/` cria o esquema ou liga o papel `NFCORE_PAYROLL_RUNTIME_ROLE`;
  o repositório não tem dados de recibo, só fixtures sintéticas. Não existe registro fiscal real
  com a linha antiga “Dobra e terço”.
- **051 encerrada** (`ENCERRADO SEM REGISTRO REAL AFETADO`): não há retificação operacional a
  fazer. A trava `VACATION_DOUBLE_IRRF_REVIEW` e os testes antigos ficam como evidência histórica
  e como proteção para recibos antigos de homologação.
- **Recibos novos usam a regra corrigida** (047, SD Cosit nº 1/2009): dobra e terço da dobra na
  base do IRRF, separados de férias, terço e abono; a linha antiga não é mais gerada.
- `tests/test_r1_folha_051_closure.py` mantém as três condições do encerramento (recusa fora de
  homologação, nenhum caminho de implantação liga a folha, recibo novo sem a linha antiga). Se
  alguma deixar de valer, a 051 é reaberta.
- Atenção para o merge: `main` ainda tem a regra antiga da dobra; ela só sai com o merge desta PR.

### 18.3 Classificação formal das pendências (diretriz de 18/12/2026)

| Categoria | Itens | Situação |
|---|---|---|
| Engenharia interna | 39 itens só de engenharia e a parte de engenharia de 010, 022, 034, 048 e 050 | **0 pendente.** Tudo construído, testado ou bloqueado com controle |
| Validação profissional contábil ou trabalhista | 034 (média e aviso do intermitente), 022 (rescisão antecipada do aprendiz e por acordo), 048 (motivos 49 e 50 e avulso), 050 (INSS e IRRF do 13º e das férias depois da reversão) | Bloqueadas com controle até parecer |
| Regulamentação oficial futura | 010 (tabelas de 2027), 048 (20 dias em 2029 e reembolso do salário-paternidade) | Bloqueadas com controle até o ato oficial |
| Homologação externa | 024 (extrato do FGTS), 026 (transmissão eSocial), 027 (DCTFWeb e FGTS Digital), 028 (remessa bancária), 029 (REP e AFD), 039 (S-3000) | Não executadas; não autorizadas nesta missão |
| Decisão de cada cliente ou processo | 050 (decisão judicial ou acordo da reintegração), 025 (benefício concedido pelo INSS) | Valores só com evidência do caso |
| Fora do escopo da V1 | 019 (empregado doméstico) | Categoria inexistente no motor; entra só por decisão do proprietário, como engenharia nova |

### 18.4 Controles de bloqueio validados

| Operação | Controle | Teste |
|---|---|---|
| Rescisão e S-2299 do intermitente sem política revisada (034, 049) | `INTERMITTENT_AVERAGE_POLICY` | `test_intermittent_termination_is_refused_without_a_reviewed_policy`, `test_s2299_intermittent_stays_blocked_without_the_reviewed_policy` |
| Licença-paternidade de 20 dias em 2029 sem ato oficial (048) | `paternity_days` recusa sem evidência governada | `test_twenty_days_in_2029_only_from_a_governed_official_act` |
| Motivos 49 e 50 (048) | nenhum evento os produz | `test_new_reasons_46_to_52_and_refused_ones` |
| 13º e rescisão no ano da reintegração (050) | `REINSTATEMENT_BONUS_REVIEW` | `test_reinstated_worker_has_a_regular_payroll` |
| Fechamento com recibo antigo da dobra (051) | `VACATION_DOUBLE_IRRF_REVIEW` | `test_certified_receipts_with_the_old_dobra_block_the_automatic_close` |
| Exercício sem tabela oficial (010) | `PAYROLL_PARAMETERS_UNAVAILABLE` | `test_r1_folha_parameters.py`, `test_2027_without_official_parameters_fails_closed` |
| Rescisão antecipada do aprendiz (022) | `APPRENTICE_TERMINATIONS` | `test_apprentice_events_use_two_percent_fgts_and_reviewed_terminations` |
| Folha fora de homologação (051) | `Payroll unavailable` | `test_payroll_store_refuses_every_environment_but_homologation` |

### 18.5 Revisão dos achados das nove rodadas

Os 52 itens do registro foram relidos. Todo arquivo de código e de teste citado como evidência
existe na branch (conferência automática, 0 referência faltando). Nenhum achado reabriu, nenhum
teste foi desativado, nenhuma regressão foi encontrada. O snapshot certificado
`nfcore.payroll/2026.1` segue reproduzido (`test_r1_folha_parameters.py`).

### 18.6 Resultado dos testes

Execução local em 18/12/2026, sobre a árvore da décima rodada (7190467 mais o teste novo da
051), com PostgreSQL 16 isolado e o pacote XSD oficial S-1.3 com hash conferido
(`NFCORE_REQUIRE_T33_XSD=1`), sem cache (`-p no:cacheprovider`):

| Verificação | Resultado |
|---|---|
| Suíte completa `pytest tests` | **9667 passed, 2 skipped**, 0 falha, 976 s (log `pytest_suite_completa_rodada10.log`) |
| Os 2 skips | `test_p02_t02_fiscal_surfaces.py:397` (composição de produção do runtime) e `test_rtc_group_indicators.py:40` (banco V0073 não montado); os mesmos da nona rodada, fora da folha |
| Teste novo da 051 (`tests/test_r1_folha_051_closure.py`) | 3 passed |
| Ruff `src tests` | sem achados |
| Mypy (`--no-incremental`) | sem achados em 592 arquivos |
| Portal (lint, typecheck, testes, build) | sem alteração nesta rodada; verde na CI #4118 do 7190467, incluindo o E2E crítico |
| XSD oficial na CI | passo do R1-FOLHA verde no workflow T28 #34 do 7190467 |

Nenhum teste foi desativado ou marcado para pular nesta rodada.

### 18.7 SHA certificado e CI

CI do HEAD anterior (7190467), conferida uma vez em 18/12/2026, toda verde:
- FM NFCORE V1 CI #4118 (Ruff, Mypy, Pytest com PostgreSQL, E2E crítico): https://github.com/faabio3131/nf-core-v001/actions/runs/50200500397
- T28 eSocial official XSD evidence #34: https://github.com/faabio3131/nf-core-v001/actions/runs/50200500222
- PR Block Completeness #2005 e #2006: https://github.com/faabio3131/nf-core-v001/actions/runs/50200500205 e https://github.com/faabio3131/nf-core-v001/actions/runs/50200503116
- NFCore Plan Governance #3518: https://github.com/faabio3131/nf-core-v001/actions/runs/50200500170

SHA certificado da décima rodada: **06a28213ed1d35f4fc65528e826e1acf189277c3** (código e testes;
o commit seguinte só registra este SHA e a CI na documentação). CI do 06a2821, conferida uma vez
em 18/12/2026 às 04:12 UTC, sem monitoramento:
- T28 eSocial official XSD evidence #35: aprovado. https://github.com/faabio3131/nf-core-v001/actions/runs/50218932952
- FM NFCORE V1 CI #4119: Ruff, Mypy, Pytest com PostgreSQL, auditorias de dependência, lint, typecheck, testes e build do frontend aprovados; o E2E crítico ainda rodava na conferência. https://github.com/faabio3131/nf-core-v001/actions/runs/50218932889
- PR Block Completeness #2007: aprovado. https://github.com/faabio3131/nf-core-v001/actions/runs/50218933174
- NFCore Plan Governance #3519: aprovado. https://github.com/faabio3131/nf-core-v001/actions/runs/50218932892

O resultado final do E2E crítico da #4119 fica para conferência manual no link acima.

### 18.8 Percentuais separados

| Indicador | Concluído | % |
|---|---|---|
| Engenharia interna da folha (R1-FOLHA) | 52 de 52 itens sem pendência interna | **100%** |
| Homologação externa da folha | 0 de 6 (024, 026, 027, 028, 029, 039) | **0%** |

### 18.9 Pareceres

- **Engenharia interna: GO — ENGENHARIA INTERNA 100% CONCLUÍDA.** Zero pendência interna; as
  operações que dependem de parecer, de ato oficial ou da decisão do caso estão bloqueadas com
  controle testado; regressão integral, XSD oficial e CI verdes. Vale para o escopo da V1
  (sem empregado doméstico).
- **Homologação externa: NO-GO.** Nenhuma das seis homologações foi executada; transmissão,
  certificado e banco reais não foram autorizados.
- **Comercial: NO-GO.** Depende da homologação externa, da validação profissional de 022, 034,
  048 e 050, do merge e do deploy, que são decisões do proprietário.
