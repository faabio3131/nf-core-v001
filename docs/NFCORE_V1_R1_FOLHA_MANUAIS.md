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
   - Licença-adotante (oitava rodada): afastamento `adoption` com o termo de adoção ou de guarda
     judicial em `evidence`, 120 dias, ou 180 com a prorrogação da Empresa Cidadã em `extension`.
     A Previdência paga o salário-maternidade dos 120 dias; a empresa paga só a prorrogação. No
     fechamento mensal, não lance salário nos dias do benefício: o motor não os paga de novo. O
     FGTS desses dias aparece no recibo. No 13º do ano, informe os meses do benefício em
     `excluded_months`, como no auxílio-doença.
   - Licença-paternidade a partir de 2027: `paternity` (empresa paga e é reembolsada; o recibo
     mostra que o mecanismo de reembolso aguarda regulamento), `paternity_inss` (empregado de
     MEI, a Previdência paga direto) e `paternity_equivalent` (120 dias quando a mãe não consta
     no registro ou o pai adota sozinho). Início em 2029 só depois do ato oficial da meta fiscal.
   - Reintegração (oitava rodada): evento `reinstatement` no mesmo contrato, com `termination`
     igual à chave do desligamento revertido, `start` (retorno), `effective` (efeitos
     financeiros), `type` (1 judicial com `court_case` de 20 dígitos, 2 anistia com
     `amnesty_law`, 9 outros) e `decision`. O desligamento e o S-2299 continuam no histórico. Os
     salários do afastamento e qualquer compensação entram só com a evidência da decisão
     (`back_pay_evidence`, `offset_evidence`); nada é compensado sozinho. 13º e rescisão no
     mesmo ano da reintegração são recusados (`REINSTATEMENT_BONUS_REVIEW`) até a revisão.
   - Rescisão do intermitente: evento `intermittent_termination` com `policy`. Enquanto nenhuma
     política da média revisada por profissional estiver cadastrada, o lote é recusado
     (`INTERMITTENT_AVERAGE_POLICY`) e a rescisão é feita fora do sistema. A política revisada
     também diz a duração do aviso indenizado (`notice_length`: 30 dias ou proporcional da Lei
     12.506/2011); sem ela, a rescisão com aviso indenizado é recusada.
   - Reintegração: o recibo mostra a orientação oficial do MOS (S-2298, itens 4.1 a 4.5) e do
     Manual do FGTS Digital v1.70 (4.1.1.3.3) para o mês do desligamento, os descontos
     posteriores e as férias indenizadas. Nada disso é lançado sozinho: o contador decide.
   - Dobra de férias: a dobra e o terço da dobra entram no IRRF (SD Cosit 1/2009). Se um mês
     tem recibo de férias certificado antes dessa revisão, o fechamento das obrigações daquele
     mês é recusado (`VACATION_DOUBLE_IRRF_REVIEW`). Em 18/12/2026 esses recibos são só de
     homologação (a folha não roda em produção): não há retificação a fazer (051 encerrada).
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

Nona rodada:

| Evento | Quando usar | O que o formulário pede |
|---|---|---|
| S-2299 do intermitente (111) | Rescisão do intermitente registrada no T25 com política revisada | motivo (02, 01, 33, 07 ou 06, conforme o recibo) e os dias trabalhados no mês do desligamento, separados por vírgula; 0 se não houve trabalho no mês. Só dias de convocações registradas são aceitos |
| S-2299 (todo celetista) | Qualquer desligamento CLT | pensão alimentícia descontada do FGTS por decisão judicial: 0 (não há), 1 (percentual), 2 (valor) ou 3 (ambos); o percentual em centésimos (1250 = 12,50%) e o valor em centavos, só quando o código pede. O revisor declara; o sistema não presume |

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

Oitava rodada: licença-adotante usa o motivo 20 (descrição pela data de início; a de 01/01/2027
já está cadastrada) e, se houver prorrogação, um segundo S-2230 com 18. Paternidade do
empregado de MEI usa 48 e a equiparação usa 51 (e 52 na prorrogação). O S-2298 só sai quando o
tipo, as datas e o desligamento revertido batem com a reintegração registrada nos eventos do DP.
Na prévia do S-1010, uma rubrica com natureza 4050 a 4053, 9928 a 9931 ou 1024 e incidência
diferente da matriz é recusada (`ESOCIAL_RUBRIC_INCIDENCE`, matriz na seção 3.2 de
`NFCORE_V1_R1_FOLHA_MATRIZES.md`).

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
| Fechamento recusado com `VACATION_DOUBLE_IRRF_REVIEW` | Recibo antigo de homologação com a dobra fora do IRRF; não recalcular o recibo certificado; recibos novos já saem pela regra atual |
| Lote recusado com `REINSTATEMENT_BONUS_REVIEW` ou `INTERMITTENT_AVERAGE_POLICY` | Caso em revisão profissional; fazer fora do sistema e registrar a decisão |
| Banco de dados | Usar o procedimento de backup e restauração do R1 (PR #706), não um processo paralelo |

## Parte 3 — O que o NFCore ainda não faz na folha (V1)

Ver o registro de pendências em `NFCORE_V1_R1_FOLHA_BLOCO.md`. Nesta data:

- **Pendente interno (0):** o S-2299 do intermitente (049) foi construído na nona rodada; ele só
  é gerado quando a política da 034 estiver cadastrada.
- **Bloqueados (4):** 034 (média da rescisão do intermitente: motor pronto, falta política
  revisada), 048 (2029, reembolso, motivos 49 e 50 e avulso), 050 (salários do afastamento,
  verbas, competências passadas e 13º ou rescisão no ano da reintegração) e 051 (recibos de
  férias antigos com a dobra fora do IRRF). 033, 043, 047 e a parte de 2027 e 2028 da 048 foram
  construídas na oitava rodada.
- **Dependências externas (8)** e **decisões do proprietário (2)** seguem no registro.
