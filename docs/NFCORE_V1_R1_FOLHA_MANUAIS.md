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
4. Lançar eventos: férias, 13º, afastamentos (doença, acidente, maternidade, paternidade e
   licença não remunerada), rescisões. Para aprendiz, rescisão só por término, pedido ou justa
   causa; outras hipóteses exigem revisão jurídica.
   - Intermitente: cada convocação vira um evento `convocation` (até 30 dias), que paga
     remuneração, DSR, adicionais e as parcelas de férias + 1/3 e 13º proporcionais. As férias
     do intermitente (`intermittent_vacation`) só registram o descanso: a remuneração já foi
     paga em cada convocação. Parcelamento em até 3 períodos exige acordo anexado.
   - Estagiário: o recesso (`recess`) é proporcional aos meses completos do termo (30 dias a
     cada 12 meses). A bolsa continua no fechamento mensal.
   - Pensão alimentícia, consignado, contribuição assistencial e salário-família entram como
     deduções revisadas no fechamento da competência, cada uma com o documento de origem.
   - Os eventos novos não têm formulário próprio no Portal: entram no lote de eventos da
     folha, importado como JSON revisado (o mesmo caminho dos demais eventos).
5. Rodar a auditoria de pré-fechamento (T31). Ela aconselha; o cálculo continua sendo do motor.
6. Contabilização da folha: o motor gera os lançamentos de débito e crédito da competência a
   partir do plano de contas revisado pelo contador. Ainda não há tela própria no Portal.
7. Gerar provisões, documentos de conferência (DCTFWeb, FGTS Digital, informe), contracheques,
   prévias eSocial e a simulação bancária. Nada disso é transmitido ou pago pelo NFCore nesta fase.
8. Para dezembro pago em janeiro, a data de pagamento do lote pode estar no mês seguinte.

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

### Eventos eSocial do DP (terceira rodada)

Na tela eSocial do Portal, escolha o evento, preencha o formulário e gere a prévia revisada.
A prévia é assinada com certificado de teste e validada contra o XSD oficial S-1.3; nada é
transmitido.

| Evento | Quando usar | O que o formulário pede |
|---|---|---|
| S-1005 | Cadastro de estabelecimento da mesma raiz de CNPJ | início da vigência, CNPJ do estabelecimento, CNAE preponderante e FAP (opcional) |
| S-2190 | Admissão preliminar de empregado (CLT, aprendiz, intermitente) | vínculo em cadastro inicial, data de nascimento e categoria (101, 103 ou 111) |
| S-2300 | Início de estágio | vínculo de estagiário, nascimento, dados pessoais e endereço, obrigatório ou não, nível, término previsto, CNPJ da instituição de ensino; agente de integração e supervisor opcionais |
| S-2399 | Término de estágio | vínculo de estagiário com data de término registrada em revisão do cadastro |
| S-2205 | Alteração cadastral do trabalhador | cadastro revisado, data da alteração e dados pessoais |
| S-1298 | Reabertura de um período já fechado | AAAA-MM do mês fechado (ou AAAA para o 13º); o período precisa estar fechado e no passado |
| S-1200 | Remuneração mensal | categoria (101, 103, 111 ou 901; sócio 722 ou 723; autônomo 701), grau de exposição 1 a 4 para empregados e, no intermitente, os dias trabalhados das convocações da competência |

Quarta rodada:

| Evento | Quando usar | O que o formulário pede |
|---|---|---|
| S-2231 | Cessão em que a empresa continua pagando | vínculo ativo, fase (início ou término), datas, CNPJ do cessionário e confirmação de que a empresa paga |
| S-2298 | Reintegração depois de desligamento revertido no cadastro | tipo (judicial, anistia, outros), processo ou lei, retorno efetivo e início dos efeitos financeiros |
| S-2306 | Alteração do contrato de estágio | estágio com contrato revisado, data, obrigatório ou não, nível, término previsto e instituição de ensino |
| S-2220 | ASO | tipo do exame, data, resultado, exames (Tabela 27), médico emitente e coordenador do PCMSO |
| S-2240 | Condições ambientais | início, setor, estabelecimento, atividades, agentes nocivos (Tabela 24) e responsáveis |
| S-2210 | CAT inicial | acidente, local, parte do corpo, agente causador, lesão, CID e atestado (Tabelas 13 a 17) |

Os códigos das tabelas de SST e o CID vêm do médico ou do técnico responsável; o NFCore confere
só o formato exigido pelo XSD.

**Conciliação dos totalizadores.** Depois que o eSocial devolver S-5001, S-5002 e S-5003 (por
trabalhador) ou S-5011 e S-5013 (empregador), cole o XML na tela "Totalizadores devolvidos",
escolha a competência fechada e, no caso do trabalhador, o vínculo e o CPF. O resultado mostra
cada valor como "confere", "diverge" (com os dois valores em centavos) ou "fora do escopo"
(13º, rescisão, períodos anteriores). Nada é corrigido nem gravado; divergência vai para a
revisão do contador.

Sexta rodada:

| Evento | Quando usar | O que o formulário pede |
|---|---|---|
| S-2230 motivo 17 | Licença-maternidade de 120 dias | afastamento de maternidade registrado no DP (120 dias) |
| S-2230 motivo 18 | Prorrogação da Empresa Cidadã | afastamento de maternidade com prorrogação; gere um S-2230 com 17 e outro com 18, que começa no dia seguinte ao 120º |
| S-2230 motivo 19 | Aborto não criminoso | afastamento registrado como aborto não criminoso |
| S-2230 motivo 21 | Licença não remunerada | afastamento não remunerado e a observação (obrigatória, de 3 a 255 caracteres) |
| S-1200 de 722, 723 ou 701 | Pró-labore de diretor não empregado (722) ou de sócio (723), autônomo pago por RPA (701) | categoria, data de nascimento, CBO, "S" para confirmar que o trabalhador não tem cadastro no eSocial e rubrica de pagamento revisada com a natureza 3506, 3508 ou 3501 |

Licença-paternidade com início a partir de 01/01/2027: motivo 46 para a licença (10 dias em
2027, 15 em 2028) e 47 para a prorrogação da Empresa Cidadã (15 dias depois da licença). Antes
de 2027 a tela recusa com aviso, porque a Tabela 18 não tem código; início em 2029 é recusado até
a regra do art. 11 §§1º-2º da Lei 15.371/2026 ficar definida (048). Depois do retorno do
eSocial, o S-5001 e o S-5002 do pró-labore e do RPA também são conciliados na tela de
totalizadores.

Se a prévia for recusada, confira se o cadastro tem a revisão exigida e se a competência já foi
fechada (T24) e provisionada (T27) quando o evento depende disso.

## Parte 2 — Manual de recuperação

| Situação | O que fazer |
|---|---|
| Fechamento recusado por parâmetros indisponíveis | Ver 1.3; não contornar com tabela sintética |
| Fechamento errado de uma competência | Reabrir pela revisão (insert-only, CAS); o histórico anterior permanece |
| Retroativo de CCT entre anos | Folha coletiva percorre os meses e usa a tabela de cada mês |
| Provisões com saldo inconsistente | Recalcular a cadeia a partir do primeiro janeiro do livro |
| Banco de horas dezembro→janeiro | O saldo de dezembro abre janeiro; lacuna de mês é recusada |
| Lote bancário recusado | Conferir data de pagamento (mesmo mês ou seguinte) e líquidos positivos |
| Auditoria previdenciária de 2025 | Usa a tabela de cada competência e a SELIC publicada para a data de valoração; sem SELIC publicada, o motor devolve indisponível |
| Evento de intermitente recusado por sobreposição | Conferir datas de convocações e férias; períodos não podem se cruzar |
| Banco de dados | Usar o procedimento de backup e restauração do R1 (PR #706), não um processo paralelo |

## Parte 3 — O que o NFCore ainda não faz na folha (V1)

Ver o registro de pendências em `NFCORE_V1_R1_FOLHA_BLOCO.md`. Nesta data:

- **Pendente interno (0):** a cessão em que o cessionário paga (042) foi construída. Registre
  o início (`cession`, com CNPJ do cessionário e quem paga) e o fim (`cession_end`) no lote de
  eventos do DP. Enquanto o cessionário paga, a linha do cedido no fechamento mensal tem de ter
  frequência só dos dias não cedidos e nenhum valor nos dias cedidos (recusa `CEDED_CONTRACT`),
  e o S-2231 com "N" na tela eSocial só sai com a cessão registrada.
- **Bloqueados (5):** 033 (FGTS na licença-adotante), 034 (rescisão do intermitente pela
  média), 043 (eventos depois de uma reintegração), 047 (dobra de férias no IRRF) e 048
  (contribuição patronal e reembolso do salário-paternidade, 2029 e códigos 48 a 52). Precisam
  de parecer ou regulamento antes de calcular. 032 foi resolvida por norma oficial e 046
  construída na sétima rodada. 040 e 041 foram
  construídas na sexta rodada com as Tabelas oficiais.
- **Dependências externas (8)** e **decisões do proprietário (2)** seguem no registro.
