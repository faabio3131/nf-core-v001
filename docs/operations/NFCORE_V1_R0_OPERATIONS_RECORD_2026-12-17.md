# CURRENT — Registro operacional R0 da Master v4.2 — 17/12/2026

> Entregas documentais D3, D4 e D5 do R0, achado de RPO, opções de monitoramento externo sem custo e verificações específicas pendentes. Somente documentação. Nada aqui altera produção, Contabo, segredos, cron, timers ou monitores.

## 1. D3 — Índice de runbooks Contabo (NFV1-P09-T05)

| Assunto | Runbook vigente | Observação |
|---|---|---|
| Deploy, cron, congelamento, pausa | `deploy/contabo/README.md` | cron */5 com flock; arquivo de congelamento bloqueia o cron |
| Promoção main → production | `docs/operations/NFCORE_PROMOTION_MAIN_TO_PRODUCTION_P0_2026-12-04.md` | Etapa A/B; rollback por commit de avanço |
| Transição de schema v21 → v23 | `docs/operations/NFCORE_CONTABO_V21_V23_CUTOVER.md` | operação governada separada do cron |
| Remediação pós-deploy da Web | `docs/operations/NFCORE_WEB_POST_DEPLOY_REMEDIATION_2026-12-05.md` | |
| Acesso existente (Windows) e plano B | `docs/operations/NFV1_CONTABO_WINDOWS_EXISTING_ACCESS_RUNBOOK.md`, `docs/operations/NFV1_CONTABO_ACCESS_PLAN_B_2026-11-10.md`, `docs/operations/NFV1_PLAN_B_TEMPORARY_ADMIN_ACCESS_2026-11-11.md` | |
| Worker | `docs/operations/NFV1_CONTABO_WORKER_MIGRATION_2026-11-11.md` | Worker segue opt-in |
| A1 Vault, backup restic e N3 | `docs/operations/NFCORE_A1_PLAN_B_BOOTSTRAP_2026-11-13.md`, `docs/checkpoints/NFCORE_A1_N3_OPERATIONAL_READINESS_2026-11-13.md` | timer A1 é exemplo opt-in, não instalado |
| Backup, restore, RPO/RTO alvo | `docs/operations/WP_WEB_08_OPERABILITY_RUNBOOKS.md`, `deploy/contabo/backup.sh`, `deploy/contabo/restore-test.sh` | ver achado da seção 4 |
| Ativação fiscal | `docs/operations/WP_WEB_12_FISCAL_ACTIVATION_RUNBOOK.md` | só depois de H01 |
| Cakto | `docs/operations/WP_WEB_11_CAKTO_RUNBOOK.md` | eventos reais pertencem ao R3 |
| Provisionamento municipal | `docs/operations/CAJAMAR_GEISWEB_RUNTIME_PROVISIONING.md`, `docs/operations/OSASCO_WCF_RUNTIME_PROVISIONING.md`, `docs/operations/NFCORE_GUARULHOS_REVIEWED_GISS.md` | |

Lacuna registrada: os runbooks de RPO/RTO de `WP_WEB_08` foram escritos para a era Railway e precisam ser revistos para Contabo no R1, junto com a correção de backup.

## 2. D4 — Registro de decisão sobre segredos e promoção (NFV1-P11-T01, NFV1-P11-T04)

Fatos verificados no repositório e no GitHub em 17/12/2026:

- Os segredos de produção no Contabo estão em arquivo de ambiente privado do host e no cofre local cifrado (A1 Vault). A assinatura de webhook do Worker usa o cofre local sem Google Secret Manager (commit `351f4f4d`).
- O Google Secret Manager tem adapter implementado (`vault/google_secret_manager.py`), mas não foi inicializado no host. O workflow `.github/workflows/contabo-gsm-readonly-host-audit.yml` tem 5 execuções, todas com falha (última em 04/12/2026). O `.github/workflows/contabo-readonly-host-audit.yml` tem 9 execuções, a última com falha em 04/12/2026.
- O workflow `.github/workflows/promote-production.yml` tem 1 execução, com falha, em 09/11/2026. A promoção vigente (06/12/2026, #663) seguiu o runbook P0 por Etapa A/B, não esse workflow.

Decisão proposta para registro (aguarda aprovação do proprietário): para o V1, a autoridade de segredos é ambiente privado do host + cofre local cifrado, sem GSM; a promoção é pelo runbook P0 com aprovação específica; `.github/workflows/promote-production.yml` e as auditorias GSM ficam marcados como não usados no V1, sem remoção. Nenhum segredo, nome de variável sensível ou valor é registrado aqui.

## 3. D5 — Política de validação de longo prazo dos recibos (NFV1-P07-T03)

Proposta para aprovação: o NFCore guarda, para cada documento autorizado, o XML autorizado, o recibo da autoridade, a cadeia ICP-Brasil e as CRLs usadas na verificação no momento da autorização, com hash e data. A verificação posterior usa esse pacote, sem depender de a CRL continuar publicada. Implementação existente: `gateway/nfse_receipt_pki.py`, `vault/encrypted_a1.py`, `signing/nfe_xmldsig.py`. Se o pacote atual não guardar as CRLs da verificação, a complementação entra como engenharia na expansão, sem bloquear o lançamento.

## 4. Achado de RPO (determinação 8)

| Ponto | Previsto | Encontrado no repositório |
|---|---|---|
| RPO | 15 min (`docs/WP_WEB_08_CLOSURE_CERTIFICATION.md`, depois de WAL provisionado) | `pg_dump` diário às 03:45 e antes de cada deploy (`deploy/contabo/backup.sh`, `deploy/contabo/install.sh --cron`). Perda máxima de cerca de 24 h |
| Cópia fora do servidor | exigida antes de GO (`deploy/contabo/README.md`) | não existe para o banco; restic cobre só o A1 Vault e é opt-in, não instalado |
| Retenção | 7 diárias + 4 semanais | 7 dias, no mesmo disco da VPS |
| WAL/PITR | previsto | não configurado |

Conclusão: a diferença está **confirmada no repositório**. A confirmação no host depende da verificação somente leitura da seção 6. Pela determinação 8, a correção de backup é **engenharia obrigatória do R1**.

Observação: o ADR de ERP (`docs/ADR_NFCORE_ERP_001_UNIVERSAL_INTEGRATION_HUB.md`) propõe RPO ≤ 24 h. O R1 precisa fixar um único alvo; a recomendação é manter 15 min.

## 5. Monitoramento externo sem assinatura nova paga (determinação 7)

Fatos:

- `runtime/alert_rules.py` declara "no external delivery": os alertas internos não saem do servidor.
- A conta Better Stack já conectada tem 1 monitor (google.com) e nenhum do NFCore.

Opções gratuitas verificadas em 17/12/2026:

| Opção | Plano gratuito | Uso proposto |
|---|---|---|
| Better Stack (conta já existente) | checagem mínima de 3 min no plano gratuito ([docs](https://betterstack.com/docs/uptime/check-frequency/)) | monitor HTTP de `/health/ready` da API e do Portal, alerta por e-mail |
| Healthchecks.io Hobbyist | 20 checks, 100 registros por check ([preços](https://healthchecks.io/pricing)) | heartbeat do backup diário e do cron de deploy |
| UptimeRobot Free | 50 monitores, intervalo de 5 min; webhook só em planos pagos ([preços](https://uptimerobot.com/pricing/)) | alternativa ao Better Stack |

Recomendação para o R1: Better Stack gratuito para disponibilidade e Healthchecks.io gratuito para heartbeat de backup. Criar monitores é mudança externa e depende de autorização específica no R1.

## 6. Verificações específicas pendentes (determinação 12)

Somente leitura, feitas pelo proprietário, sem expor segredos:

- **Contabo:** SHA implantado e data do último deploy; containers e estado; pasta de backup (`ls -l`); timers e cron de backup; somente os nomes das variáveis ligadas a Cakto, OTEL e alertas.
- **Cakto:** situação do KYC; produtos e ofertas ativos; URL, eventos e códigos de entrega do webhook; existência de venda ou reembolso real; botão de evento de teste.
- **FM Command:** vínculo S2S ativo; algum evento de cobrança do NFCore.

Essas verificações não bloqueiam o R0. Elas alimentam R1 (Contabo), R2 (Contabo) e R3 (Cakto e Command).
