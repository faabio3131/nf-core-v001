# T30 · Ponto, benefícios, holerites e lotes bancários

Em execução em 16/12/2026, branch feat/nfcore-t30, base 48f3c1f5f1eea627a830e62f1fc860aa99f99ce5. Master linha 35. O primeiro incremento cobre a folha mensal ordinária em homologação. A etapa integral continua aberta.

## Conferência dos holerites

Em Unidades, consulte a folha, abra Obrigações, selecione a competência e clique em Baixar holerites mensais. O arquivo ZIP contém um PDF por trabalhador, consolidando seus vínculos. Confira CNPJ, competência, revisão, código do trabalhador e digest. O demonstrativo resume bruto, INSS, IRRF e líquido da T24. Inclui as participações informadas de VT, VR e VA. Os recibos especiais seguem na T25.

O POST /v1/portal/payroll/obligations/payslips recebe unit_id na consulta e somente competence no corpo, por exemplo {"competence":"2026-12-01"}. Reutiliza payroll.manage, step-up, CSRF, sessão, unidade e RLS. Sob trava, o servidor reconstrói a última revisão e compara todas as fontes antes de gerar o arquivo sem cache. Sem nova tabela, alteração de saldo ou conexão bancária.

## Aceite e continuidade

Executar pytest tests/test_t30_payslips.py com PostgreSQL descartável e Playwright tests/e2e/t29_obligations.spec.js em HTTPS. Conferir ausência de folha, unidade e perfil indevidos, rejeição de valores extras, repetição, mudança de vínculo, múltiplos contratos e download no Portal.

## Ponto e benefícios em homologação • PR #701

A CI #4084 e a governança #3485 passaram na primeira versão e217575a. O job #1964 dispensou T2 em Draft. Essas evidências não certificam o incremento seguinte.

No Portal, consulte a folha da unidade e abra Ponto e benefícios. Importe o JSON mensal da T24 com os campos abaixo em cada linha de pay aplicável. Veja o exemplo sintético completo em tests/test_t30_attendance.py, função data. Confira a competência, os minutos e os valores antes de confirmar. A prévia em POST /v1/portal/payroll/monthly/preview calcula os eventos no servidor. O Portal envia request e digest a close-reviewed, que revalida as fontes sob a trava mensal antes de delegar à T24. A revisão anterior permanece no histórico.

- attendance.review identifica a revisão. rate é o valor da hora em centavos. days deve cobrir cada dia ativo, em ordem. day é o dia do mês, scheduled a duração prevista e punches os pares de entrada e saída em minutos a partir de meia-noite local. Dias de descanso sem trabalho têm zero minutos previstos e lista vazia.
- O excedente diário desconta bank e gera horas extras. compensate usa saldo já acumulado na competência e excused abona minutos. A falta residual reduz o fixo antes do cálculo da folha. Não combinar com horas manuais. Somente jornada diurna no mesmo dia e salário fixo. O saldo positivo passa à competência imediatamente seguinte dentro de 2026, conforme as regras abaixo.
- benefits recebe review e as participações vt, vr e va em centavos por vínculo. As participações são revisadas pelo operador e consolidadas por trabalhador após os tributos. O líquido não pode ficar negativo. Não há compra de benefícios ou integração com fornecedores.
- As projeções mensais de remuneração e pagamento do eSocial exigem a conferência das rubricas de desconto descrita abaixo. Não transmitir. Os fechamentos antigos preservam a serialização e os hashes da T24.

Validação local em 16/12/2026: 251 testes Python T23–T30 aprovados com PostgreSQL isolado, 32 frontend, duas jornadas Playwright em HTTPS, Ruff, Mypy sem cache em 579 arquivos, lint, typecheck e build. O teste de API confirma o fechamento e o replay. O navegador valida a prévia e o download sem alterar as competências da massa compartilhada.

## Terceiro incremento · transporte de minutos e demonstrativo detalhado

A segunda versão 1298cc06 passou na CI #4085 (9.349 Python, um skip e 137 Playwright) e na governança #3486. O XSD #14 foi pulado e as execuções #1965 e #1966 dispensaram T2 em Draft. Revalidar no novo HEAD.

A abertura vem da última revisão mensal persistida no mesmo escopo e vínculo. Não há campo de saldo aceito do navegador. Com saldo positivo, exigir competência consecutiva, ponto e mesma revisão contratual. A correção de um mês que mudaria o saldo utilizado por uma folha posterior é recusada. Uma alteração do saldo entre prévia e confirmação invalida o digest. O recálculo coletivo utiliza a abertura do fechamento original. Não há transferência para 2027, liquidação de saldo na rescisão ou migração automática entre revisões de contrato.

A prévia exibe saldo inicial e final em minutos. O PDF agrupa os componentes por trabalhador. Mostra o fixo antes das faltas e destaca o abatimento já computado no bruto. O FGTS é informativo. O servidor confere a soma das parcelas com o bruto antes de liberar o ZIP.

Reprodução em tests/test_t30_attendance.py: fechar janeiro com 90 minutos, compensar 60 em fevereiro e 30 em março. Verificar repetição, tentativa de consumir 31 minutos, mês ausente, correção retroativa, saldo enviado pelo cliente, prévia desatualizada e extração das verbas no PDF.

## Quarto incremento · descontos revisados em S-1200 e S-1210

A terceira versão 2b28a1e5 passou na CI #4086 (9.353 Python, um skip e 137 Playwright) e na governança #3487. XSD #15 pulado pela condição de branch e T2 dispensada em Draft. Não transferir essas evidências ao próximo SHA.

Na prontidão eSocial do Portal, escolha o evento, a competência e os vínculos. Confira as rubricas ativas da unidade. Selecione somente os descontos presentes no fechamento. O contrato deduction_rubrics recebe code e revision por componente. O servidor consulta a T23 e confere competência, natureza, revisão, presença e unicidade. Não aceita valores de desconto enviados pelo navegador. Uma mudança de rubrica invalida a seleção anterior.

Recorte interno baseado no catálogo versionado runtime/official/esocial03.json (Tabela 03). Faltas ou faltas e atrasos usam 9207 ou 9209. O desconto de transporte usa 9216. VR e VA em cartão ou tíquete usam 9241 ou 9242 conforme o cadastro revisado de participação no PAT. Não inferir enquadramento pelo nome. São necessários códigos distintos para cada verba. Não cobre pagamento de alimentação em dinheiro nem cesta em espécie.

O S-1200 conserva o fixo integral e discrimina as faltas por matrícula, conciliando o bruto sem duplicar o abatimento. A coparticipação em benefícios reduz o líquido. O S-1210 usa o valor líquido e exige a referência e data de pagamento já revisadas. Esses controles não comprovam aceite de S-1010 ou transmissão. Os demonstrativos especiais com esses descontos continuam bloqueados.

Teste reproduzível em tests/test_t30_esocial.py com PostgreSQL descartável e NFCORE_ESOCIAL_SCHEMA_ARCHIVE apontando para o pacote oficial de hash fixado no workflow. Inclui certificado sintético, revisão obsoleta, natureza incompatível, duplicação, ausência de rubrica e conferência de valores XML. O workflow XSD passa a aceitar a branch T30 do próprio repositório.

Pendências: importação AFD nativa, CNAB 240 e Pix Folha validados contra layouts oficiais com dados sintéticos. Exigir CI integral, governança e T2 fora do Draft. Sem merge ou deploy.
