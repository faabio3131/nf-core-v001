# CURRENT — Checkpoint R0 — reconciliação dos 27 IDs na Master v4.2 — 17/12/2026

> Entrega D1 do R0. Reconciliação técnica individual dos 27 IDs históricos sem aceite (itens 33–59 do ledger), feita na main `10330c57b6c79394facbc438c8f7e11c73cfd436` em 17/12/2026 por auditor independente (Claude Code, sessão remota), somente leitura. Master v4.2 adotada pelo proprietário em 17/12/2026: `docs/NFCORE_V1_MASTER_V4_2_2026-12-17.md`. Nenhum ID é marcado como concluído por este checkpoint; o ledger recebe a classe e o bloco de cada item.

Caminhos Python citados abaixo são relativos a `src/kordena_fiscal/`, exceto os que começam por `scripts/`, `deploy/`, `tests/`, `docs/`, `portal/` ou `.github/`.

## Atualizações do R0 sobre a reconciliação

- **NFV1-P09-T04:** a diferença de RPO foi confirmada no repositório (dump diário local, sem cópia externa do banco, sem WAL). Pela determinação 8 do proprietário, a opção "aceitar RPO de 24 h" sai da mesa: a correção de backup passa a ser engenharia obrigatória do R1 (E3), com prova de restauração no R2 (C5). Detalhe em `docs/operations/NFCORE_V1_R0_OPERATIONS_RECORD_2026-12-17.md`, seção 4.
- **NFV1-P07-T01:** matriz aprovada pelo proprietário em 17/12/2026 em `docs/coverage/NFCORE_V1_LAUNCH_MATRIX_PROPOSAL_2026-12-17.md` (NFC-e completa na expansão como prioridade 1; Cajamar na matriz inicial condicionada à homologação, sem substituição e sem PDF municipal, lacunas mantidas; Santos, Salto e Louveira preservados). Continua aberto no ledger pela regra sequencial.
- **NFV1-P07-T02:** com NFC-e na expansão, o item E2 do R1 não é acionado; a prova real das células da matriz segue em H01.
- **NFV1-P09-T05, NFV1-P11-T01, NFV1-P11-T04, NFV1-P07-T03:** registros D3, D4 e D5 em `docs/operations/NFCORE_V1_R0_OPERATIONS_RECORD_2026-12-17.md`.
- **NFV1-P12-T01..T04:** matrizes D6 A–D na Master v4.2, seção 6.

## Critérios

- **A — Concluído com evidência suficiente:** existe código, existe teste e existe evidência de operação ou aceite (CI, registro datado, ensaio). Falta só registrar no ledger.
- **B — Implementado sem certificação suficiente:** o código e os testes existem, mas falta uma validação específica (em ambiente real, com evento real ou com decisão do dono). Nada a construir.
- **C — Implementação parcial ou ausente:** falta engenharia concreta, descrita abaixo.
- **D — Dependência externa:** só uma homologação oficial (SEFAZ, prefeitura, piloto) fecha o item.

## Reconciliação por ID

### NFV1-P05-T03 — Smoke autenticado do ambiente publicado
- **Requisito original:** liveness, readiness, login, recuperação de senha, bootstrap, onboarding de unidade, Worker e banco no ambiente publicado.
- **Implementação encontrada:** smoke de staging e produção, health do Worker, fluxo de recuperação.
- **Arquivos:** `scripts/ci/staging_smoke.sh`, `scripts/ci/production_smoke.sh`, `runtime/worker_health.py`, `tests/e2e/portal.spec.js`.
- **Testes:** Playwright do portal (141 na main), pytest de health.
- **Evidências de aceite:** checkpoint 18/10 (Railway): smoke, login/logout e recuperação comprovados, status PARTIAL_OPERATIONAL_CERTIFIED. Produção Contabo 06/12: saúde 4/4, smoke/HTTPS PASS, Web 92/92 aceita pelo dono. Ensaio de `605f0c8c` em 04/12 com Worker ONESHOT.
- **Lacuna efetiva:** falta um smoke da release atual que inclua o onboarding de unidade (POST) e um despacho real do Worker. O de 18/10 foi feito no Railway e a produção atual é Contabo.
- **Classificação:** **B**
- **Ação mínima:** rodar `scripts/ci/production_smoke.sh` (ou o ensaio) na próxima promoção com os dois passos que faltam e registrar o log.

### NFV1-P05-T04 — Jornada ponta a ponta depois do deploy
- **Requisito original:** login, unidade, configuração, jornada fiscal controlada, jornadas comerciais, RBAC, isolamento e recuperação no ambiente publicado.
- **Implementação encontrada:** toda a jornada Web, trial de 14 dias, RBAC e isolamento por tenant.
- **Arquivos:** `tests/e2e/portal.spec.js`, `tests/e2e/trial_durable.spec.js`, `tests/web/test_native_nfse_preparation_http.py`, `portal/trial.html`.
- **Testes:** 141 Playwright na CI da main, 127 na CI de produção.
- **Evidências de aceite:** #654 com 92/92 itens Web e aceite formal do dono em 06/12; trial verificado ao vivo em 09/11 (8 planos, tela de A1, 6 handlers fiscais).
- **Lacuna efetiva:** a parte comercial real depende de P08-T02, e a parte fiscal real depende de H01. A parte interna está feita.
- **Classificação:** **B**
- **Ação mínima:** nenhuma ação própria; fecha junto com P08-T02 (comercial) e H01 (fiscal).

### NFV1-P05-T05 — Ensaio de rollback
- **Requisito original:** voltar de versão sem destruir o estado canônico.
- **Implementação encontrada:** deploy por SHA de 40 caracteres, somente para frente, checkout limpo, coordenado com o Worker; rollback como commit novo com a árvore anterior, nunca restauração de banco.
- **Arquivos:** `deploy/contabo/deploy.sh`, `deploy/contabo/deploy-lib.sh`, `deploy/contabo/test-deploy.sh`, `deploy/contabo/restore-test.sh`.
- **Testes:** `deploy/contabo/test-deploy.sh`; workflow `.github/workflows/deploy-contabo-check.yml` (378 execuções, última com sucesso em 09/12).
- **Evidências de aceite:** ensaio de rollback em 04/12 para os digests originais com schema v23 preservado; rollback 3/3 na publicação de 06/12.
- **Lacuna efetiva:** nenhuma técnica. Só não está registrado no ledger.
- **Classificação:** **A**
- **Ação mínima:** registrar no ledger apontando para a promoção P0 de 04/12 e o histórico de 06/12.

### NFV1-P07-T01 — Matriz de lançamento
- **Requisito original:** fixar documento, UF, município, provedor, operações e ambiente (homologação ou produção) de cada célula do lançamento.
- **Implementação encontrada:** matrizes por região e o mecanismo de capacidade que liga e desliga células.
- **Arquivos:** `control_plane/capability.py`, `docs/coverage/NFCORE_SP22_OPERATION_READINESS_2026-11-12.json`, `docs/coverage/NFCORE_MG_W1_MUNICIPAL_CELLS_2026-11-11.json`, matriz T09 das 27 UFs.
- **Testes:** testes de capacidade e de guarda de canal (`tests/gateway/test_mg_nfse_channel_guard.py`).
- **Evidências de aceite:** nenhuma decisão do dono que diga "estas são as células do lançamento".
- **Lacuna efetiva:** decisão. Existem três matrizes (SP-22, MG-20, 27 UFs) e nenhuma está marcada como a matriz do lançamento.
- **Classificação:** **B** (falta decisão e documento, não código)
- **Ação mínima:** o dono escolhe as células do lançamento e isso vira um documento único. Essa escolha define se P07-T02 tem ou não engenharia a fazer.

### NFV1-P07-T02 — Canais de transmissão
- **Requisito original:** autenticação, timeout, requisição, normalização, rejeição, resultado desconhecido, consulta, reconciliação e observabilidade nos canais SEFAZ e prefeituras.
- **Implementação encontrada:** gateways de homologação da NFS-e Nacional e da SEFAZ SP (NF-e e NFC-e), seis drivers municipais (Barueri, Guarulhos/GISS, Jundiaí/GISS, Santana de Parnaíba/Simpliss, Osasco/RTC, Cajamar/GeisWeb), composição fiscal canônica com tratamento de resultado desconhecido.
- **Arquivos:** `runtime/canonical_fiscal_composition.py`, `gateway/nfse_nacional_homologation.py`, `gateway/sp4_municipal_canonical.py`, drivers em `gateway/`.
- **Testes:** suíte de gateway e contratos (parte dos 9.393 testes da main).
- **Evidências de aceite:** gateways compostos e ligados em produção, travados em homologação (`fiscal_production_activated=false`), verificado em 09/11. Nenhuma resposta oficial real (protocolo, cStat) encontrada; a issue #447 diz "homologação externa ainda não comprovada".
- **Lacuna efetiva:** a prova com respostas reais é H01. Engenharia só existe se a matriz de lançamento incluir células sem transporte: canal próprio de São Paulo capital (Paulistana só tem envelope de teste), PDFs municipais, recuperação de eventos e matrizes de regime (BH, Betim). Não encontrei modo de contingência offline da NF-e/NFC-e; precisa ser confirmado se entra no escopo.
- **Classificação:** **B** (engenharia condicional à matriz; prova real em H01)
- **Ação mínima:** depois da decisão de P07-T01, listar só as células escolhidas que não têm transporte e tratá-las como engenharia; o resto vai para H01.

### NFV1-P07-T03 — Segredos, assinatura, CSC e A1
- **Requisito original:** o sistema guarda só referências e material efêmero.
- **Implementação encontrada:** cofre A1 cifrado (AES-GCM), assinatura XMLDSig, recibo PKI.
- **Arquivos:** `vault/encrypted_a1.py`, `signing/nfe_xmldsig.py`, `gateway/nfse_receipt_pki.py`, `deploy/contabo/a1-vault-ops.py`.
- **Testes:** testes do cofre e da assinatura na suíte da main.
- **Evidências de aceite:** A1 real da SISTEM guardado cifrado; restauração isolada validada em 04/12 (AES-GCM, PKCS#12, impressão digital); chave de custódia separada (GPG no PC e USB).
- **Lacuna efetiva:** política de validação de longo prazo (LTV) dos recibos PKI está anotada como pendente; é documento, não risco de lançamento.
- **Classificação:** **A**
- **Ação mínima:** registrar no ledger e escrever uma linha de política LTV.

### NFV1-P07-T04 — Testes de contrato dos canais
- **Requisito original:** um provedor real satisfaz os contratos sem alterar o Core.
- **Implementação encontrada:** testes de contrato contra XSD e WSDL oficiais fixados.
- **Arquivos:** `tests/gateway/test_sp22_federal_nfse_channel.py`, `tests/gateway/test_mg_nfse_channel_guard.py`, validação XSD.
- **Testes:** rodam na CI; XSD da CI #18 com 10/10.
- **Evidências de aceite:** CI verde na main e nesta auditoria (fase 1).
- **Lacuna efetiva:** nenhuma técnica. Respostas reais pertencem a P10-T02 (H01).
- **Classificação:** **A**
- **Ação mínima:** registrar no ledger.

### NFV1-P08-T01 — Configurar o provedor de venda
- **Requisito original:** conta, KYC, produto, oferta, preço, webhook, segredo e callback HTTPS.
- **Implementação encontrada:** Cakto como canal de checkout autoritativo, webhook com assinatura HMAC, 8 ofertas (4 planos mensais e 4 anuais), catálogo v3, aquisição pública.
- **Arquivos:** `runtime/production_cakto_ingress.py`, `runtime/production_command_ingress.py`, `application/command_commercial.py`, `scripts/admin/bind_cakto_annual_offers.py`, `portal/checkout.html`.
- **Testes:** 11 arquivos de teste da Cakto, 2 de ingresso em produção, 1 de aquisição pública, 1 do Command comercial.
- **Evidências de aceite:** registro de 09/11 no `AGENTS.md`: webhook concluído (#387 em produção), checkout pago ligado (#391, #393, #395), 8 URLs de checkout distintas verificadas ao vivo em `/v1/commercial/offer`, `purchase_enabled=true`. Confirmado pelo dono em 17/12.
- **Lacuna efetiva:** nenhuma técnica. Faltava só o registro. O status do KYC na Cakto não aparece no repositório (a confirmar no painel).
- **Classificação:** **A**
- **Ação mínima:** registrar no ledger com os PRs e o registro de 09/11.

### NFV1-P08-T02 — Compra real controlada
- **Requisito original:** checkout, pagamento, webhook, compra, assinatura, claim, OWNER, ativação e login.
- **Implementação encontrada:** todo o encadeamento existe e está em produção (claim, fulfillment, página de claim).
- **Arquivos:** `application/commercial_claim.py`, `application/commercial_fulfillment.py`, `portal/claim.html`.
- **Testes:** 5 arquivos de claim, `tests/e2e/claim.spec.js` (6 PASS).
- **Evidências de aceite:** nenhuma compra real com claim registrada no repositório.
- **Lacuna efetiva:** uma compra real controlada, de ponta a ponta, com reembolso em seguida.
- **Classificação:** **B**
- **Ação mínima:** com autorização expressa do dono, uma compra do menor plano, conferir o claim e o login do OWNER, e reembolsar. Proibido nesta etapa.

### NFV1-P08-T03 — Ciclo de vida comercial
- **Requisito original:** renovação, atraso, recuperação, cancelamento, reembolso e chargeback.
- **Implementação encontrada:** ciclo de vida canônico implementado.
- **Arquivos:** `product/commercial_lifecycle.py`.
- **Testes:** `tests/application/test_p03_t05_canonical_lifecycle.py` e a suíte WEB-11.
- **Evidências de aceite:** testes com eventos simulados; nenhum evento real da Cakto registrado.
- **Lacuna efetiva:** validar com eventos reais ou de teste enviados pela própria Cakto.
- **Classificação:** **B**
- **Ação mínima:** usar o envio de evento de teste da Cakto (previsto no runbook WP-WEB-11) e, junto com P08-T02, o reembolso real.

### NFV1-P08-T04 — Conciliação com o provedor
- **Requisito original:** detectar divergência entre provedor e estado canônico.
- **Implementação encontrada:** serviço de conciliação e métrica de divergência.
- **Arquivos:** `application/cakto_reconciliation.py`.
- **Testes:** `tests/application/test_cl11_cakto_reconciliation.py`.
- **Evidências de aceite:** só teste; o harness CL-16A está pronto para validação real, mas não foi executado.
- **Lacuna efetiva:** rodar a conciliação contra a conta real. Não sei se a credencial de API da Cakto está configurada em produção (a confirmar).
- **Classificação:** **B**
- **Ação mínima:** depois de P08-T02, rodar `scripts/ci/commercial_channel_validation.py` e guardar o manifesto sanitizado.

### NFV1-P09-T04 — Backup e restauração
- **Requisito original:** retenção, frequência, RPO, RTO e ensaio de restauração.
- **Implementação encontrada:** backup diário com `pg_dump` e checksum, retenção de 7 dias, teste de restauração, backup do cofre A1.
- **Arquivos:** `deploy/contabo/backup.sh`, `deploy/contabo/restore-test.sh`, `deploy/contabo/a1-vault-ops.py`, `deploy/contabo/README.md`.
- **Testes:** 2 arquivos de teste de backup.
- **Evidências de aceite:** restauração descartável 56/56 tabelas e `pg_restore` completo sem erro em 04/12; checksum do dump (243 entradas) PASS em 06/12.
- **Lacuna efetiva:** o próprio README diz que a cópia fora do servidor (restic) e o timer do backup A1 são opcionais e não estão instalados nem testados; o RPO de 15 minutos depende de WAL, que não existe; hoje o RPO real é de cerca de 24 horas.
- **Classificação:** **B**
- **Ação mínima:** comprovar uma cópia fora do servidor e o timer do A1, ou o dono aceitar por escrito RPO de 24 horas para o lançamento.

### NFV1-P09-T05 — Runbooks
- **Requisito original:** deploy, rollback, restauração de banco, incidente de provedor, incidente de webhook, rotação de segredo, expiração de certificado, credencial comprometida, conciliação comercial e resultado fiscal desconhecido.
- **Implementação encontrada:** todos os temas cobertos.
- **Arquivos:** `docs/operations/WP_WEB_08_OPERABILITY_RUNBOOKS.md`, `docs/operations/NFCORE_PROMOTION_MAIN_TO_PRODUCTION_P0_2026-12-04.md`, `docs/operations/WP_WEB_11_CAKTO_RUNBOOK.md`, `docs/operations/NFV1_CONTABO_WINDOWS_EXISTING_ACCESS_RUNBOOK.md`.
- **Testes:** os procedimentos de deploy, rollback e restauração foram ensaiados em 04/12 e 06/12.
- **Evidências de aceite:** ensaios citados em P05-T05 e P09-T04.
- **Lacuna efetiva:** o WP-WEB-08 foi escrito na época do Railway; parte dos comandos precisa ser trocada pelos do Contabo.
- **Classificação:** **A**
- **Ação mínima:** consolidar os runbooks num índice único com os comandos do Contabo.

### NFV1-P10-T01 — Credenciais oficiais por célula
- **Requisito original:** certificado, CSC, credencial municipal e ambiente por célula.
- **Implementação encontrada:** cofre, upload de A1 pelo portal, prontidão de homologação.
- **Arquivos:** `runtime/homologation_readiness.py`, `vault/encrypted_a1.py`.
- **Testes:** testes de prontidão.
- **Evidências de aceite:** só o A1 da SISTEM guardado; nenhum CSC ou credencial municipal por célula registrado.
- **Lacuna efetiva:** obter e cadastrar as credenciais oficiais das células escolhidas.
- **Classificação:** **D** (H01)
- **Ação mínima:** fica dentro de H01, depois da matriz de P07-T01.

### NFV1-P10-T02 — Homologação oficial
- **Requisito original:** executar as operações da matriz de lançamento nos ambientes oficiais.
- **Implementação encontrada:** gateways prontos e travados em homologação.
- **Arquivos:** `docs/V2_15_NFSE_HOMOLOGATION_MATRIX.md`, `docs/V2_15_NFE_HOMOLOGATION_MATRIX.md`, `docs/V2_15_NFCE_HOMOLOGATION_MATRIX.md`.
- **Testes:** só sintéticos (issue #447: fixtures, SEFIN simulada, certificados sintéticos).
- **Evidências de aceite:** nenhuma. MG: 20/20 canais identificados, 0/20 homologados.
- **Lacuna efetiva:** a homologação inteira.
- **Classificação:** **D** (H01)
- **Ação mínima:** H01.

### NFV1-P10-T03 — Registro de provas oficiais
- **Requisito original:** livro de evidências por célula.
- **Implementação encontrada:** formato de evidência e matrizes V2.15.
- **Arquivos:** os mesmos de P10-T02.
- **Testes:** não se aplica.
- **Evidências de aceite:** nenhuma prova oficial.
- **Lacuna efetiva:** nasce junto com P10-T02.
- **Classificação:** **D** (H01)
- **Ação mínima:** H01.

### NFV1-P10-T04 — Piloto controlado
- **Requisito original:** allowlist, kill switch, escopo, monitoramento, conciliação e incidentes.
- **Implementação encontrada:** serviço de governança de piloto existe, mas nunca foi ligado ao fluxo.
- **Arquivos:** `runtime/controlled_pilots.py`.
- **Testes:** 2 arquivos de teste de piloto.
- **Evidências de aceite:** em 09/11 o dono abandonou o piloto B5 (#389 fechada) e escolheu o caminho do trial de 14 dias com A1 real em homologação.
- **Lacuna efetiva:** o piloto com cliente real, agora pelo caminho do trial.
- **Classificação:** **D** (H05)
- **Ação mínima:** H05. Registrar no ledger a decisão de 09/11.

### NFV1-P11-T01 — Ambiente de produção
- **Requisito original:** PostgreSQL, API, Worker, Portal, gerenciador de segredos, IAM e rede.
- **Implementação encontrada:** produção no Contabo com compose, Worker coordenado e cofre A1.
- **Arquivos:** `deploy/contabo/compose.prod.yml`, `runtime/config.py`, `runtime/production_gsm.py`.
- **Testes:** CI de produção #47659020906.
- **Evidências de aceite:** release #663 no ar desde 06/12, aceita pelo dono.
- **Lacuna efetiva:** os segredos estão em variáveis de ambiente mais o cofre cifrado; o Google Secret Manager de produção nunca foi inicializado (#387). Funciona, mas a decisão não está registrada. Os 5 audits de GSM em leitura falharam, coerente com isso.
- **Classificação:** **A**
- **Ação mínima:** registrar a decisão "segredos por ambiente mais cofre, sem GSM" e desligar ou ajustar o audit de GSM que sempre falha.

### NFV1-P11-T02 — Domínio e TLS
- **Requisito original:** domínio, TLS, redirecionamentos, hosts, CORS e proxy.
- **Implementação encontrada:** app.nfcore.com.br com HTTPS e origens permitidas.
- **Arquivos:** `deploy/contabo/*`, variável de origens públicas da aquisição.
- **Testes:** smoke de produção.
- **Evidências de aceite:** smoke/HTTPS PASS em 06/12.
- **Lacuna efetiva:** nenhuma.
- **Classificação:** **A**
- **Ação mínima:** registrar no ledger.

### NFV1-P11-T03 — Observabilidade e backup em produção
- **Requisito original:** observabilidade e backup como no staging.
- **Implementação encontrada:** backup sim (ver P09-T04). Alertas internos existem, mas só gravam em log.
- **Arquivos:** `runtime/alert_rules.py`, `observability/alerts.py`, `runtime/otel_trace_sink.py`.
- **Testes:** 1 arquivo de regras de alerta.
- **Evidências de aceite:** nenhuma de alerta entregue fora do servidor.
- **Lacuna efetiva:** os compose do Contabo não configuram exportador OpenTelemetry nem destino de alerta. A conta Better Stack conectada tem um único monitor (google.com) e nenhum do NFCore. Se o servidor cair, ninguém é avisado.
- **Classificação:** **C**
- **Ação mínima (engenharia):** ligar a saída dos alertas existentes a um destino fora do servidor (e-mail, webhook ou ferramenta de incidentes) e criar um monitor externo de disponibilidade para app.nfcore.com.br. Não é preciso reescrever as regras de alerta, só entregá-las.

### NFV1-P11-T04 — Prontidão para promoção
- **Requisito original:** promover só revisão imutável certificada.
- **Implementação encontrada:** deploy por SHA de 40 caracteres com árvore idêntica e revisões OCI exatas.
- **Arquivos:** `deploy/contabo/deploy.sh`, `scripts/ci/verify_production_revision.py`, `scripts/ci/production_preflight.sh`.
- **Testes:** `.github/workflows/deploy-contabo-check.yml`.
- **Evidências de aceite:** promoções de 04/12 e 06/12 com configuração efetiva 3/3 hashes.
- **Lacuna efetiva:** nenhuma. O workflow `.github/workflows/promote-production.yml` nunca foi usado com sucesso (1 execução com falha em 09/11); o caminho real é o deploy por cron no Contabo.
- **Classificação:** **A**
- **Ação mínima:** registrar no ledger que o caminho oficial é o do Contabo e marcar o workflow antigo como fora de uso.

### NFV1-P12-T01 — Certificar prontidão funcional da emissão (matriz A)
- **Requisito original:** matriz A, fiscal.
- **Implementação encontrada:** runtime fiscal e venda nativa.
- **Arquivos:** `runtime/fiscal_runtime.py`, `tests/test_native_sale.py`.
- **Testes:** suíte fiscal da main.
- **Evidências de aceite:** internas (CI); nenhuma real.
- **Lacuna efetiva:** a matriz A escrita; a parte real é H01.
- **Classificação:** **B**
- **Ação mínima:** escrever a matriz A com o que já está comprovado internamente e apontar o restante para H01.

### NFV1-P12-T02 — Certificar paridade comercial (matriz B)
- **Requisito original:** matriz B, comercial.
- **Implementação encontrada:** prontidão comercial e testes E2E comerciais.
- **Arquivos:** `product/commercial_readiness.py`, `tests/product/test_commercial_e2e.py`.
- **Testes:** suíte comercial.
- **Evidências de aceite:** internas e verificação ao vivo de 09/11.
- **Lacuna efetiva:** as mesmas validações de P08-T02 a P08-T04, mais o documento.
- **Classificação:** **B**
- **Ação mínima:** fecha junto com P08-T02 a T04; escrever a matriz B.

### NFV1-P12-T03 — Certificar prontidão técnica (matriz C)
- **Requisito original:** segurança e plataforma.
- **Implementação encontrada:** CI completa, guarda de migrações, varredura de segredos, auditoria de dependências.
- **Arquivos:** `.github/workflows/ci.yml`, `scripts/ci/migration_guard.py`.
- **Testes:** CI #4095 da main.
- **Evidências de aceite:** CI #4095 e a fase 1 desta auditoria (pytest 9.393 sem falhas, mypy limpo, pip-audit limpo, varredura de segredos PASS).
- **Lacuna efetiva:** nenhuma técnica.
- **Classificação:** **A**
- **Ação mínima:** registrar no ledger apontando para os arquivos 01 e 06 deste pacote.

### NFV1-P12-T04 — Certificar prontidão operacional (matriz D)
- **Requisito original:** operação (alertas, restauração, runbooks).
- **Implementação encontrada:** regras de alerta, teste de restauração, runbooks.
- **Arquivos:** `runtime/alert_rules.py`, `deploy/contabo/restore-test.sh`, `docs/operations/WP_WEB_08_OPERABILITY_RUNBOOKS.md`.
- **Testes:** os de P09-T04 e P11-T03.
- **Evidências de aceite:** restauração e rollback comprovados; alerta fora do servidor não.
- **Lacuna efetiva:** depende do item de engenharia de P11-T03 e da decisão de backup de P09-T04.
- **Classificação:** **C** (bloqueado pela engenharia de P11-T03)
- **Ação mínima:** nenhuma engenharia própria; fecha quando P11-T03 e P09-T04 fecharem, com a matriz D escrita.

### NFV1-P12-T05 — Certificar prontidão comercial (matriz E)
- **Requisito original:** piloto, suporte, jurídico e canal.
- **Implementação encontrada:** trial, termos e canal Cakto prontos.
- **Arquivos:** `runtime/controlled_pilots.py`, páginas do portal.
- **Testes:** os de P10-T04.
- **Evidências de aceite:** nenhuma com cliente real.
- **Lacuna efetiva:** depende do piloto.
- **Classificação:** **D** (H05)
- **Ação mínima:** H05.

### NFV1-P12-T06 — Go/No-Go humano e promoção
- **Requisito original:** decisão PRODUCTION_APPROVED pelo dono e promoção.
- **Implementação encontrada:** mecanismo de promoção comprovado (04/12 a 06/12) com decisão humana por SHA.
- **Arquivos:** `scripts/ci/run_production_promotion.sh`, `deploy/contabo/deploy.sh`.
- **Testes:** os de P11-T04.
- **Evidências de aceite:** a release #663 foi promovida com aceite do dono em 06/12.
- **Lacuna efetiva:** a main atual (`10330c57`, com T33 e ERP) não está em produção; está 355 commits à frente. Falta o Go/No-Go dessa versão.
- **Classificação:** **B**
- **Ação mínima:** decisão do dono sobre promover a main atual, depois de fechar o achado F-01 (alinhamento de escopo, que esta reconciliação resolve se for aceita).

## Quadro resumo

| ID | Classe | Pendência real |
|---|---|---|
| P05-T03 | B | Certificação: smoke da release atual com onboarding e Worker |
| P05-T04 | B | Nenhuma própria (fecha com P08-T02 e H01) |
| P05-T05 | A | Documentação |
| P07-T01 | B | Documentação: decisão da matriz de lançamento |
| P07-T02 | B | Engenharia só condicional à matriz; prova real em H01 |
| P07-T03 | A | Documentação (inclui política LTV) |
| P07-T04 | A | Documentação |
| P08-T01 | A | Documentação |
| P08-T02 | B | Certificação: compra real controlada com reembolso |
| P08-T03 | B | Certificação: eventos de ciclo de vida da Cakto |
| P08-T04 | B | Certificação: conciliação contra a conta real |
| P09-T04 | B | Certificação: cópia fora do servidor ou aceite do RPO de 24 h |
| P09-T05 | A | Documentação: runbooks com comandos do Contabo |
| P10-T01 | D | H01 |
| P10-T02 | D | H01 |
| P10-T03 | D | H01 |
| P10-T04 | D | H05 |
| P11-T01 | A | Documentação: decisão de segredos sem GSM |
| P11-T02 | A | Documentação |
| P11-T03 | C | Engenharia: alertas fora do servidor e monitor externo |
| P11-T04 | A | Documentação |
| P12-T01 | B | Documentação: matriz A (parte real em H01) |
| P12-T02 | B | Documentação: matriz B (fecha com P08) |
| P12-T03 | A | Documentação |
| P12-T04 | C | Fecha com P11-T03 e P09-T04, mais matriz D |
| P12-T05 | D | H05 |
| P12-T06 | B | Certificação: Go/No-Go da main atual |

Contagem por classe: **A = 9, B = 11, C = 2, D = 5** (total 27).
