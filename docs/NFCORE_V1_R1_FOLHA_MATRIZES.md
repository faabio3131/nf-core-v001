# NFCore V1 — R1-FOLHA: matrizes de completude, regras, eSocial, categorias, testes e homologações

Data: 17/12/2026. Branch `feat/nfcore-payroll-completeness-v1`. Classes A–F como em
`NFCORE_V1_R1_FOLHA_BLOCO.md`. Todos os testes usam dados sintéticos.

## 1. Matriz de completude por requisito da missão

| Área | Requisito | Situação | Classe | Pendência |
|---|---|---|---|---|
| Arquitetura | Parâmetros por vigência, versão, fonte oficial e rastreio | `tax/payroll_parameters.py`; snapshot fora de 2026 grava versão e fontes | B | 001 |
| Arquitetura | Reproduzir histórico e retroativo | 2025 jan–abr, 2025 mai–dez e 2026 com tabela própria; 2026 certificado idêntico | B | 001 |
| Arquitetura | Mudança no meio do ano | IRRF 2025 muda em maio (Lei 15.191) | B | 001 |
| Arquitetura | Fail-closed sem tabela | 2024 e 2027+ recusados (422/409) | B | 001, 010 |
| Arquitetura | Virada 2026→2027 | aritmética de meses, banco de horas, provisões, CCT, lote bancário testados com versão sintética isolada | B | 001–005, 008 |
| Cadastro | CLT, aprendiz, intermitente, estagiário, pró-labore, RPA | cadastro T23 cobre os seis | A | — |
| Cadastro | Doméstico | inexistente | F | 019 |
| Motor mensal | Salário, horas, extras, noturno, DSR, comissão, insalubridade/periculosidade, VT/VR/VA, múltiplos vínculos, teto único | T24 | A | — |
| Dinheiro | Centavos inteiros e arredondamento meio-para-cima | T24 | A | — |
| Férias | Individuais, coletivas, abono, dobra | CLT (T25) e aprendiz (007); dobra e terço da dobra no IRRF (047); recibos antigos com a dobra fora do IRRF bloqueiam o fechamento automático (051) | B | 007, 047, 051 |
| 13º | 1ª e 2ª parcela, média, prazos | prazos pelo ano do evento | B | 002, 003 |
| Rescisões | Dispensa, acordo, pedido, justa causa, término | CLT; aprendiz só término, pedido e justa causa | B / F | 007, 022 |
| Afastamentos | Doença e acidente | existentes | A | — |
| Afastamentos | Maternidade (120/180), aborto não criminoso, paternidade (5/20 até 2026; 10/25 em 2027; 15/30 em 2028), não remunerada | `Absence` (novo) | B | 012 |
| Afastamentos | Licença-adotante | `Absence` kind `adoption`: pago pela Previdência, FGTS, Empresa Cidadã, S-2230 motivo 20 | B | 033 |
| Afastamentos | Paternidade do empregado de MEI e equiparação à maternidade (2027) | `paternity_inss` e `paternity_equivalent`; 2029, reembolso, 49, 50 e avulso abertos | B / C | 048 |
| Rescisões | Reintegração do mesmo vínculo | `Reintegration` no T25, S-2298 conferido; verbas, competências passadas e 13º ou rescisão no ano bloqueados | B / C | 043, 050 |
| Intermitente | Convocação (parcelas do §6º) e férias de um mês (§9º) | `Convocation`, `Rest` (novos) | B | 013 |
| Intermitente | Rescisão pela média (art. 37) | motor com política governada (média e duração do aviso), recusada sem política revisada; S-2299 do intermitente construído (nona rodada) | C | 034, 049 |
| Descontos | Pensão alimentícia, consignado, assistencial | `tax/worker_deductions.py` (novo) | B | 014, 015, 017 |
| Benefícios | Salário-família | cota e limite por vigência, compensa CPP | B | 016 |
| Benefícios | CCT, dissídio retroativo, pisos | T26, agora entre anos | B | 004 |
| Ponto | AFD, banco de horas, apuração | T30; sem certificação de REP | A / E | 029 |
| eSocial | 10 eventos existentes com XSD | T28/T30 | A | — |
| eSocial | Demais eventos e totalizadores | ausentes | D | 020 |
| eSocial | Prévias por categoria | só CLT | C | 021 |
| eSocial | Transmissão real | não autorizada nesta etapa | E | 026 |
| Bancário | CNAB 240 e Pix Folha simulados | T30; datas entre anos | B | 008 |
| Bancário | Remessa real | homologação bancária | E | 028 |
| Obrigações | DCTFWeb, FGTS Digital, informe | conferência gerada; informe por ano | B / E | 006, 027 |
| Contábil | Provisões e DRE por centro | T27; FGTS do aprendiz | B | 005, 009 |
| Contábil | Lançamentos da folha no exportador contábil | `tax/payroll_accounting.py` (novo) | B | 023 |
| Fiscal | Auditoria previdenciária e recuperação | 2025 e 2026; identificado ≠ efetivado | B | 011 |
| Core Cognitivo | IA não substitui o motor | T31 só aconselha sobre snapshot revisado | A | — |
| Portal | Jornadas sem JSON/terminal | T33; navegador não rodado aqui | A / — | 030 |
| Segurança | Escopo por tenant, RLS, sem dado pessoal em log | T23–T33 e novos testes | A | — |

## 2. Inventário de regras e vigências

| Versão | Vigência | INSS (faixas e teto) | IRRF | Redução | Fontes |
|---|---|---|---|---|---|
| BR-2025.01 | 01/01/2025–30/04/2025 | 1.518,00 7,5%; 2.793,88 9%; 4.190,83 12%; 8.157,41 14% | Lei 14.848/2024; simplificado 564,80 | — | RFB tabelas 2025; INSS (Portaria Interministerial MPS/MF 6/2025) |
| BR-2025.05 | 01/05/2025–31/12/2025 | igual a 2025.01 | Lei 15.191/2025 (isenção 2.428,80); simplificado 607,20 | — | RFB tabelas 2025 |
| BR-2026.01 | 01/01/2026–31/12/2026 | 1.621,00 7,5%; 2.902,84 9%; 4.354,27 12%; 8.475,55 14% | tabela 2026; simplificado 607,20 | Lei 15.270/2025: integral até 5.000,00; decrescente até 7.350,00 | RFB tabelas 2026; Portaria Interministerial MPS/MF 13/2026; Lei 15.270 |
| 2027 | — | não publicada | não publicada | — | bloqueado (R1-FOLHA-010) |

Valores comuns a todas as versões: FGTS 8% (aprendiz 2%, Lei 8.036 art. 15 §7º);
contribuição individual 11% (Lei 8.212); IRRF mínimo de retenção R$ 10,00; dedução por
dependente 189,59. A planilha de cálculo de cada competência fora de 2026 grava versão e fontes.

## 3. Rubricas e incidências

| Componente | INSS | FGTS | IRRF | Observação |
|---|---|---|---|---|
| Salário fixo, horas, DSR | sim | sim | sim | T24 |
| Horas extras e adicional noturno | sim | sim | sim | percentuais revisados pelo DP |
| Insalubridade/periculosidade | sim | sim | sim | base revisada |
| Comissão e adicionais | sim | sim | sim | — |
| VT, VR, VA (desconto) | não | não | não | descontos do empregado revisados |
| Férias + 1/3 | sim | sim | sim (em separado) | T25 |
| Abono pecuniário | não | não | não | T25 |
| Terço sobre o abono | não | não | sim | SC Cosit 209/2021 (vinculante): tributado no IRRF (R1-FOLHA-032 resolvida) |
| 13º | sim (em separado) | sim | sim (exclusivo) | T25 |
| Aviso indenizado | não | sim | não | T25 |
| Afastamento: 15 dias do empregador | sim | sim | sim | acidente: FGTS do período todo |
| Pró-labore / RPA | 11% individual | não | sim | teto único entre vínculos |

| Férias em dobro e terço da dobra (no curso do contrato) | sim | sim | sim | SD Cosit 1/2009 (047, oitava rodada) |
| Salário-maternidade da adoção pago pela Previdência | não (empresa) | sim | não | natureza 9930, 033 |

A natureza eSocial de cada rubrica vem do cadastro T23 (campo `nature`) e é revisada pelo DP.

## 3.2 Incidências governadas por natureza (oitava rodada)

`tax/rubric_incidences.py` confere a prévia do S-1010: uma rubrica com uma destas naturezas e
incidência diferente é recusada (`ESOCIAL_RUBRIC_INCIDENCE`). Naturezas fora da lista seguem a
revisão do DP.

| Natureza | Rubrica | Desde | codIncCP | codIncIRRF | codIncFGTS |
|---|---|---|---|---|---|
| 4050 | Salário-maternidade pago pelo empregador | — | 21 | 11 | 11 |
| 4051 | Salário-maternidade, 13º, pago pelo empregador | — | 22 | 12 | 12 |
| 4052 | Salário-paternidade pago pelo empregador | 01/12/2026 | 23 | 11 | 11 |
| 4053 | Salário-paternidade, 13º, pago pelo empregador | 01/12/2026 | 24 | 12 | 12 |
| 9928 | Salário-paternidade pago pela Previdência | 01/12/2026 | 27 | 9 | 11 |
| 9929 | Salário-paternidade, 13º, pago pela Previdência | 01/12/2026 | 28 | 9 | 12 |
| 9930 | Salário-maternidade pago pela Previdência | — | 25 | 9 | 11 |
| 9931 | Salário-maternidade, 13º, pago pela Previdência | — | 26 | 9 | 12 |
| 1024 | Férias, dobro na vigência do contrato | — | 00 | 13 | 00 |

Naturezas e vigências: Tabela 03 das Tabelas S-1.3 consolidadas até a NT 08/2026. Códigos de
incidência: enumerados no XSD S-1.3; combinações de 9930 e 9931 conferidas na nona rodada no
MOS S-1.3 consolidado até a NO 13/2026 (cópia do proprietário, SHA-256 24cb3d82...7a0f), S-1010
itens 7.1 e 7.2. O quadro do item 7.2 trata da remuneração mensal; o codIncFGTS 12 do 13º segue
o XSD. A prorrogação da Empresa Cidadã da maternidade e da adoção (motivo 18) tem 15, 11 e 11
no mesmo quadro e aparece no recibo; não há natureza própria na Tabela 03, então a rubrica
segue revisada pelo DP.

## 3.1 Regras novas desta rodada (fonte oficial lida)

| Regra | Fundamento | Fonte oficial | Cálculo e arredondamento | Testes |
|---|---|---|---|---|
| Pensão alimentícia | decisão judicial revisada pelo DP; Lei 9.250 art. 4º, II (dedução no IRRF) | planalto.gov.br | percentual sobre bruto ou líquido (ponto fixo), centavo meio-para-cima | test_r1_folha_deductions |
| Consignado e cartão | Lei 10.820/2003 art. 1º §1º (35% + 5%, teto 40%) | planalto.gov.br | margem sobre remuneração disponível; corte por ordem de contrato | test_r1_folha_deductions |
| Salário-família | Lei 8.213 arts. 65–70; Portaria Interministerial MPS/MF 6/2025; reajuste 2026 | gov.br (Previdência); agenciagov.ebc.com.br (2026) | cota por filho, proporcional aos dias ativos, compensa CPP | test_r1_folha_deductions |
| Contribuição assistencial | STF Tema 935, com autorização e direito de oposição | stf.jus.br | valor fixo ou percentual com autorização registrada | test_r1_folha_deductions |
| Maternidade e aborto não criminoso | CLT arts. 392 e 395; Lei 8.213 arts. 71–72 §1º; STF Tema 72 (sem CPP); Decreto 99.684 art. 28, IV (FGTS) | planalto.gov.br; stf.jus.br | base/30 × dias; compensável; prorrogação Empresa Cidadã não compensável | test_r1_folha_absences |
| Paternidade até 31/12/2026 | ADCT art. 10 §1º; Lei 11.770 (Empresa Cidadã) | planalto.gov.br | 5 dias (+15) pagos pelo empregador | test_r1_folha_absences |
| Paternidade a partir de 01/01/2027 | Lei 15.371/2026 arts. 8º, 10, 11 e 14 (DOU 01/04/2026) | camara.leg.br (publicação original) | 10 dias em 2027, 15 em 2028 (+15 da Empresa Cidadã); salário-paternidade pago pela empresa e reembolsado; 2029 recusado (048) | test_r1_folha_paternity_2027 |
| Convocação do intermitente | CLT art. 452-A §§6º–8º; Portaria MTP 671/2021 arts. 32 e 38 | camara.leg.br (Lei 13.467); gov.br (Portaria) | férias e 13º 1/12 do período, terço sobre as férias; método validado pelo DP | test_r1_folha_intermittent |
| Férias do intermitente | CLT art. 452-A §9º; art. 134 §1º; Portaria MTP 671/2021 art. 31 | camara.leg.br; gov.br | um mês após 12 meses, até 3 períodos (14 + 5 + 5 mínimo), sem pagamento | test_r1_folha_intermittent |
| Recesso de estágio | Lei 11.788/2008 art. 13 | planalto.gov.br | 30 dias após um ano; antes, 2,5 dias por mês completo (método validado pelo DP) | test_r1_folha_internship |
| Lançamentos contábeis da folha | partidas dobradas por grupo, validadas pelo exportador ERP-16 | — (regra interna) | grupos FOLHA, SALFAM, ENCARGOS, FGTS balanceados ao centavo | test_r1_folha_accounting |
| SELIC na auditoria previdenciária | tabelas Sicalc nov e dez/2026 já fixadas (T17/T19/T32) | sefaz.mt.gov.br (cópia do relatório RFB) | soma simples das taxas mensais + 1% no mês final | test_r1_folha_recovery_years |

## 4. Matriz de eventos eSocial

| Evento | Situação | Classe |
|---|---|---|
| S-1000, S-1010, S-1020 | gerado com XSD | A |
| S-1200, S-1210, S-1299 | gerado com XSD: categorias 101, 103, 111 (com `infoInterm`) e 901; `grauExp` (Tabela 02, enumerada no XSD) | A / B (021) |
| S-2200, S-2206, S-2230 (motivos 01 e 03), S-2299 | gerado com XSD; o S-2299 do celetista informa {pensAlim} declarado pelo revisor (052, nona rodada) | A |
| S-1005, S-1298, S-2190, S-2205, S-2300, S-2399 | gerado com XSD (terceira rodada) | B (020) |
| S-2231 (empresa continua pagando), S-2298, S-2306 | gerado com XSD (quarta rodada) | B (036) |
| S-2231 em que o cessionário paga (respRemun N) | gerado só com o recibo da cessão no T25; a folha mensal não paga os dias cedidos | corrigido (042) |
| S-2210 (CAT inicial), S-2220, S-2240 (SST) | gerado com XSD (quarta rodada); códigos das Tabelas 13–17, 24, 27 e CID informados pelo profissional | B (037) |
| S-2210 de reabertura ou óbito (tpCat 2/3) | exige o recibo da CAT original | E (039) |
| S-5001, S-5002, S-5003, S-5011, S-5013 (retorno) | leitura, validação no XSD e conciliação com a folha fechada (quarta rodada) | B (038) |
| Eventos do vínculo depois da reintegração | aceitos depois do evento de reintegração no T25; S-2298 só quando bate com a reintegração registrada; verbas e competências passadas fora (050) | corrigido (043) |
| S-2299 do intermitente | gerado com XSD (nona rodada): recibo da rescisão pela média, Tabela 19 vigente, {infoInterm}/{dia} pelas convocações do mês; recusado até a política da 034 | construído (049) |
| S-3000 (exclusão) | exige número do recibo do governo | E (039) |
| S-2230 motivos 17, 18, 19 e 21 (maternidade, prorrogação, aborto não criminoso, não remunerada) | gerado com XSD, Tabela 18 oficial por vigência (sexta rodada) | corrigido (040) |
| S-2230 licença-paternidade | Tabela 18 códigos 46 e 47 a partir de 2027 (046); 48 (pago pela Previdência), 51 e 52 (equiparação) na oitava rodada; 49 e 50 não produzidos (048) | construído (046, 048) |
| S-2230 licença-adotante | Tabela 18 motivo 20 (descrição por vigência, a de 01/01/2027 incluída) e 18 na prorrogação | corrigido (033) |
| S-1200 de pró-labore (722, 723) e RPA (701) | gerado com XSD, Tabelas 01 e 03 oficiais; S-5001/S-5002 conciliados (sexta rodada) | corrigido (041) |
| Transmissão real | fora desta etapa | E (026) |

## 5. Cobertura por categoria

| Categoria | Mensal | Férias | 13º | Afastamento | Rescisão | eSocial |
|---|---|---|---|---|---|---|
| CLT | sim | sim | sim | doença, acidente, maternidade, paternidade, não remunerada (novo) | todas | sim (S-2230 da paternidade a partir de 2027, códigos 46, 47, 48, 51 e 52; 49 e 50 bloqueados, 048; adoção, motivo 20) |
| Aprendiz | sim | sim (novo) | sim (novo) | doença/acidente (novo) | término, pedido, justa causa (novo) | prévia não (021) |
| Intermitente | sim | sim, um mês sem pagamento (novo) | na convocação (novo) | não | construída e bloqueada até a política revisada (034) | S-1200 (021); S-2299 (049) |
| Estagiário | sim | recesso (novo) | n/a | n/a | não | S-2300, S-2306, S-2399 e S-1200 (020, 021, 036) |
| Pró-labore | sim | n/a | n/a | n/a | n/a | S-1200 722/723 e conciliação (041) |
| RPA | sim | n/a | n/a | n/a | n/a | S-1200 701 e conciliação (041) |
| Doméstico | não | não | não | não | não | não |

## 6. Matriz de testes

| Verificação | Resultado |
|---|---|
| T23–T33 antes das mudanças | 296 passaram |
| T23–T33 + testes R1-FOLHA | ver relatório final (seção 6) |
| Volume 1, 10, 100, 500 empregados (valores independentes) | passou |
| Multiempresa / isolamento por tenant | testes T24/T26 existentes, passaram |
| Ano bissexto (versão sintética 2028 isolada) | passou |
| Virada de ano 2026→2027 (sintética) e 2025→2026 (oficial) | passou |
| Ruff | passou |
| Mypy (`--no-incremental`) | passou |
| PostgreSQL real isolado (16, porta local) | usado nos testes de Portal |
| XSD eSocial | terceira rodada: pacote oficial S-1.3 de 14/12/2026 fornecido pelo proprietário, SHA-256 conferido; validação contra o XSD executada localmente (`NFCORE_REQUIRE_T33_XSD=1`), `check_t28_esocial_official.py` 10/10; sexta rodada 22/22 (045) |
| Oitava rodada: `test_r1_folha_closure_033_048.py` (43) e T23–T29 + R1-FOLHA com XSD e PostgreSQL (485) | passaram |
| Frontend: `node --test` (32) e build do Portal | passou |
| ESLint e tsc | passaram (pacotes npm instalados com autorização) |
| Playwright | não executado: o download do navegador é bloqueado nesta máquina |

## 7. Homologações externas (não bloqueiam o interno)

| Item | Quem homologa | Etapa |
|---|---|---|
| Transmissão eSocial e certificado | Governo federal (eSocial) | H02 |
| DCTFWeb, Reinf, FGTS Digital | RFB / Caixa | H03 |
| CNAB 240 e Pix Folha | banco | H04 |
| Piloto contábil | escritório parceiro | H05 |
| REP e AFD real | fabricante do REP | fora da Master |
| Tabelas 2027 | publicação oficial (RFB, MPS/MF) | antes da competência 01/2027 |
