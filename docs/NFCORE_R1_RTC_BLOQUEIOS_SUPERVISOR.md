# NFCore V1 · R1-RTC · Bloqueios e dúvidas normativas para o supervisor

**Data:** 18/12/2026 · **PR:** #708 (rascunho) · **Relatório principal:** `docs/NFCORE_R1_RTC_CONFORMIDADE.md`

Este documento separa o que a engenharia **não pode resolver sozinha**. Cada item tem uma pergunta objetiva, a fonte primária que a responderia e o que o sistema faz enquanto a resposta não chega. Em todos os casos o comportamento atual é de falha segura: o NFCore recusa ou abre revisão humana, nunca escolhe uma interpretação por inferência.

Para cada resposta, pedimos: o dispositivo exato (lei, artigo, parágrafo, inciso), a URL oficial e a data de leitura. Uma resposta sem fonte primária não destrava o item.

## Parte 1 · Os quatro bloqueios

### A13 · Sucessor do REIDI para IBS e CBS

- **Pergunta:** o art. 106 da LC 214/2025 cria um regime de suspensão de IBS e CBS para infraestrutura que sucede o REIDI? Se sim, quais são os requisitos de habilitação, a partir de quando vale e se a habilitação no REIDI antigo é aproveitada ou exige novo pedido?
- **Fonte esperada:** LC 214/2025, art. 106 e seguintes, texto compilado no Planalto ou na Câmara.
- **Comportamento atual:** a partir de 2027 o REIDI aparece como `not_applicable` para PIS/Cofins e abre `review_required` do sucessor, sem migração automática.

### A14 · Sucessores do RECAP e do REINTEGRA

- **Pergunta:** a LC 214/2025 ou norma posterior prevê regime que substitua o RECAP (suspensão na compra de bens de capital por exportadoras) e o REINTEGRA (crédito de PIS/Cofins ao exportador) para IBS e CBS? Se sim, quais dispositivos?
- **Fonte esperada:** LC 214/2025 (capítulos de exportação e de bens de capital) e eventual lei ou decreto de 2026.
- **Comportamento atual:** RECAP com motivo `recap_successor_not_established_in_primary_source`; REINTEGRA com `reintegra_pis_cofins_credit_basis_extinct`. Nenhum caminho é sugerido.

### C2 · Artefatos oficiais de leiaute e de tabelas

- **Pergunta:** quais são as versões **vigentes em 18/12/2026**, com URL oficial de download, de:
  1. tabela cClassTrib (o NFCore tem 170 entradas; qual a versão e a data da tabela oficial mais recente?);
  2. tabela cCredPres;
  3. tabela cBenef de cada UF onde o cliente opera;
  4. pacote de schemas da NF-e/NFC-e (o NFCore valida com PL_010g v1.03; há pacote mais novo?);
  5. Nota Técnica 2025.002 e suas revisões, e o Ato Conjunto RFB/CGIBS 12/2026.
  6. pacote de schemas de eventos da NF-e (Carta de Correção 110110 e os eventos de IBS/CBS), com a versão e o leiaute das notas de débito e crédito (finNFe 5 e 6, `tpNFDebito` e `tpNFCredito`).
- **Para que serve:** com esses arquivos e seus hashes, a engenharia constrói a correspondência NCM → anexo da LC 214 (A8) o cálculo de crédito presumido (A9), hoje recusados, e as notas de débito e crédito, a CC-e e os eventos de IBS/CBS (parte restante de C1).
- **Comportamento atual:** classificações que exigem grupos ainda não implementados (gCredPresOper, gEstornoCred, monofásico, Imposto Seletivo, ZFM) são recusadas na emissão.

### D1 · Ledger e Master

- **Natureza:** operacional, não normativa. Não precisa de pesquisa.
- **Situação:** o ledger e a Master de conclusão são alterados pelas PRs #705 e #706, ainda abertas. Editá-los nesta PR criaria conflito certo. As entradas prontas estão na seção 9 do relatório principal.
- **O que destrava:** a decisão do Fábio sobre #705 e #707. Depois disso as entradas são aplicadas.

## Parte 2 · Dúvidas que limitam entregas já feitas

### A5 · Devolução em 2027 de venda de 2026

**Atualização:** LC 214, art. 379, e Decreto 12.955, art. 603, fundamentam a trilha de
crédito de CBS para devolução elegível. A apuração governada não foi integrada;
o cálculo pela competência original e a revisão fiscal permanecem separados.

- **Já feito:** a devolução usa a regra da competência da venda original (2026) e registra que atravessou a extinção do PIS/Cofins.
- **Pergunta:** como se liquida o PIS/Cofins de uma devolução, cancelamento ou ajuste feito a partir de 01/01/2027 sobre venda de 2026? Há crédito, estorno na EFD-Contribuições do período original, compensação com CBS ou outra regra de transição?
- **Fonte esperada:** LC 214/2025 (disposições de transição de PIS/Cofins para CBS) e eventual IN RFB de 2026.
- **Comportamento atual:** o cálculo segue a regra de 2026 e a decisão sai marcada para revisão fiscal.

### A10 (a) · FCP em 2029–2032

- **Pergunta:** o adicional do Fundo de Combate à Pobreza (ADCT art. 82) é reduzido pelas proporções do art. 128 do ADCT (9/10, 8/10, 7/10 e 6/10)? Algum convênio CONFAZ ou lei complementar trata disso?
- **Comportamento atual:** FCP positivo é recusado em 2029–2032.

### A10 (b) · Alíquota interestadual e DIFAL em 2029–2032

- **Pergunta:** as alíquotas interestaduais fixadas por Resolução do Senado (4%, 7% e 12%) contam como "alíquotas fixadas nas respectivas legislações" para o art. 128 do ADCT? Em outras palavras: em 2029 a alíquota interestadual de 12% passa a 10,8%?
- **Por que importa:** decide o DIFAL e também o ICMS próprio nas operações interestaduais.
- **Comportamento atual:** DIFAL positivo é recusado em 2029–2032.

### A10 (c) · Leiaute do campo pICMSInter

- **Pergunta:** há Nota Técnica publicada ou prevista que altere a enumeração do campo `pICMSInter` (hoje só aceita 4.00, 7.00 ou 12.00 no schema PL_010g)? Se a resposta de A10 (b) for "sim, reduz", o leiaute atual não comporta 10,80.
- **Comportamento atual:** o teste `test_official_schema_only_accepts_the_three_senate_interstate_rates` fixa a lista fechada do schema oficial (4.00, 7.00, 12.00). Se um pacote novo trouxer outro valor, o teste falha e o bloqueio do DIFAL no motor é revisto antes de ser liberado.

### A6 · Simples Nacional e MEI na transição

- **Já feito:** Presumido e Real seguem o regime regular (LC 214, art. 41, § 1º). No Simples, 2026 fica sem efeito; a partir de 2027 o motor exige a prova da opção (unificado no DAS ou IBS/CBS por fora). MEI nunca é presumido.
- **Pergunta 1:** como fica a partilha do ICMS e do ISS dentro do DAS em 2029–2032? A LC 123 terá anexos novos que apliquem as proporções do art. 128 do ADCT, ou a parcela segue a tabela atual?
- **Pergunta 2:** qual é o tratamento do MEI (valor fixo do SIMEI) quanto ao IBS e à CBS a partir de 2027?
- **Pergunta 3:** qual é a extensão exata do crédito do adquirente quando o fornecedor do Simples recolhe pelo DAS (LC 214, art. 47, § 9º, II)? O texto lido ficou cortado nesse ponto.
- **Pergunta 4:** os optantes do Simples recolhem ou destacam as alíquotas de teste de 2026 (arts. 343 a 348 da LC 214)? A cópia lida da lei não alcançou esses artigos.
- **Comportamento atual:** a linha do tempo marca esses pontos como revisão obrigatória e não mostra alíquota.

## Atualização da candidata local de 19/12/2026

- **A9/C2:** XLSX SVRS cCredPres 1.70 e cClassTrib/CST 1.71 verificados. A evidência de pagamento/ato revisado, o cálculo e o transporte não são provados pela tabela; a integração ponta a ponta segue pendente.
- **A13/A14:** fontes primárias localizadas; instrução consultiva corrigida, sem autorizar habilitação, migração ou tratamento de saldos por inferência.
- **A15/IS:** Lei 15.588/2026, NT 2026.013 e IT 2026.004 são fontes novas. O bloqueio permanece por falta de snapshots/XSD e provas aplicáveis, não por ausência geral de publicação de alíquotas.
- **A15/monofásico e ZFM/ALC:** CBS ad rem possui portarias específicas; IBS, exceções/cronograma e unidade têm regras distintas. Cadastro SUFRAMA ativo não substitui prova de projeto/operação quando exigida. Não foi habilitado XML.
- O registro V3 a seguir é histórico. A [matriz normativa](rtc/MATRIZ_NORMATIVA_RTC_2026-12-19.md) contém as fontes atuais, sem alterar autorização fiscal.

## Parte 3 · O que a engenharia segue fazendo sem depender destas respostas

- C3 e C5 foram concluídos na fase 2 (IA e ERP sem decidir tributo da reforma; linha do tempo da reforma por empresa na Central de Economia).
- Atualização de 19/12/2026: a V3 de 18/12 construiu a parte interna de A8, A9 e A15 (ver o relatório principal). A8 passou a demonstrado com ressalva; A9 e A15 passaram a bloqueio. Os dados oficiais abaixo continuam faltando e a engenharia não pode preenchê-los por inferência:
  - **A8:** a lista de NCM de cada anexo da LC 214 (cesta básica e reduções de 30% e 60%), em fonte oficial com hash.
  - **A9:** cCredPres verificada; faltam a comprovação governada e a integração das regras de cálculo dos créditos presumidos (arts. 168 a 171).
  - **A15:** complementar fontes técnicas do IS, versionar regras e alíquotas por regime/vigência e comprovar a elegibilidade das operações da ZFM/ALC.

O parecer continua **NO-GO interno** até a certificação efetiva.

## Reconciliacao V3 de Bloqueios Externos (2026-12-18)

| Item | Estado em 2026-12-18 | Evidencia / Motivo Tecnico |
| --- | --- | --- |
| Resolucao CGIBS n. 6/2026 | Baixado e verificado (SHA-256 real) | `9ed7032ef9c25bbee51bdb5e90f60e1ad01a2bf56cb41a28221c3db7f61d419a` (`2.896.452` bytes); aguarda homologacao para emissao |
| PL_010i_v1.02.zip (SVRS) | Baixado e verificado (SHA-256 real, XSDs compilados) | `47816c411efac8b585e98d2f7526e9ccf30c96aa4824599f3684270adaf5f25b` (`74.509` bytes, 29 entradas); migracao do snapshot embarcado aguarda homologacao SEFAZ |
| Tabela cCredPres NF-e | **Bloqueado externamente (fail-closed)** | Portal `nfe.fazenda.gov.br` retornou HTTP 503 em 2026-12-18 |
| IS / Monofasico / ZFM XML | **Bloqueado em fail-closed** | Regulamentacao de aliquotas IS (2027+) e grupos XSD `gIBSCBSMono`/ZFM pendentes de homologacao |
| Gates remotos (PostgreSQL RLS / Playwright E2E) | **Pendente no GitHub Actions** | Ambiente sandbox sem instancia PostgreSQL nem browser Playwright; testes unitarios/estaticos validados localmente |

### Revisão da candidata V3 (18/12/2026)

- **C2:** o ZIP oficial 010i verificado foi preservado junto ao manifesto na árvore
  de schemas e incluído no pacote Python. Compilação em CI sem troca do schema de
  emissão. PDF CGIBS verificado contra SHA-256 nos bytes do Drive; o PDF não é
  insumo executável nem se presume incorporado ao motor. A origem da tabela
  cCredPres respondeu HTTP 503; a consulta pública da SVRS não substitui o
  original versionado com hash. Não liberar apropriação ou transmissão real.
- **A8/A15:** um digest público prova consistência, não autenticidade. Tipos de
  cálculo internos não são autorização. Não expor seus construtores em DTO,
  Portal ou API, e não habilitar o novo recorte sem vínculo revisado ao perfil,
  NCM, CST, cClassTrib, operação, vigência e escopo fiscal. Não inferir SUFRAMA de
  dado do cliente. Mantidos os bloqueios de IS, monofásico e emissão ZFM/ALC.
- **A9:** candidato usa versões imutáveis do EconomyStore e não abre nova rota
  pública nem emite evento. Integração fiscal governada e prova da concorrência,
  RLS, recuperação e idempotência de ponta a ponta não são certificadas pela
  suíte unitária. Ausência do cCredPres não é substituída por fixtures.
