# NFCore V1 · R1-RTC · Auditoria e adequação à reforma tributária

**Instrução para Claude Code · 17/12/2026 · Aguardando liberação do proprietário**

Não iniciar ao encontrar este arquivo. Aguardar o encerramento da tarefa corrente da folha (R1-FOLHA, referência inicial PR #707) e o comando explícito de Fábio para começar. Se a tarefa ainda estiver em curso, informar o impedimento e parar, sem monitorar. Um encerramento com ressalvas deve preservar o parecer e os bloqueios da folha. O simples armazenamento deste prompt não autoriza execução.

## 1. Resultado exigido quando liberado

Atue como executor técnico do NFCore em `faabio3131/nf-core-v001`. Audite, corrija, integre, teste e documente o tratamento dos incentivos e das obrigações da reforma tributária em todo o escopo comercial da V1. Entregue correções reproduzíveis e uma matriz ligando cada requisito à norma, ao código e à prova. A meta é cobrir todos os critérios aplicáveis ao recorte aprovado na data do exame. Identifique explicitamente qualquer lacuna. Mantenha independentes o aceite da engenharia, a validação fiscal profissional, a homologação externa e a liberação comercial.

### Retomada segura

1. Leia o AGENTS.md vigente, a Master aprovada, o ledger, a matriz de lançamento, os checkpoints e os planos RTC existentes. Localize `docs/NFCORE_RTC_MASTER_EXECUTION_SCHEDULE_2026-10-30.md` e `docs/NFCORE_RTC_REFORMA_TRIBUTARIA_MASTER_2026-10-30.md`. Reconcilie códigos RTC já ocupados sem renumerar o histórico.
2. Confirme no GitHub o HEAD da main, branches, PRs abertas e integradas, workflows e evidências disponíveis. Referência da pesquisa inicial em 17/12/2026 — main `10330c57b6c79394facbc438c8f7e11c73cfd436`, #705 R0, #706 R1 e #707 folha. Verifique novamente esses estados. Se a Master v4.2 ainda estiver em outra branch, consulte a revisão aprovada sem incorporá-la silenciosamente.
3. Crie worktree e branch de implementação próprias a partir da base canônica atual. Sugestão — `feat/nfcore-r1-rtc-adequacao`. Não desenvolva sobre a branch deste prompt. Preserve as demais frentes, as 51 entregas históricas e os arquivos de terceiros. Não reinicie tarefas certificadas sem evidência de mudança ou regressão.
4. Antes de editar, registre escopo, perfis, operações, autoridades, dependências, riscos, impacto por módulo e testes de aceite. Separe cobertura inicial de expansão. Preserve NFC-e completa na expansão se essa decisão permanecer vigente, auditando os componentes que já existem. Se houver conflito de escopo, registre-o e prossiga onde for independente.

## 2. Pesquisa oficial antes de programar

Fixe a data de corte da auditoria e confira retificações, revogações, normas supervenientes, decisões vinculantes e cronogramas por ambiente. Comece pelas fontes abaixo e procure as versões oficiais vigentes na data de execução.

- [EC 132/2023](https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc132.htm), inclusive ADCT arts. 125 a 129 e disposições sobre compensação.
- [LC 214/2025, texto atualizado](https://www2.camara.leg.br/legin/fed/leicom/2025/leicomplementar-214-16-janeiro-2025-796905-normaatualizada-pl.html), [LC 227/2026](https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp227.htm) e alterações posteriores.
- [LC 224/2025](https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp224.htm), Decreto 12.808/2025, IN RFB 2.305/2025 e atos atualizadores. Avalie a redução federal separadamente da substituição dos tributos sobre o consumo.
- Regulamentos consolidados da CBS e do IBS, incluindo [Decreto 13.194/2026 e Resolução CGIBS 23/2026](https://www.gov.br/receitafederal/pt-br/assuntos/noticias/2026/dezembro/mf-e-cgibs-aperfeicoam-regulamento-da-cbs-e-do-ibs-para-ampliar-seguranca-juridica-e-facilitar-implementacao-da-reforma-tributaria), [Ato Conjunto RFB/CGIBS 12/2026](https://cgibs.gov.br/receita-federal-e-comite-gestor-do-ibs-consolidam-regras-sobre-documentos-fiscais-eletronicos) e [NT 2025.002](https://www.gov.br/receitafederal/pt-br/assuntos/noticias/2026/dezembro/nota-tecnica-amplia-flexibilidade-para-implementacao-da-reforma-tributaria). Use comunicados como índices e obtenha os atos, anexos e versões técnicas originais.
- DOU, Receita Federal, CGIBS, CGSN, CONFAZ, SEFAZ, legislação municipal, Portal Nacional da NF-e, SVRS e NFS-e Nacional. Para cada localidade confirme a norma e o contrato técnico do provedor competente.

Registre por requisito o dispositivo e anexo, URL, publicação, início e fim de efeitos, data de consulta, versão, hash dos artefatos coletados, ambiente, tributo, regime, operação, jurisdição, classificação e evidências necessárias. Distinga vigência legal, produção de efeitos, disponibilidade de leiaute e ativação de rejeições. Se a rede impedir a coleta, procure os artefatos oficiais versionados com integridade verificável. Não invente tabelas nem aceite uma interpretação incerta por inferência. Documente exatamente o que falta, bloqueie o uso afetado e continue os itens independentes.

## 3. Reproduzir primeiro os achados da supervisão

Use dados sintéticos e registre o resultado antes e depois de cada correção. Os achados vêm de testes isolados de triagem, sem prova de emissão indevida em produção.

| Cenário de regressão | Critério mínimo de aceite |
|---|---|
| REIDI vinculado a PIS/Cofins sem data final, com requisitos preenchidos, em dezembro/2026, janeiro/2027 e 2033 | Preservar a análise histórica válida. Impedir sugestão legada para fato gerador novo fora da vigência legal. Avaliar o tratamento sucessor de IBS/CBS pelo art. 106 e suas condições, sem migração automática de direito. |
| RECAP e REINTEGRA com vigência aberta | Investigar individualmente continuidade, substituição, prazos e direitos residuais. Não encerrar programas distintos em bloco. |
| Concessão sintética de ICMS de SP e ato com validade informada até 2034 | Reproduzir a triagem em 2029 e 2033. Bloquear o benefício para operação nova após a extinção do imposto, mantendo retificação, créditos e consultas históricas legalmente cabíveis. Repetir para ISS. |
| Redução de ICMS/ISS em 2029–2032 | Testar as proporções legais de 90%, 80%, 70% e 60% sobre a referência correta. Comparar benefícios afetados pela própria alíquota com benefícios sujeitos a redução separada. Nunca aplicar redução duas vezes. |
| Ano fora da faixa 2026/2027 | Remover dependências artificiais de ano com regras versionadas. Impedir cálculo sem parâmetro oficial aplicável, com mensagem útil. Garantir reprodução da competência antiga. |
| Benefício federal com e sem exceção à LC 224 | Comprovar o mecanismo próprio da modalidade, a data de efeito e a exceção. Proibir desconto linear genérico sobre o catálogo. |

Pontos de partida em `src/kordena_fiscal/` — `tax/federal_benefits.py`, `application/federal_benefits_service.py`, `tax/state_benefits.py`, `application/state_benefits_service.py`, `application/opportunity_radar.py`, `tax/quarterly_simulation.py`, `tax/annual_regime_comparison.py`, `tax/simples_segregation.py`, `application/simples_rtc_bridge.py`, `tax/nfe_calculation.py`, `tax/unused_credits.py`, `tax/rtc_shadow.py` e `compliance/rtc_legal_schedule_2026.py`. Rastreie também importação, persistência, APIs, Portal, relatórios, exportações, XML e Worker. Verifique se as proteções são equivalentes em todos os caminhos.

## 4. Executar por dependência

### A. Motor fiscal e incentivos

- Use o Tax Rule Engine e o catálogo canônico. Combine vigência do tributo, norma, ato concessivo, habilitação, regime e fato gerador. Cadastro com fim aberto não prolonga direito extinto. Separe fatos novos de pagamentos, devoluções, estornos, ajustes e aproveitamentos de períodos anteriores.
- Modele transições por competência e pelo marco temporal exigido em cada regra. Preserve snapshots, fontes e resultados históricos. Trate divergência entre versões, sobreposição e falta de dados sem adotar benefício indevido. Não altere a tributação de uma nota por mera sugestão do Radar.
- Reavalie Simples Nacional, MEI, Lucro Presumido e Real conforme a matriz. Confira opção regular de IBS/CBS, segregação, regime de caixa, créditos do adquirente, limites, exceções e diferenças de vigência entre IRPJ e CSLL. Preserve vínculos com a contabilidade e o Fator R quando aplicáveis.
- Audite PIS/Cofins, ICMS, ISS, IPI, IBS, CBS e Imposto Seletivo. Verifique regimes monofásicos, substituição tributária, diferimentos, suspensões, imunidades, isenções, alíquotas zero e reduzidas, regimes específicos, ZFM e áreas de livre comércio. Classifique exceções e operações excluídas com fundamento.
- Para cada programa federal, estadual e municipal já coberto, registrar se continua, muda, termina ou exige nova habilitação. Pesquisar tratamentos ausentes no recorte comercial. Conferir anexos da cesta básica, reduções de 30% e 60%, serviços regulamentados, saúde, educação e demais setores contemplados. Não conceder pelo CNAE isolado.
- Testar créditos presumidos de produtor rural, transportador autônomo, reciclagem e bens móveis usados para revenda, conforme arts. 168 a 171 e alterações. Conferir datas e percentuais de IBS e CBS separadamente, contraparte, finalidade, documentação, pagamento, estorno e vedação de duplicidade. Reconciliar T08, T09, T10 e T16.

### B. Fundo de Compensação do ICMS

Conferir arts. 384 e seguintes da LC 214 e atos da Receita. Revalidar a janela de habilitação inicialmente prevista de 2026 a 2028 e o período de compensação de 2029 a 2032. Priorizar riscos de prazo. Verificar ato concessivo, onerosidade, datas, contrapartidas, regularidade, exclusões, perda efetiva e situações já compensadas. Não estender o fundo ao ISS.

Implementar, no fluxo existente da Central de Economia Fiscal, triagem, alertas de prazo, documentos faltantes, dossiê, revisão humana e registro de requerimento e decisão. Separar estimativa, habilitação, direito reconhecido, valor recebido e conciliação. Se faltar fórmula oficial ou prova, não exibir valor como certo. Não transmitir pedidos nem simular acesso oficial.

### C. Documentos, integrações e Portal

- Validar emissão, devolução, notas de débito e crédito, substituição, cancelamento, retificação e eventos por modelo, operação, localidade e vigência. Conferir NF-e, componentes existentes de NFC-e, NFS-e Nacional e provedores municipais aprovados. Diferenciar regra fiscal obrigatória de validação técnica adiada.
- Conferir NCM, NBS, CFOP, CST, cClassTrib, cCredPres, cBenef e demais códigos aplicáveis. Validar compatibilidade entre classificação, base, redução, crédito, alíquota, total, XML, escrituração e retorno. Preservar os contratos canônicos e o isolamento por empresa e unidade.
- Verificar ERP Universal, Portal, APIs, Sentinela e Core Cognitivo. Comparar com calculadoras oficiais quando aplicáveis. Registrar divergências sem deixar que simulações ou IA alterem valores aprovados. Bloquear somente a decisão que dependa de evidência ausente e explicar como regularizá-la.
- Na Central de Economia Fiscal, mostrar por empresa os benefícios atuais, os que terminam ou mudam, oportunidades novas, fundamento, vigência e próxima providência. Projetar cenários de 2026 a 2033 e exercícios seguintes com premissas identificadas. Separar economia estimada de realizada. Não inventar alíquotas futuras. Oferecer a jornada pelo Portal sem exigir JSON, SQL ou terminal.

## 5. Evidência e testes obrigatórios

1. Escreva testes de regressão antes de corrigir. Use resultados independentes, exemplos oficiais ou memória de cálculo revisável. Teste valores monetários exatos, arredondamento por item e total, exceções, limites, operações mistas e combinações incompatíveis.
2. Cubra dia anterior, início e fim de cada vigência, as viradas de 2026 a 2033 e um exercício posterior sem tabela. Inclua devolução de venda anterior à mudança, reprocessamento histórico, ato sem fim, concessão revogada e alíquota alterada no meio do período.
3. Demonstre pelo menos uma jornada positiva e uma negativa por família aplicável. Rastreie cadastro, revisão, cálculo, XML, evento, conciliação e relatório. Verifique isolamento entre tenants e unidades, RBAC, trilha de auditoria, idempotência e concorrência.
4. Execute testes direcionados e regressão integral conforme o projeto. Inclua Ruff, Mypy, PostgreSQL isolado, migrations quando aplicáveis, contratos e XSD oficiais, testes de API, lint, tipos, build e Playwright. Investigue falhas e testes pulados. Não enfraqueça validadores. A referência histórica de 274 testes direcionados não certifica as alterações.
5. Registre comandos, ambiente, versões, SHA, quantidades aprovadas, falhas, pulos e testes não executados. Identifique bloqueios por impacto. Não declare sucesso de CI sem evidência no SHA correspondente.

## 6. Entregas, limites e encerramento

- Atualize a documentação canônica, ledger, cronograma e Master aprovada, preservando o histórico de certificações e trabalhos paralelos. Trabalhe em commits locais pequenos. Reutilize matrizes existentes e vincule o relatório final `docs/NFCORE_R1_RTC_CONFORMIDADE.md`.
- Em cada linha da matriz registre ID, requisito, fonte, vigência, aplicabilidade, situação anterior, mudança, código, teste, resultado, risco residual e responsável pela próxima ação. Informe numerador e denominador da cobertura. Conte lacunas e bloqueios separadamente. Justifique itens fora do escopo. Não elimine um requisito da contagem só porque está pendente.
- Entregue parecer por módulo e consolidado. **GO interno** exige todos os requisitos internos aplicáveis demonstrados e testes obrigatórios aprovados. Bloqueio normativo material, regra errada ou prova interna indispensável ausente mantém o módulo em **NO-GO**. Liste separadamente validações profissionais, homologações externas, expansão e decisão de lançamento. Nunca prometa conformidade irrestrita.
- Use apenas dados sintéticos, ambiente isolado e fontes públicas oficiais. Não acesse credenciais reais, altere produção, contrate serviços, envie documentos fiscais ou opere contas reais. Este prompt não autoriza push, publicação pública, PR, merge, deploy ou migration produtiva. Entregue o diff e o escopo para autorização do proprietário antes de publicar.
- Sem monitoramento automático de testes ou CI. Se houver CI autorizada, forneça o link para conferência manual e prossiga apenas com trabalho independente. Não iniciar tarefas agendadas.
- Quando houver impedimento, conclua os itens independentes autorizados. Termine com um resumo curto das correções, provas, riscos, decisões necessárias e próximo passo. O proprietário decide o lançamento.
