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
| Férias | Individuais, coletivas, abono, dobra | CLT (T25) e aprendiz (007) | B | 007 |
| 13º | 1ª e 2ª parcela, média, prazos | prazos pelo ano do evento | B | 002, 003 |
| Rescisões | Dispensa, acordo, pedido, justa causa, término | CLT; aprendiz só término, pedido e justa causa | B / F | 007, 022 |
| Afastamentos | Doença e acidente | existentes | A | — |
| Afastamentos | Maternidade, paternidade, adoção, outros | ausentes | D | 012 |
| Intermitente | Convocação e eventos | ausente | D | 013 |
| Descontos | Pensão alimentícia, consignado, assistencial | ausentes | D | 014, 015, 017 |
| Benefícios | Salário-família | ausente | D | 016 |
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
| Contábil | Lançamentos da folha no exportador contábil | ausente | C | 023 |
| Fiscal | Auditoria previdenciária e recuperação | só 2026; identificado ≠ efetivado | C | 011 |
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
| Terço sobre o abono | não | não | sim | regra a revisar (R1-FOLHA-032) |
| 13º | sim (em separado) | sim | sim (exclusivo) | T25 |
| Aviso indenizado | não | sim | não | T25 |
| Afastamento: 15 dias do empregador | sim | sim | sim | acidente: FGTS do período todo |
| Pró-labore / RPA | 11% individual | não | sim | teto único entre vínculos |

A natureza eSocial de cada rubrica vem do cadastro T23 (campo `nature`) e é revisada pelo DP.

## 4. Matriz de eventos eSocial

| Evento | Situação | Classe |
|---|---|---|
| S-1000, S-1010, S-1020 | gerado com XSD | A |
| S-1200, S-1210, S-1299 | gerado com XSD (CLT) | A / C (021) |
| S-2200, S-2206, S-2230 (motivos 01 e 03), S-2299 | gerado com XSD | A |
| S-1005, S-1298, S-2190, S-2205, S-2210, S-2220, S-2231, S-2240, S-2298 | ausente | D (020) |
| S-2300, S-2306, S-2399 (TSVE) | ausente | D (018, 020) |
| S-3000 (exclusão) | ausente | D (020) |
| S-5001, S-5002, S-5003, S-5011, S-5013 (retorno) | leitura ausente | D (020) |
| Transmissão real | fora desta etapa | E (026) |

## 5. Cobertura por categoria

| Categoria | Mensal | Férias | 13º | Afastamento | Rescisão | eSocial |
|---|---|---|---|---|---|---|
| CLT | sim | sim | sim | doença/acidente | todas | sim |
| Aprendiz | sim | sim (novo) | sim (novo) | doença/acidente (novo) | término, pedido, justa causa (novo) | prévia não (021) |
| Intermitente | sim | não | não | não | não | não |
| Estagiário | cadastro | não | n/a | n/a | não | não |
| Pró-labore | sim | n/a | n/a | n/a | n/a | não |
| RPA | sim | n/a | n/a | n/a | n/a | não |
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
| XSD eSocial | testes T28/T30 na suíte |
| Frontend: `node --test` (32) e build do Portal | passou |
| ESLint, tsc, Playwright | não executados (pacotes npm não autorizados nesta máquina) |

## 7. Homologações externas (não bloqueiam o interno)

| Item | Quem homologa | Etapa |
|---|---|---|
| Transmissão eSocial e certificado | Governo federal (eSocial) | H02 |
| DCTFWeb, Reinf, FGTS Digital | RFB / Caixa | H03 |
| CNAB 240 e Pix Folha | banco | H04 |
| Piloto contábil | escritório parceiro | H05 |
| REP e AFD real | fabricante do REP | fora da Master |
| Tabelas 2027 | publicação oficial (RFB, MPS/MF) | antes da competência 01/2027 |
