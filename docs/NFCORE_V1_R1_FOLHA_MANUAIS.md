# NFCore V1 — R1-FOLHA: manual operacional e manual de recuperação da folha

Data: 17/12/2026. Vale para a branch `feat/nfcore-payroll-completeness-v1`.
Nenhum passo aqui transmite evento real, movimenta dinheiro ou usa certificado real.

## Parte 1 — Manual operacional

### 1.1 Rotina mensal no Portal (contador/DP)

1. Conferir cadastros: trabalhador, vínculo (CLT, aprendiz, intermitente, estagiário,
   pró-labore, RPA) e rubricas com natureza eSocial revisada.
2. Lançar a folha da competência em **Folha mensal**: componentes, ponto (AFD ou marcações),
   benefícios e encargos revisados (CPP, RAT, FAP, terceiros).
3. Fechar a competência. O Portal recusa uma competência sem tabela oficial cadastrada com a
   mensagem de parâmetros indisponíveis. Isso não é erro do sistema: é a trava que impede
   calcular com tabela errada.
4. Lançar eventos: férias, 13º, afastamentos (doença e acidente), rescisões. Para aprendiz,
   rescisão só por término, pedido ou justa causa; outras hipóteses exigem revisão jurídica.
5. Rodar a auditoria de pré-fechamento (T31). Ela aconselha; o cálculo continua sendo do motor.
6. Gerar provisões, documentos de conferência (DCTFWeb, FGTS Digital, informe), contracheques,
   prévias eSocial e a simulação bancária. Nada disso é transmitido ou pago pelo NFCore nesta fase.
7. Para dezembro pago em janeiro, a data de pagamento do lote pode estar no mês seguinte.

### 1.2 Como saber qual tabela foi usada

- Competências de 2026 usam a versão certificada `nfcore.payroll/2026.1`.
- Qualquer outra competência grava no snapshot a versão (`BR-2025.01`, `BR-2025.05`, ...) e as
  fontes oficiais consultadas.

### 1.3 Atualização anual de parâmetros (antes de cada janeiro)

1. Esperar a publicação oficial: portaria interministerial do INSS (faixas e teto), tabela
   do IRRF da RFB e eventuais leis de redução.
2. Criar a nova versão em `src/kordena_fiscal/tax/payroll_parameters.py` (ex.: `BR-2027.01`),
   com `valid_from`, `valid_until`, faixas em centavos, alíquotas em pontos-base e **todas as
   fontes** (norma, URL, data da consulta). Versão oficial sem fonte é recusada.
3. Fechar a vigência anterior no dia anterior. O registro recusa lacuna ou sobreposição.
4. Escrever testes com valores calculados à mão a partir da tabela publicada (não com o motor).
5. Rodar ruff, mypy e a suíte; abrir PR. Até o merge, a competência nova continua bloqueada.
6. Mudança no meio do ano (como maio/2025): criar nova versão a partir da data da norma.

## Parte 2 — Manual de recuperação

| Situação | O que fazer |
|---|---|
| Fechamento recusado por parâmetros indisponíveis | Ver 1.3; não contornar com tabela sintética |
| Fechamento errado de uma competência | Reabrir pela revisão (insert-only, CAS); o histórico anterior permanece |
| Retroativo de CCT entre anos | Folha coletiva percorre os meses e usa a tabela de cada mês |
| Provisões com saldo inconsistente | Recalcular a cadeia a partir do primeiro janeiro do livro |
| Banco de horas dezembro→janeiro | O saldo de dezembro abre janeiro; lacuna de mês é recusada |
| Lote bancário recusado | Conferir data de pagamento (mesmo mês ou seguinte) e líquidos positivos |
| Banco de dados | Usar o procedimento de backup e restauração do R1 (PR #706), não um processo paralelo |

## Parte 3 — O que o NFCore ainda não faz na folha (V1)

Ver o registro de pendências em `NFCORE_V1_R1_FOLHA_BLOCO.md`. Itens `PENDENTE INTERNO`
(maternidade e outros afastamentos, intermitente, pensão alimentícia, consignado,
salário-família, contribuição assistencial, eventos TSVE, demais eventos eSocial, prévias por
categoria, contabilização da folha, auditoria previdenciária fora de 2026, terço do abono)
precisam ser feitos fora do sistema até serem construídos.
