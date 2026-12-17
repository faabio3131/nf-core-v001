# T32 · Auditoria previdenciária e recuperação de INSS

**CURRENT — 16/12/2026 — T33 DONE_CERTIFIED_INTERNAL • Cronograma interno 51/51.** [PR #704](https://github.com/faabio3131/nf-core-v001/pull/704) feat/nfcore-t33 em e6b0dfa97d3012fc82ce615fd31de55515c9ab44 → main 10330c57b6c79394facbc438c8f7e11c73cfd436. Árvore idêntica ecb699c4e43c32ab9bb762baf9efb239a16eb55c. Na candidata passaram [CI #4094](https://github.com/faabio3131/nf-core-v001/actions/runs/49935381772), [governança #3495](https://github.com/faabio3131/nf-core-v001/actions/runs/49935381768), [T2 #1976](https://github.com/faabio3131/nf-core-v001/actions/runs/49935381739) e [XSD #18](https://github.com/faabio3131/nf-core-v001/actions/runs/49935381900). Passaram [CI pós-merge #4095](https://github.com/faabio3131/nf-core-v001/actions/runs/49948159257) e [governança #3496](https://github.com/faabio3131/nf-core-v001/actions/runs/49948159705) neste SHA. Python 9.394 aprovados e 1 ignorado por exigir PostgreSQL na composição de produção. Playwright 141 aprovados. Master 33/33 + ERP 18/18. Homologações externas 0/6. Próxima etapa acordada é a auditoria independente integral pelo Claude Code, seguida do tratamento dos achados antes da expansão nacional. Sem liberação comercial. Sem monitoramento automático, deploy ou operações reais.

**HISTÓRICO — 16/12/2026 — T32 DONE_CERTIFIED_INTERNAL • T33 IMPLEMENTED_NOT_CERTIFIED.** [PR #703](https://github.com/faabio3131/nf-core-v001/pull/703) feat/nfcore-t32 em 3b73d08ad23c2b80934391c8e13ec59ba66ed819 → main 8b1938fb56800a19c803d3e2d26bb3c9b132b5a5, base 241fb0c93eb2841b6be063f5fa2b681ad9e1a36b. Árvore idêntica à candidata. [CI #4092](https://github.com/faabio3131/nf-core-v001/actions/runs/49902487487) aprovada na segunda tentativa após falha do Docker Hub, governança #3493 e T2 #1975 aprovadas. Na candidata, Python 9.392 aprovados e 1 skip por dependência de PostgreSQL na composição produtiva, Playwright 139 aprovados. [CI pós-merge #4093](https://github.com/faabio3131/nf-core-v001/actions/runs/49925577834) e [governança #3494](https://github.com/faabio3131/nf-core-v001/actions/runs/49925577714) aprovadas na main com os mesmos totais. Master 50/51 (98,04%), ERP 18/18. T33 em feat/nfcore-t33 a partir de 8b1938fb. Ver docs/NFCORE_T33_FOLHA.md. Próximos passos incluem CI, XSD, governança, T2 efetiva e autorização específica de merge. Sem monitoramento automático, deploy ou operações reais.

## Operação pelo contador

1. Habilitar as estruturas existentes de folha, Central de Economia e dossiês no ambiente interno. O serviço usa os papéis PostgreSQL restritos da folha e da Central. Não há nova migration. Requer sessão de contador designado para a unidade, permissão de auditoria, MFA recente, CSRF e CNPJ canônico único. Não habilitar em produção.
2. Conferir o fechamento da competência em Folha, Provisões e Obrigações. No Portal, abrir Central de Economia Fiscal → Recuperação e ledger. Selecionar unidade em homologação e competência encerrada de 2026.
3. Em Auditoria previdenciária, selecionar o JSON revisado e clicar em Conferir INSS. O [exemplo sintético](NFCORE_T32_EXEMPLO.json) corresponde à folha de janeiro dos testes. Os valores são centavos inteiros. Não usar arquivos com dados pessoais.
4. Conferir a CPP, o RAT ajustado pelo FAP, o principal e a SELIC na data escolhida. Informar a referência do parecer e clicar em Registrar lote e dossiê. A prévia não grava valores. Se a folha, obrigação, perfil ou data de análise mudar, gerar nova prévia.
5. Consultar o ledger da competência e a biblioteca de Dossiês contábeis. O ZIP contém memória JSON e Excel, PDF para revisão, fonte normalizada da folha e manifesto de integridade. A visibilidade do dossiê segue o contador emissor.
6. Para corrigir um lote, abrir o detalhe no ledger e registrar o estorno integral com referência e confirmação. Os documentos são históricos. Revisar o fechamento e gerar outra prévia antes de substituir um lote. Não existe compensação, restituição, PER/DCOMP ou transmissão nesta operação.

## Entradas e cálculo

O servidor reconstrói a obrigação T29 contra a folha T24 e as provisões atuais sob trava. A conta do contador recebe o agregado e as referências da revisão, sem acesso à relação nominal de empregados. O cliente não define tenant, saldo, principal ou juros. A prévia usa o contrato estrito de tax/payroll_recovery.py.

- A vigência da política precisa cobrir a competência inteira. O revisor fornece as referências da base legal e do FAP, o RAT em pontos-base e o FAP em décimos de milésimo. FAP 1,0000 corresponde a 10000.
- A exclusão indenizatória exige código de vínculo, rubrica, valor e evidência. Exemplo de item de exclusions em JSON é `{"contract":"C","rubric":"R","amount":10000,"evidence":"parecer1"}`. Só aceitar parcelas documentadas efetivamente incluídas em additional, uma soma por vínculo. Rejeitar excesso, rubrica divergente, vínculo desconhecido ou repetido. Conferir a natureza com o contador. Não classificar pela descrição.
- O padrão conserva a CPP da folha. Preencher cprb_review apenas com parecer de enquadramento integral na transição de 2026 e conferência separada da CPRB. O perfil suportado considera 50% da alíquota patronal padrão de 20%, sem aplicar outra redução sobre uma folha já calculada a 10%. Não inferir elegibilidade por CNAE. Simples, substituição mista e apuração sobre a receita não fazem parte desse perfil.
- A base ordinária é recalculada por vínculo, respeitando o tipo de contratação e arredondamento da folha. Eventos extraordinários e diferenças coletivas permanecem pelos valores conciliados. O cálculo não altera segurado, FGTS, terceiros, retenções ou imposto de renda.
- payment é a alocação comprovada de CPP e RAT do estabelecimento, não o valor total da guia. O SHA-256 confere a integridade dos campos normalizados do extrato sintético. Para reproduzi-lo, remover proof_sha256 de payment e calcular SHA-256 sobre `json.dumps(payment, sort_keys=True, separators=(",", ":")).encode()`. Isso não autentica o banco. O parecer é obrigatório. Sem pagamento informado, a prévia aponta a lacuna e impede o lançamento. Valores acima do montante apurado exigem conciliação separada.
- Principal é o excesso positivo comprovado sobre o valor revisto. O motor federal T17 soma os meses intermediários e o percentual do mês final, sem juros no próprio mês do pagamento. A T32 seleciona explicitamente sicalc-2026-12-01-v1. A série anterior de novembro e seus resultados continuam reproduzíveis. Não extrapolar além de dezembro de 2026.

No cenário sintético com bruto de R$ 2.000,00, o encargo patronal original de R$ 460,00 passa a R$ 220,00. Com pagamento de R$ 460,00 em fevereiro, a projeção de março retorna R$ 240,00 de principal e R$ 2,40 de atualização. É uma simulação interna.

## Integridade e recuperação

POST em /v1/portal/cognitive/economy/payroll-recovery/{preview,post,reverse}. Compartilhar unit_id, environment e competence com a Central. Prévia recebe audit. Confirmação recebe o mesmo audit e selection com finding_id da prévia e review. Estorno recebe finding_id e review no nível superior. Todas as respostas monetárias têm natureza simulada.

A gravação usa o snapshot imutável da Central, os lançamentos por partidas dobradas T18 e o armazenamento documental T20 na mesma transação. Preserva a validação de XML para dossiês fiscais existentes. A origem previdenciária usa o hash de fontes/folha.json. Falha documental reverte também o lote. A repetição idêntica recupera o lançamento anterior. Uma competência admite um lote de INSS ativo. O fluxo T19 de liquidação continua fechado para INSS. A reversão funcional é feita por estorno, preservando o histórico. Após haver dados de INSS, manter o leitor T32 no ambiente mesmo ao desabilitar novas gravações.

## Fontes para revisão

- [Lei 14.973/2024, art. 1º, inclusão do art. 9º-A, II](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2024/lei/l14973.htm)
- [Previdência Social, Fator Acidentário de Prevenção](https://www.gov.br/previdencia/pt-br/assuntos/previdencia-social/saude-e-seguranca-do-trabalhador/fap)
- [Receita Federal, Solução de Consulta Cosit 126/2014, limites das verbas indenizatórias](https://normas.receita.fazenda.gov.br/sijut2consulta/anexoOutros.action?idArquivoBinario=33076)
- [Sicalc de 01/12/2026, página 4](https://www5.sefaz.mt.gov.br/documents/d/sefaz/selic-acumulada-12-2026-pdf)

## Evidência reproduzível

Em PostgreSQL isolado, executar tests/test_t32_recovery.py, regressão T15–T21 e T23–T31 e a jornada T32 de tests/e2e/portal.spec.js. O teste de navegador usa respostas controladas. Os testes HTTP e de aplicação exercitam PostgreSQL real, concorrência, estorno, arquivo e rollback. O lançamento fiscal real não integra o aceite interno.
