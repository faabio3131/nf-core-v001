# T25 — Férias, gratificação natalina, afastamentos e rescisão

> **CURRENT — 15/12/2026 — T26 DONE_CERTIFIED_INTERNAL • T27 IMPLEMENTED_NOT_CERTIFIED.** #697 26033b0015736f9449a91b95b9abced4b927dbac → 6f0a916004d1c9dcf2528758dc55e2cc4f444654 sem diferença de arquivos. CI #4062, governança #3463, T2 #1944 PASS. [Pós #4063](https://github.com/faabio3131/nf-core-v001/actions/runs/49630230903) e governança #3464 PASS. 9.430 aprovados, 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 44/51 (86,27%). T27 em feat/nfcore-t27-provisions, ver docs/NFCORE_T27_PAYROLL_PROVISIONS.md. T28 e H01 bloqueadas. Sem deploy.

> **HISTÓRICO — 15/12/2026 — T25 DONE_CERTIFIED_INTERNAL • T26 IMPLEMENTED_NOT_CERTIFIED.** #696 5a018b72cf0309fa3f7863da3a21afe4eb66092c → 79cf27dd7eab0ccdcbc465ec262a11219bd8581c sem diferença de arquivos. CI #4060, governança #3461, T2 #1943 PASS. [Pós #4061](https://github.com/faabio3131/nf-core-v001/actions/runs/49619802672) e governança #3462 PASS. 9.407 aprovados, 1 skip SQLite em test_p02_t02_fiscal_surfaces.py:397. Master 43/51 (84,31%). T26 em feat/nfcore-t26-cct-retro, ver docs/NFCORE_T26_COLLECTIVE_PAYROLL.md. T27 e H01 bloqueadas. Sem deploy.

Histórico de implementação · 15/12/2026 · feat/nfcore-t25-payroll-events · base 8b58d452f7cec253b519d51f3c3c8d232bdb9856 · IMPLEMENTED_NOT_CERTIFIED

A [T24](NFCORE_T24_MONTHLY_PAYROLL.md) foi integrada na #695. O apontamento P2 da revisão foi reproduzido com resposta 422 e corrigido na candidata T25. Paid.month aceita quitações de dezembro em janeiro sem alterar competência, reabrir a tabela de cálculo em 2027 ou antecipar a parcela para o caixa de dezembro. O teste test_year_boundary_cash_not_competence cobre revisão e datas inválidas. A apuração fiscal de 2027 permanece separada.

## Procedimento de homologação interna

Em PostgreSQL descartável, reaplicar initialize_payroll(role) da T23 com autoridade de migration. A extensão aditiva fm_dp_events usa escopo, RLS obrigatória, gravação por inserção, revisão T23, ator, correlação e chave do evento. Não há DDL no servidor Web. Para reverter, suspender o módulo e voltar ao código anterior sem apagar evidências. Revisar contratos encerrados antes de retomar o processamento.

Usar somente dados sintéticos na homologação. Pré-requisitos incluem sessão do proprietário com payroll.manage, unidade autorizada em homologação, perfil fiscal vigente, trabalhador e contrato CLT da T23. A API reaproveita CSRF, confirmação recente quando configurada e bloqueio por partição. O CNPJ, razão social e CNAE devem corresponder ao perfil da unidade. O DP revisa a identificação pessoal e as bases de incidência. Não colocar dados pessoais no URL ou em logs.

1. POST /v1/portal/payroll/events/preview?unit_id=... com events, lista de objetos key, identity e facts. Ver modelos em application/payroll_events.py, tax/payroll_events.py e exemplos executáveis em tests/test_t25_events.py. A prévia retorna memória de cálculo sem gravação.
2. Conferir cadastro, versão, salário e média em centavos, calendário, períodos, adiantamentos, saldo para fins rescisórios e referências. Os valores vêm dos fatos revisados. A requisição não aceita totais calculados.
3. POST /v1/portal/payroll/events/issue?unit_id=... com o mesmo corpo. Retorna PDF individual ou ZIP com PDFs separados para férias coletivas. O lote é atômico. A emissão de TRCT encerra o vínculo na T23 na mesma transação. Repetir a mesma chave e conteúdo reimprime sem duplicar. Alteração sob a mesma chave retorna conflito. Preservar os fatos originais no sistema de origem para reimpressão.
4. Conferir as rubricas e assinar fora do sistema. O documento interno não comprova pagamento, assinatura digital, homologação trabalhista, transmissão ao eSocial ou concessão previdenciária. Os arquivos e os campos de identificação completos da requisição não são gravados na tabela de eventos. Nome, referências, valores e hashes exigem proteção de dados.

## Escopo e premissas

- Férias individuais e coletivas, fracionamento, faltas, abono, adicional de um terço, dobra de dias vencidos e licença remunerada em concessão coletiva superior ao saldo proporcional. Conferir calendário de folgas e feriados, aviso e instrumento coletivo fornecidos pelo DP. Provisão de INSS não substitui a conciliação por competência na folha.
- Primeira e segunda parcelas do 13º de 2026. A segunda recupera o adiantamento anterior ou aceita adiantamento externo referenciado. Afastamentos e meses excluídos requerem revisão. Na rescisão após a segunda parcela, diferenças não conciliadas bloqueiam a operação.
- Doença e acidente por episódio revisado, acumulação em 60 dias, dias do empregador, encaminhamento ao INSS e FGTS. O benefício e seu valor dependem da autarquia. Não armazenar diagnóstico na referência.
- TRCT interno para dispensa, justa causa, acordo, pedido de demissão e término a prazo. Saldo, aviso, projeção, avos, férias, adiantamentos, retenções e multa separada do líquido. A base rescisória já atualizada é fornecida pelo DP. O motor não consulta conta vinculada. Não emitir para casos de líquido negativo, convenções especiais, estabilidade ou situações litigiosas sem revisão. A célula é CLT ordinária, sem regimes especiais. T26 trata CCT e T33 a interface integral. Não há alteração automática de pagamentos ou do Fator R a partir de recibo.

## Conferência reproduzível

Com NFCORE_TEST_POSTGRES_DSN descartável executar pytest tests/test_t23_department.py tests/test_t23_payroll.py tests/test_t24_payroll.py tests/test_t25_events.py. Foram 139 casos locais aprovados, 53 da T25. Cobrem soma de rubricas, vigências, concorrência, segregação, reversão atômica de lote, arquivo ZIP e leitura de texto dos PDFs. A identidade fiscal nos testes HTTP é sintética. Conferir SHA e resultado integral dos checks na PR antes de autorizar integração.

| Caso | Referência em reais | Verificação |
|---|---|---|
| Férias integrais | 1.000,00 + 333,33 | Bruto 1.333,33 |
| 13º integral | 3.000,00 menos 1.500,00 de primeira parcela e 248,58 de INSS | Saldo 1.251,42 |
| Multa rescisória | Base revisada de 10.950,00 | 4.380,00 a 40% ou 2.190,00 a 20% |
| TRCT de 15/06 | Saldo 1.500,00, aviso 3.600,00, férias proporcionais 1.750,00, adquiridas 3.000,00, terço 1.583,33 e 13º 1.750,00 | Bruto 13.183,33, retenções 245,68 e líquido 12.937,65 |

Referências públicas e memória de cálculo sintética, sem parecer de contador independente. A auditoria global permanece para o fim da construção V1.

- [CLT](https://planalto.gov.br/ccivil_03/decreto-lei/del5452compilado.htm) e [aviso proporcional](https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2011/lei/l12506.htm).
- [Gratificação natalina](https://www.planalto.gov.br/ccivil_03/leis/l4090.htm) e [adiantamento](https://www.planalto.gov.br/ccivil_03/leis/l4749.htm).
- [eSocial, manual MEI e exemplo de férias](https://www.gov.br/esocial/pt-br/documentacao-tecnica/manuais/manual-do-usuario-esocial-web-mei-versao-de-06-02-2026.pdf/@@display-file/file#page=55) e [SC Cosit 209/2021](https://normas.receita.fazenda.gov.br/sijut2consulta/normas.receita.nsulta/anexoOutros.action?idArquivoBinario=64080).
- [Benefícios previdenciários](https://www.planalto.gov.br/ccivil_03/leis/l8213cons.htm) e [exemplo de multa FGTS Digital](https://www.gov.br/trabalho-e-emprego/pt-br/servicos/empregador/fgtsdigital/comunicados/em-producao-recolhimentos-de-fgts-em-processos-trabalhistas-devem-ser-efetuados-via-fgts-digital/).

## Revisão da #696

A reimpressão exige a mesma unidade, CNPJ vigente, chave, fatos e identificação original. Alterações posteriores de razão social ou CNAE não invalidam o recibo. Novos eventos exigem o perfil atual. A prévia valida também a geração do PDF em WinAnsi, inclusive apóstrofos tipográficos e travessões. Caracteres fora desse repertório retornam 422 nas duas operações sem gravar o evento ou substituir letras silenciosamente. Regressões test_historical_profile_reprint e test_document_charset passaram em PostgreSQL.
