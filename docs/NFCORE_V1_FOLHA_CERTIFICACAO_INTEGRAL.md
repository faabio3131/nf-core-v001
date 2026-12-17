# NFCore V1 — Folha de Pagamento e DP: relatório de certificação integral (T23–T33)

Data: 17/12/2026 · Branch: `feat/nfcore-payroll-completeness-v1` · Base: `main` 10330c5
Referência: Master v4.2 de 17/12/2026 · Bloco: R1-FOLHA (`NFCORE_V1_R1_FOLHA_BLOCO.md`)
Escopo: auditoria e construção interna. Sem merge, deploy, produção, transmissão real,
movimentação financeira real, certificado real ou dado pessoal real.

## Parecer

**NO-GO INTERNO.** Terceira rodada (17/12/2026), com o pacote oficial eSocial S-1.3 de
14/12/2026 enviado pelo proprietário (52 XSD, SHA-256 igual ao fixado no repositório, conferido
pela verificação de integridade existente, que não mudou). Com o XSD na máquina foram construídas
as prévias S-1005, S-1298, S-2190, S-2205, S-2300 e S-2399 (020) e o S-1200 de aprendiz,
intermitente e estagiário (021), todas validadas contra o XSD oficial. A validação revelou e
corrigiu uma falha no S-1200 já existente: faltava o grau de exposição (`infoAgNocivo`), que o
XSD exige para empregados. A rodada também achou e corrigiu um defeito da segunda rodada: as
provisões (T27) davam erro quando havia licença-maternidade, convocação do intermitente ou
recesso de estágio (035).

Restam 3 pendências internas (036 cessão, reintegração e alteração de estágio; 037 eventos de
SST; 038 leitura dos totalizadores S-5001 a S-5013). Pela regra da missão não cabe GO INTERNO
com engenharia essencial pendente. Cinco regras ficam bloqueadas por incerteza normativa ou por
falta da tabela oficial (032, 033, 034, 040, 041).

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

41 registradas individualmente (R1-FOLHA-001 a 041), ver o bloco. Por classe:
B 11 · C 8 · D 11 · E 8 · F 2 · teste não executado 1. 033 e 034 surgiram na segunda rodada,
ao separar do 012 e do 013 as regras sem fonte oficial suficiente; 035 a 041 na terceira, ao
separar do 020 e do 021 o que não foi construído e ao achar o defeito das provisões. (Classe A = o que já estava certificado e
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

## 7. Testes executados

| Verificação | Passou | Falhou | Pulado | Não executado |
|---|---|---|---|---|
| T23–T33 + R1-FOLHA (segunda rodada) | 404 | 0 | 0 | — |
| eSocial e R1-FOLHA novos com o XSD oficial (terceira rodada) | 71 | 0 | 0 | — |
| Suíte completa do repositório (terceira rodada, com o XSD oficial) | 9.525 | 0 | 4 | — |
| Suíte completa do repositório (primeira rodada) | 9.404 | 1 | 4 | — |
| Suíte completa do repositório (segunda rodada, DSN TCP) | 9.499 | 0 | 4 | — |
| Os 13 itens que dependiam de PostgreSQL por TCP, reexecutados com DSN 127.0.0.1 | 29 (arquivos inteiros) | 0 | 0 | — |
| Ruff (`ruff check .`) | ok | — | — | — |
| Mypy (587 arquivos de `src`) | ok | — | — | — |
| Frontend `node --test` | 32 | 0 | 0 | — |
| Build do Portal | ok | — | — | — |
| ESLint e tsc | ok | — | — | — |
| Validação XSD eSocial (ramo com o arquivo oficial) | sim, terceira rodada | 0 | — | — |
| Playwright | — | — | — | sim (030) |

A falha e os 12 erros da suíte completa vieram do DSN por socket (`host=/tmp`), que alguns
testes de runtime recusam por desenho; com DSN TCP local todos passaram. Os 4 pulados:
2 exigem `opentelemetry.sdk` (não listado na instalação feita), 1 exige composição de produção
e 1 exige a base V0073. Nenhum teste foi desativado.

Volume: 1, 10, 100 e 500 empregados com totais calculados à mão (menos de 1 s para 500).
Multiempresa e isolamento por tenant: testes T24/T26/T33 verdes. Bissexto: 2028 sintético.
Virada de ano: 2025→2026 oficial e 2026→2027 sintético isolado. XSD eSocial: na terceira rodada
o pacote oficial ficou fora do repositório e foi informado em `NFCORE_ESOCIAL_SCHEMA_ARCHIVE`;
o ramo de validação rodou (assinatura com A1 sintético e validação contra o XSD), com
`NFCORE_REQUIRE_T33_XSD=1`. O script `check_t28_esocial_official.py` passou 10/10.

## 8. Jornadas do Portal

Pela API do Portal com PostgreSQL real isolado: fechamento de 12/2025 (versão BR-2025.05),
01/2026 (2026.1 certificado), recusa de 2027, e a jornada T33 completa. A jornada no navegador
(Playwright) não rodou nesta máquina (030): os pacotes do Portal foram instalados com sua
autorização, mas o download do navegador foi recusado pela rede. Os eventos novos (afastamentos,
convocação e férias do intermitente, recesso) entram pelo lote de eventos em JSON revisado,
o mesmo caminho dos eventos certificados; o teste do intermitente emite o recibo pela API do
Portal. A contabilização da folha ainda não tem tela própria. Terceira rodada: cada evento
eSocial novo tem formulário na tela eSocial do Portal, ligado às revisões do cadastro.

## 9. Cobertura por categoria

CLT completa no cálculo e no eSocial construído; aprendiz completo exceto rescisão
antecipada/acordo (022); intermitente com convocação, férias e S-1200 com os dias trabalhados,
rescisão pela média bloqueada (034); estagiário com bolsa, recesso, S-2300, S-1200 e S-2399
(alteração S-2306 pendente, 036); pró-labore e RPA no cálculo mensal, S-1200 bloqueado pela
Tabela 01 (041); doméstico inexistente (019, decisão sua).

## 10. Pendências internas remanescentes (3) e bloqueios normativos (5)

Pendentes internos: 036 S-2231, S-2298 e S-2306 (o NFCore não tem cadastro de cessão,
reintegração nem alteração de estágio) · 037 SST S-2210, S-2220 e S-2240 (sem domínio de SST)
· 038 leitura e conciliação dos totalizadores S-5001, S-5002, S-5003, S-5011 e S-5013.

Bloqueados: 032 IRRF sobre o terço do abono · 033 licença-adotante (quem paga e FGTS) · 034
rescisão do intermitente (quais meses entram na média) · 040 códigos da Tabela 18 para o S-2230
das licenças novas · 041 categorias 7XX (pró-labore e RPA) da Tabela 01.

## 11. Homologações externas (8)

010 tabelas 2027 (publicação oficial) · 024 FGTS rescisório (extrato oficial) · 025 benefício
do INSS · 026 eSocial real · 027 DCTFWeb/FGTS Digital · 028 banco · 029 REP/AFD · 039 S-3000,
que exige o número do recibo do governo.

## 12. Riscos

- Até cadastrar BR-2027.01, toda competência de 2027 é recusada (por desenho). A tabela deve
  entrar antes do fechamento de janeiro/2027.
- Eventos eSocial ainda ausentes (036–038, 040, 041) precisam ser feitos fora do sistema.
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
`test_r1_folha_provision_events.py`, e ajustes em 5 testes eSocial existentes.

## 15. Situação na Master v4.2

Bloco I 51/51 preservado; R1 11/11 construído e não ativado, intocado; R1-FOLHA inserido entre R1
e R2, em execução com 3 pendências internas (eSocial) e 5 bloqueios. Master e Ledger não foram editados nesta branch
para não conflitar com #705/#706; o texto pronto está no checkpoint. Planilha nova com a aba
`R1_FOLHA_Pendencias`, próxima tarefa pela sequência real e sete indicadores separados.

## 16. Respostas

1. **A engenharia interna da folha está completa para a V1?** Não. Faltam 3 itens internos do
   eSocial (036, 037, 038) e 5 regras aguardam validação ou tabela oficial.
2. **O contador opera tudo pelo Portal sem programação?** O cálculo e os eventos eSocial
   construídos, sim. Os eventos ainda ausentes e a contabilização (sem tela) exigem trabalho
   fora do Portal.
3. **O motor está preparado para novos exercícios sem reescrita?** Sim. Novo exercício é uma nova
   versão de parâmetros com fonte oficial e testes; nenhum módulo precisa mudar.
4. **O que ainda exige construção?** Os 3 itens da seção 10, e as 5 regras bloqueadas depois de
   validadas.
5. **O que depende só de homologação externa?** Os 8 itens da seção 11.
6. **Alguma limitação impede substituir um sistema profissional?** Sim, hoje: SST, cessão,
   reintegração e a conciliação dos totalizadores ainda faltam, e escritórios com essas rotinas
   não conseguem substituir o sistema atual até que sejam construídas.

Veredito: **NO-GO INTERNO**.
