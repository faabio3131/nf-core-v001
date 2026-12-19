# NFCore R1-RTC — evidência normativa e gate local

Base da PR #708: `e4826d8e0e6100406d8a83875bd9e4b0e2b5b6f6` (main de referência `c17c987`).
A [matriz canônica](../NFCORE_R1_RTC_CONFORMIDADE.md#5-matriz-de-requisitos) tem as 40 linhas,
incluindo F1–F6. A métrica documental 34 = D + D* inclui ressalvas;
não significa 34 homologados nem prova que todos os testes foram refeitos neste patch.
Nenhuma das seis linhas sem demonstração integral foi promovida a GO.

| ID | Fonte, versão e recorte | Implementação/evidência | Resultado e próximo gate |
|---|---|---|---|
| A9 | [SVRS DF-e](https://dfe-portal.svrs.rs.gov.br/DFE/Documentos): cCredPres 1.70 (01/10), 13 códigos; SHA-256 `5afee01483e532b342700f8c2786f95ba6cf91a4e23ceccfbeb34bf1afef9ee1`. LC 214 arts. 168–171; Ato 12 art. 13. | `rtc_official_tables.py`: documento, tributo, janela, modalidade, dedução; `test_rtc_official_tables.py`. Apropriação/estorno existente segue no EconomyStore. | **E/NO-GO** ponta a ponta. Pagamento, alíquota oficial aplicável e autoridade por operação ainda não ligados ao motor/Portal. Código 01 tem hipótese transitória específica no Ato 12: não inferir regra estadual. |
| A13 | [LC 214 art. 106](https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214compilado.htm#art106), [Decreto 12.955 art. 187](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/d12955.htm#art187), [CGIBS 6 art. 187](https://www.cgibs.gov.br/upload/arquivos/202604/30084927-res-cgibs-n-6-30-abr-2026-regulamenta-o-ibs.pdf#page=69), CST 550 / cClassTrib 550016. | `federal_benefits.py` e regressões F1. Suspensão, habilitação/projeto, prazo e conversão condicionada; §4 exige revisão da condição transitória. | **D/NO-GO** para operação sem habilitação/projeto/uso comprovados; sem migração em massa. |
| A14 | [LC 214 art. 542 XXXIV d e 544 III](https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214compilado.htm#art542); [LC 216 art. 3º](https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp216.htm#art3) e Lei 13.043 art. 28-A. | `federal_benefits.py` e F2: RECAP revogado em 01/01/2027; gatilho de REINTEGRA distingue cobrança efetiva da CBS e extinção das contribuições anteriores. Arts. 108–109 não são equivalência automática. | **D/NO-GO** para saldo/transição sem revisão aplicável; não converter benefícios antigos em IBS/CBS. |
| A15 | [Lei 15.588 art. 40 III](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/lei/l15588.htm), NT 2026.013 / IT 2026.004, [Portaria MF 3.074](https://normas.receita.fazenda.gov.br/sijut2consulta/link.action?idAto=154060) + MF 3.543, [Decreto 13.194](https://planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/d13194.htm). | IS: efeito legal em 02/02/2027; agenda técnica distinta. CBS monofásica: versão por período. ZFM/ALC: cadastro ativo e, conforme a operação, projeto aprovado e outros comprovantes. Mensagem de bloqueio alinhada em `rtc_special_regimes.py`, sem liberar o regime; regressão 01/02–02/02. | **E/NO-GO**: faltam os binários IS e o XSD aplicável, regras efetivas por grupo e integração testada. Guardas de emissão preservadas. |
| C2 | cClassTrib/CST 1.71 SHA-256 `d104ce4df4d2fd8ea6329ce794d8d8ce03855f3adc1692b99f5446d87c4c71f8`, 173 classificações/18 CST; 010i v1.02, IT 1.71 e AC12. Inventário de originais no manifesto de entrega. | `rtc_official_artifacts.py`, `rtc_official_tables.py` e regressões de arquivo, vigência/CST e XML local. Não troca o leiaute ativo. | **E/NO-GO** integral. Falta cobrir cBenef por UF, complementar IS e validar schema efetivo/transporte. |
| D1 | Master v4.2, #705/#707 preservadas, #709 trilha própria. | Anexo da candidata no Master e este registro; sem alterar o Ledger concorrente. | **D/NO-GO** integrado: aprovação e reconciliação da #709. |

## Divergências que afetam a implementação

- IT 1.70 introduz indicadores de pagamento/documento na cCredPres e retira a modalidade
  de apropriação via nota dos códigos 01/03. IT 1.71 altera a classificação, inclusive
  `indDIR` em 410003/410999; não renomear a versão independente da cCredPres para 1.71.
  PDF 1.70 original não recuperado; delta lido no histórico oficial do PDF 1.71.
- O XSD histórico do evento 211110 não tem os mesmos bytes do XSD do 010i apesar do nome
  `e211110_v1.00.xsd`. O do 010i adiciona `@versao` obrigatório, usa `TcCredPres` e
  tem restrição de duplicidade por `gCredPresOper`. Nenhum dos dois autoriza inventar
  a tag `indDecPag`. Evidência de pagamento é um requisito distinto de XML válido.
- Não inferir cClassTrib numérico quando o vínculo original é texto, dedução quando
  o indicador está vazio nem início de vigência ausente. Código 02 não é NF-e;
  no 03, CBS inicia em 2027 e IBS em 2029.
- Calculadora V0073 e emissão existente seguem inalteradas. Devolução ajustada pela competência
  original e ST já têm requisitos de regressão; não inventar regra de liquidação para a devolução
  que cruza a transição, nem elevar FCP/DIFAL bloqueados por falta de prova.
- Os resultados internos e de construção não são aceite de autorizador nem prontidão comercial.

## Ingestão complementar das fontes

Os 12 arquivos do segundo acervo também tiveram tamanho e SHA-256 conferidos.
O [manifesto complementar](MANIFESTO_COMPLEMENTAR_RTC_2026-12-19.csv) registra
as fontes de cBenef para SP, ES, PR, RS, SC e DF. O PDF de cinco páginas do DF
é um recorte identificado, não o original integral do Diário Oficial. Essa
incorporação é evidência documental de C2, não ingestão operacional da cBenef
nem certificação de vigência de cada código. A fonte legal de GO abaixo também
é evidência documental; GO e RJ não foram liberados em produção.

O [manifesto de verificação](MANIFESTO_FONTES_R1_RTC_2026-12-19.csv) distingue
hash informado pelo acervo e hash efetivamente recalculado. Das 16 cópias
recuperadas, **13 conferem e 3 divergem**: Lei 11.196/2005 compilada, Lei
12.546/2011 compilada e Portaria RFB 635/2025. As três cópias divergentes
não são usadas como evidência de conformidade. Os documentos de referência
ficam no acervo; não são insumos executáveis nem foram copiados para o repositório.

- **A5:** LC 214, art. 379, e Decreto 12.955, art. 603, dão base específica
  para a análise do crédito de CBS sobre devolução a partir de 2027 de bens
  vendidos antes do corte. Não confundir com a escolha da competência do
  cálculo original nem estender a cancelamentos/ajustes indistintamente.
  Falta ligar a prova da operação original e os requisitos do regime à
  apuração governada, com controle de duplicidade. Sem apropriação automática.
- **A14:** a Lei 12.546/2011 é referência histórica, não substitui a análise
  da Lei 13.043/2014 e da LC 216/2025. Divergência de hash na cópia não altera
  o bloqueio de migração automática.
- **A15:** o 010i contém o grupo base do IS, não comprova suporte integral
  ao leiaute da NT 2026.013. Continuam exigidos os originais cClassTribIS e
  NCMIS, o conjunto XSD efetivo e testes por vigência/ambiente.
- **C2:** o HTML consolidado de Goiás foi recuperado com hash correspondente
  ao manifesto. Não foi promovido a tabela operacional do motor, pois versão
  aplicável, vigência por código e integração precisam de demonstração.
  Os espelhos 1.61 do CGIBS e da SVRS são arquivos distintos, com hashes
  próprios; não intercambiar os bytes. Rio de Janeiro e PDF histórico do
  IT 1.70 ainda sem original íntegro nesta verificação.

**Gate:** CI integral e governança aplicadas ao commit candidato, T2 efetiva,
restante da integração fiscal/Portal e reconciliação D1 pela trilha própria.
A métrica documental permanece 34/40, com ressalvas. Nenhum bloqueio foi removido.

## Regressão de fechamento parcial — A9 e calendário técnico do IS

- **A9 / concorrência:** apropriação e estorno passam a serializar a leitura da
  última versão e o append no mesmo fluxo do `EconomyStore`, por identidade
  fiscal e escopo da transação. O fluxo concorrente com PostgreSQL prova que
  dois estornos que cabem separadamente no saldo anterior não podem consumir o
  mesmo saldo: uma transação avança e a outra é recusada pela regra cumulativa.
  Nenhuma nova tabela ou migration; não habilita creditamento, Portal ou emissão.
- **A15 / evidência primária:** a [NT 2026.013 v1.00, cronograma](https://www.nfe.fazenda.gov.br/portal/exibirArquivo.aspx?AspxAutoDetectCookieSupport=1&conteudo=BEIigWk%2BJUg%3D#page=3)
  informa implantação de campos e regras em teste em **25/01/2027**;
  em produção, campos em **02/02/2027** e regras de validação em **15/03/2027**.
  Para IS, o leiaute e as validações desta NT substituem os da série NT
  2025.002. O [IT 2026.004 v1.00](https://www.nfe.fazenda.gov.br/portal/exibirArquivo.aspx?AspxAutoDetectCookieSupport=1&conteudo=7%2FpL4JcNqWM%3D#page=4)
  distingue as planilhas cClassTribIS (abas cClassIS e CSTIS) e NCMIS
  (NCM × EXTIPI). Texto consultado não equivale à posse dos binários
  originais do XSD e das tabelas. Não ativar pela data sozinha.
- **D1:** #709 permanece aberta, HEAD observado `7614cc832d0f52ad7db2769c4bc39e3529f31e0b`.
  A nota de continuidade da #708 não substitui o aceite dessa trilha nem
  antecipa movimento de IDs do Ledger.
- **Prova local deste delta:** 125 testes fiscais, de persistência e de
  integridade passaram em rodada com PostgreSQL 16 isolado, incluindo
  concorrência, isolamento, imutabilidade e cálculo. Ruff e Mypy passaram.
  Sem execução de CI remota para esta árvore.

### A5/C1 — devolução entregue após a transição

- O [art. 379 da LC 214](https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214compilado.htm#art379)
  e o [art. 603 do Decreto 12.955](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/d12955.htm#art603)
  vinculam o crédito ao PIS/Cofins que efetivamente incidiu sobre os bens
  recebidos em devolução a partir de 01/01/2027 de vendas anteriores. Só cabe
  compensação com CBS, vedados ressarcimento e compensação com outros tributos.
- A NT 2026.011 §2.13 (PDF SVRS do acervo, SHA-256
  `d74a49a2a8260f776ff45bc1f1e0bd2663b76a92f81d1fb8d2c448420e545196`)
  especifica evento separado 211122: NF-e 55 no Ambiente Nacional, autoria
  do fornecedor no papel correto (emitente na entrada, destinatário na saída),
  dados por item e apenas um evento ativo não incremental por NF-e.
  O cronograma técnico prevê 11/01/2027 em teste e 18/01/2027 em produção.
  A regra de validação 2P21-50 lista devolução e tipos específicos de
  recusa; não estender a cancelamento, ajuste genérico ou NFC-e.
- O detalhe válido `detEvento` foi exercitado contra o XSD do 010i v1.02;
  versões faltantes, item duplicado, valor negativo e IBS no lugar da CBS
  são rejeitados. Estoque/recebimento, identidade do autor, vínculo com notas,
  cálculo/compensação, cadeia de cancelamento e autorização permanecem gates
  distintos. Nenhum evento foi assinado ou transmitido.

## Reconciliação do patch V4 do Gemini

- **A9:** a consulta resumida proposta na V4 reutiliza o XLSX da SVRS com
  hash conferido e as mesmas 13 linhas da consulta completa. O JSON derivado
  duplicado não foi mantido como segunda fonte. Preservadas as verificações
  por modelo, modalidade, vigência, dedução e a serialização do ledger.
- **A13/A14:** REIDI segue em revisão de habilitação/projeto. Para REINTEGRA,
  a referência histórica da LC 214 não substitui o gatilho do art. 28-A da
  Lei 13.043/2014. RECAP e REINTEGRA não são migrados automaticamente.
- **C2 / GO:** os 303 códigos do índice derivado conferem com o HTML oficial
  (hash no manifesto). O carregador verifica também o hash do próprio JSON,
  origem e contagem. Presença no índice não prova vigência, CST ou direito.
  A Portaria RFB 635/2025 não foi marcada como verificada: a cópia do acervo
  conferido e o SHA-256 esperado ainda não foram reconciliados.
- **Etapa 3 no Windows:** NT 2026.013, IT 2026.004, cClassTribIS, NCMIS e
  PDF do IT 2025.002 v1.70 terminaram em sequência de redirecionamentos
  HTTP 302 (curl 47), inclusive com cookies habilitados. Os dois endereços
  da SEFAZ-RJ falharam na resolução de nome (curl 6, sem HTTP). Nenhum
  original foi obtido nesta tentativa. Sem novos JSONs ou liberação.

## Engenharia interna — item arquivado, Central de Economia, A9 e C2

| Trilha | Autoridade utilizada | Concluído neste recorte | O que não foi liberado |
|---|---|---|---|
| A9 | O Portal autoriza o escopo SERVER-SIDE; o perfil do emitente, o lifecycle, a NF-e modelo 55 e o item vêm do acervo canônico. O calendário vem da emissão e a linha tem versão e hash do XLSX original. | Prévia em homologação: confere identidade da aquisição, status da NF-e, tributo, código, modalidade, documento e vigência. Retorna identificador e hash da prova sem expor XML ou chave e sem aceitar valores, prova de pagamento ou autoridade do navegador. | A prévia não reconhece crédito, não calcula sobre valores informados, não grava em ledger e não transmite. Restam autoridade de enquadramento, base/alíquota aprovadas, prova de pagamento quando aplicável, evento e conciliação autorizada. |
| C2 | Originais ES 2026-11-12 (248 códigos/249 linhas) e RS 2026-12-14 (537 códigos/541 linhas) com hash e tamanho conferidos. | Confere cBenef × CST × vigência na data exata da NF-e arquivada, por UF da unidade e do documento. Bloqueia ambiguidade, vigência ausente/expirada, código/CST incompatível e fonte não verificada. Retorna versão, hash e vigência da linha. | Não concede benefício, não relaxa T09/T13/T14, não altera cálculo de emissão. GO segue índice documental. SP não tem vigência por linha nessa planilha; PR/SC/DF não foram promovidos neste recorte e RJ segue sem original confirmado. |

As duas consultas exigem sessão, permissão `audit.read`, estabelecimento e
ambiente autorizados e CSRF. A rota recusa produção; o browser só envia IDs
e seletores não autoritativos. O escopo atual não supõe que a aquisição de
terceiros tenha documento consolidado no arquivo canônico. Documento cancelado,
sem autorização vigente, fora da competência, fora do escopo ou duplo é recusado.
O denominador da matriz permanece 40, com 34 demonstrados incluindo ressalvas.
Nenhum estado de certificação foi promovido.

### Adendo de evidência: cinco anexos oficiais recebidos do proprietário

O [manifesto](MANIFESTO_IS_ORIGINAIS_RECEBIDOS_2026-12-19.csv) registra os
cinco SHA-256 recalculados. PDFs identificados: IT 2025.002 v1.70 (13 páginas),
NT 2026.013 v1.00 (11 páginas) e IT 2026.004 v1.00 (7 páginas). As versões,
estrutura e cronograma são consistentes com a publicação do Portal NF-e.
Os binários foram fornecidos pelo proprietário; não se afirma redownload
independente bem-sucedido naquele Portal. O bloqueio de download anterior
consta apenas como histórico. Os três PDFs permanecem no acervo.

As duas planilhas foram embarcadas intactas: 39 classificações cClassIS,
cinco CSTIS e 149 pares NCM × EXTIPI. A validação por hash antecede a leitura;
CST vinculado e distinção entre o produto sem destaque e com EXTIPI
foram testados. Nenhuma alíquota foi aplicada automaticamente.
Ainda faltam o XSD específico aplicável, cálculo/precedência integrados,
testes de XML e autorização separada. RJ continua pendente.
