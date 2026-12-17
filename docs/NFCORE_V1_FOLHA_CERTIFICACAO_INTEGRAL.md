# NFCore V1 — Folha de Pagamento e DP: relatório de certificação integral (T23–T33)

Data: 17/12/2026 · Branch: `feat/nfcore-payroll-completeness-v1` · Base: `main` 10330c5
Referência: Master v4.2 de 17/12/2026 · Bloco: R1-FOLHA (`NFCORE_V1_R1_FOLHA_BLOCO.md`)
Escopo: auditoria e construção interna. Sem merge, deploy, produção, transmissão real,
movimentação financeira real, certificado real ou dado pessoal real.

## Parecer

**NO-GO INTERNO.** A folha calcula corretamente o que já cobre e agora atravessa exercícios
sem reescrita, mas faltam rotinas essenciais do DP (licença-maternidade e demais afastamentos,
pensão alimentícia, consignado, intermitente, eventos eSocial além dos 10 existentes). Pela
regra da missão, não cabe GO INTERNO com engenharia essencial pendente.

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

32 registradas individualmente (R1-FOLHA-001 a 032), ver o bloco. Por classe:
B 10 · C 3 · D 8 · E 7 · F 2 · teste não executado 1. (Classe A = o que já estava certificado e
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
| 031 | Painel da planilha segue a sequência real | planilha nova |

O snapshot certificado de 2026 (`nfcore.payroll/2026.1`) continua idêntico byte a byte.

## 5. Novas funcionalidades

- `tax/payroll_parameters.py`: versões BR-2025.01, BR-2025.05 e BR-2026.01 com vigência, fonte
  oficial e data de consulta; validação de lacuna/sobreposição; fail-closed; versões sintéticas
  só dentro de teste.
- Snapshot fora de 2026 grava a versão da tabela e as fontes.
- Eventos do aprendiz; virada de ano em toda a cadeia da folha.

## 6. Regras normativas verificadas

INSS 2025 e 2026 (faixas, teto, truncamento por faixa); IRRF Lei 14.848 (jan–abr/2025),
Lei 15.191 (mai–dez/2025), tabela 2026 e redução da Lei 15.270; FGTS 8% e 2% do aprendiz
(Lei 8.036); contribuição individual 11% (Lei 8.212). Incidência de IRRF no terço do abono
pecuniário ficou para revisão normativa (032): as normas da RFB divergem e a regra é certificada.

## 7. Testes executados

| Verificação | Passou | Falhou | Pulado | Não executado |
|---|---|---|---|---|
| T23–T33 + R1-FOLHA + motor host-neutro | 367 | 0 | 0 | — |
| Suíte completa do repositório | 9.404 | 1 | 4 | — |
| Os 13 itens que dependiam de PostgreSQL por TCP, reexecutados com DSN 127.0.0.1 | 29 (arquivos inteiros) | 0 | 0 | — |
| Ruff (`ruff check .`) | ok | — | — | — |
| Mypy (`--no-incremental`, 586 arquivos) | ok | — | — | — |
| Frontend `node --test` | 32 | 0 | 0 | — |
| Build do Portal | ok | — | — | — |
| ESLint, tsc, Playwright | — | — | — | sim (030) |

A falha e os 12 erros da suíte completa vieram do DSN por socket (`host=/tmp`), que alguns
testes de runtime recusam por desenho; com DSN TCP local todos passaram. Os 4 pulados:
2 exigem `opentelemetry.sdk` (não listado na instalação feita), 1 exige composição de produção
e 1 exige a base V0073. Nenhum teste foi desativado.

Volume: 1, 10, 100 e 500 empregados com totais calculados à mão (menos de 1 s para 500).
Multiempresa e isolamento por tenant: testes T24/T26/T33 verdes. Bissexto: 2028 sintético.
Virada de ano: 2025→2026 oficial e 2026→2027 sintético isolado. XSD eSocial: na suíte.

## 8. Jornadas do Portal

Pela API do Portal com PostgreSQL real isolado: fechamento de 12/2025 (versão BR-2025.05),
01/2026 (2026.1 certificado), recusa de 2027, e a jornada T33 completa. A jornada no navegador
(Playwright) não rodou nesta máquina (030). Passos que dependem de maternidade, pensão,
consignado e intermitente não existem no Portal.

## 9. Cobertura por categoria

CLT completa no que existe; aprendiz completo exceto rescisão antecipada/acordo (022) e prévia
eSocial (021); intermitente, estagiário, pró-labore e RPA só no cálculo mensal (013, 018);
doméstico inexistente (019).

## 10. Pendências internas remanescentes (12)

011 auditoria previdenciária fora de 2026 · 012 maternidade e afastamentos · 013 intermitente ·
014 pensão alimentícia · 015 consignado · 016 salário-família · 017 contribuição assistencial ·
018 eventos TSVE · 020 eventos eSocial e totalizadores · 021 prévias eSocial por categoria ·
023 contabilização da folha · 032 terço do abono.

## 11. Homologações externas (7)

010 tabelas 2027 (publicação oficial) · 024 FGTS rescisório (extrato oficial) · 025 benefício
do INSS · 026 eSocial real · 027 DCTFWeb/FGTS Digital · 028 banco · 029 REP/AFD.

## 12. Riscos

- Até cadastrar BR-2027.01, toda competência de 2027 é recusada (por desenho). A tabela deve
  entrar antes do fechamento de janeiro/2027.
- Escritório que dependa de maternidade, pensão ou intermitente não consegue operar só pelo
  Portal.
- Branch sem CI até a PR ser aberta.

## 13. Branch e SHA

`feat/nfcore-payroll-completeness-v1`, SHA do último commit no relatório da tarefa.

## 14. Arquivos alterados

Código: `tax/payroll_parameters.py` (novo), `tax/monthly_payroll.py`, `tax/payroll_events.py`,
`tax/payroll_provisions.py`, `application/monthly_payroll.py`, `application/payroll_events.py`,
`application/collective_payroll.py`, `application/payroll_provisions.py`,
`application/payroll_obligations.py`, `application/esocial_reviewed.py`,
`application/payroll_batches.py`. Testes: `tests/test_r1_folha_parameters.py`,
`tests/test_r1_folha_volume.py`. Docs: `NFCORE_V1_R1_FOLHA_BLOCO.md`,
`NFCORE_V1_R1_FOLHA_MATRIZES.md`, `NFCORE_V1_R1_FOLHA_MANUAIS.md`, este relatório e
`checkpoints/NFV1_R1_FOLHA_CHECKPOINT_2026-12-17.md`.

## 15. Situação na Master v4.2

Bloco I 51/51 preservado; R1 11/11 construído e não ativado, intocado; R1-FOLHA inserido entre R1
e R2, em execução com 12 pendências internas. Master e Ledger não foram editados nesta branch
para não conflitar com #705/#706; o texto pronto está no checkpoint. Planilha nova com a aba
`R1_FOLHA_Pendencias`, próxima tarefa pela sequência real e sete indicadores separados.

## 16. Respostas

1. **A engenharia interna da folha está completa para a V1?** Não. Faltam 12 itens internos.
2. **O contador opera tudo pelo Portal sem programação?** O que existe, sim. As rotinas ausentes
   (maternidade, pensão, consignado, intermitente) ainda exigem trabalho fora do sistema.
3. **O motor está preparado para novos exercícios sem reescrita?** Sim. Novo exercício é uma nova
   versão de parâmetros com fonte oficial e testes; nenhum módulo precisa mudar.
4. **O que ainda exige construção?** Os 12 itens da seção 10.
5. **O que depende só de homologação externa?** Os 7 itens da seção 11.
6. **Alguma limitação impede substituir um sistema profissional?** Sim, hoje: maternidade,
   pensão alimentícia e os eventos eSocial ausentes impedem a substituição para a maioria dos
   escritórios até serem construídos.

Veredito: **NO-GO INTERNO**.
