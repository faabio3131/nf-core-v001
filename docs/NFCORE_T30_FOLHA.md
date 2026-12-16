# T30 · Ponto, benefícios, holerites e lotes bancários

**T30 DONE_CERTIFIED_INTERNAL · 16/12/2026.** [#701](https://github.com/faabio3131/nf-core-v001/pull/701) ca49feacd252d8170150b77d0f0bd505e77e63c6 → 69fa95a989303b82e4b0b88f34fe7302e7e05e91, sem diferenças de arquivos. CI #4088, governança #3489, T2 #1973 e XSD #17 aprovados. [Pós #4089](https://github.com/faabio3131/nf-core-v001/actions/runs/49870080887) e [governança #3490](https://github.com/faabio3131/nf-core-v001/actions/runs/49870080756) PASS. Python 9.376 aprovados e 1 skip, Playwright 138 aprovados. Master 48/51 (94,12%), ERP 18/18. Lotes bancários simulados. Mantidos os limites de AFD, P7S e homologação bancária. O skip em tests/runtime/test_p02_t02_fiscal_surfaces.py:397 depende de PostgreSQL para a composição produtiva. Sem deploy.

## Histórico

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

## Quinto incremento · arquivos de homologação interna

Em 16/12/2026, PR #701, feat/nfcore-t30, base main 48f3c1f5. A quarta versão fef804ef teve CI #4087, governança #3488 e XSD #16 aprovados após reexecução por timeout no gov.br. T2 dispensada em Draft. Conferir os novos gates no SHA do incremento. A Master permanece em 47/51 até certificação pós-merge.

### Importação AFD

Em Unidades → Consultar folha → Ponto e benefícios, selecione o arquivo mensal JSON e o AFD original, sem conversão de caracteres. Use exclusivamente dados sintéticos. No JSON da T24, inclua no topo `"afd_bindings":{"52998224725":"C"}` com um CPF sintético por vínculo. Mantenha a escala completa de cada vínculo no campo attendance, com punches vazio em todos os dias. Confira os minutos, faltas, saldo e totais antes de confirmar. A importação rejeita conflito com recibos T25 já vinculados. Sem recibo, a associação depende da revisão do operador.

A API mensal recebe request sem afd_bindings, bindings e afd em base64 na operação afd-preview. A operação afd-close requer também o digest conferido. O arquivo e os CPFs do mapa não são gravados no histórico da folha. A referência de revisão guarda um hash do arquivo, vínculo, associação e revisão. A persistência permanece na T24.

O [leiaute do MTE](https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/inspecao-do-trabalho/fiscalizacao-do-trabalho/leiaute-do-arquivo-fonte-de-dados-afd.pdf) foi conferido pelo SHA-256 0e7d6c5a967c8e7b211b17e5930a25f26db4db3155a7ed36eac94561bf537cbd. Perfil AFD 004 de mês completo, CNPJ, ISO-8859-1, CRLF e até 2 MiB. REP-A com marcações tipo 3 e CRC-16/KERMIT ou REP-P tipo 7 com cadeia SHA-256 iniciando no arquivo. Verifica NSR, tamanhos, período, contagens e marcador de assinatura destacada. Registros auxiliares 2, 5 e 6 não alteram o cadastro. Rejeita ajustes de relógio tipo 4, REP-C, mistura de formatos, turnos cruzando meia-noite e vínculos mapeados sem marcação. O marcador P7S não comprova autoria. Assinatura destacada, arquivos parciais e cadeia iniciada fora do arquivo não são cobertos.

### Lotes da folha ordinária

Em CNAB 240 e Pix Folha, escolha competência e data simulada no próprio mês ou no seguinte. A operação POST /v1/portal/payroll/obligations/batches recebe somente competence e payment_date na unidade autorizada. Exemplos de campos em tests/test_t30_files.py. O servidor reconstrói a folha e confere revisão, fontes e total líquido. Um líquido não positivo bloqueia todo o lote.

O ZIP reproduzível contém credito.txt e pix.txt como duas alternativas de simulação da mesma folha. Não somar nem transmitir. O arquivo conferencia.json contém hashes, origem, revisão, quantidade, valores em centavos e referências fictícias. Nenhuma conta de cliente é recebida, nenhum pagamento é registrado e a situação da folha não muda.

Referência [FEBRABAN 240, capa 10.11 de 31/07/2023](https://cmsarquivos.febraban.org.br/Arquivos/documentos/PDF/Layout%20padrao%20CNAB240%20V%2010%2011%20-%2031_07_2023.pdf), SHA-256 87cd1fa35f5b2012dc5eb16847f066e512a7433a6456a1d6fb951994545f84a7. Conferir seções 2 e 3.1.2, campos G025, G029, G100, G101 e P001. Perfil de 240 bytes por registro, arquivo 103, lote 046, serviço 30, crédito em conta forma 01 com A, Pix transferência forma 45 com A e B, câmara 009 e iniciação 02 por e-mail reservado. O payload bancário Pix é o TXT, não o JSON de conferência. Identificadores zerados, banco 000 e domínio example.invalid tornam a simulação inadequada para remessa real. Data e sequência de geração são de teste. As verificações posicionais internas não certificam regras específicas de convênio, DICT, pagamentos efetivos ou aceite de banco.

### Evidência e limites

Executar pytest tests/test_t30_files.py com PostgreSQL descartável e Playwright tests/e2e/t29_obligations.spec.js no servidor HTTPS de teste. Casos incluem CRC, hash, datas, associação, escopo, reenvio, múltiplos trabalhadores, alteração de valores, chaves, trailers e download móvel. Manter homologação externa separada. Sem deploy ou transmissão. Revalidar governança, CI, XSD e T2 efetiva antes de solicitar autorização de merge.
