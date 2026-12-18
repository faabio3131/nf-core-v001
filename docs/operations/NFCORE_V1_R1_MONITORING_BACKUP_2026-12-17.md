# NFCore V1 — R1: monitoramento, alertas, backup cifrado e restauração (17/12/2026)

> **Estado: CONSTRUÍDO EM BRANCH, NÃO ATIVADO.** Código, testes e procedimentos estão na branch
> `feat/nfcore-v1-r1-ops-monitoring-backup`. Nenhum serviço externo foi criado, nenhum timer foi
> instalado no host e nada mudou em produção. A ativação exige autorização específica do Diretor
> (seção 7). Autorização de origem: aprovação do proprietário de 17/12/2026, item 4 (R1).

## 1. Princípios
- Reaproveita a infraestrutura existente: `backup.sh` (dump diário 03:45), `restore-test.sh`,
  `/health/ready`, `/internal/metrics` e as `alert_rules` do runtime. Nada disso foi alterado.
- `deploy.sh`, `deploy-lib.sh`, `install.sh` e `backup.sh` **não** referenciam o R1 (contrato testado).
- Serviços gratuitos: Better Stack (plano gratuito, 10 itens; o R1 usa 6) e um destino restic
  remoto gratuito ou já existente. Healthchecks.io (20 checks grátis) é a alternativa sem custo.
- Nenhum segredo no repositório: só nomes de variáveis nos `.example`; senha do restic sempre em
  arquivo `0600/0400`; URLs de heartbeat nunca são impressas.

## 2. Os 11 itens e onde estão
| # | Item | Arquivos | Teste |
|---|---|---|---|
| 1 | Monitoramento externo da API e do Portal | `deploy/monitoring/nfcore-external-monitors.json`, `scripts/ops/betterstack_monitors.py` | `tests/ops/test_r1_betterstack_spec.py` |
| 2 | Saúde do Worker e do banco | `deploy/contabo/ops-probe.py` (`check_database`, `check_containers`) | `tests/ops/test_r1_ops_probe.py` |
| 3 | Validade dos certificados TLS | monitores com `ssl_expiration=14` + `check_tls` da sonda (aviso ≤21 dias, crítico ≤7) | idem |
| 4 | Alertas de falhas operacionais | sonda → heartbeat `/fail`; `alert_candidates` de `/internal/metrics` viram `alert_<code>` | idem |
| 5 | Monitoramento da execução dos backups | carimbos em `/var/lib/nfcore-r1` + heartbeats `wal_ship`, `base_backup`, `restore_rehearsal`; `check_backups` | idem + `test-db-pitr-r1.sh` |
| 6 | Backup cifrado fora do servidor | `deploy/contabo/db-r1-backup.sh` + `r1-lib.sh` (restic, repositório só remoto) | `deploy/contabo/test-db-pitr-r1.sh` |
| 7 | RPO máximo de 15 minutos | overlay `compose.db-wal-archive.opt-in.yml` (`archive_timeout=300`) + `wal-ship` a cada 5 min | idem |
| 8 | Política de retenção e recuperação | `prune` (seção 4) | idem |
| 9 | Teste de restauração em ambiente isolado | `deploy/contabo/db-restore-rehearsal.sh` (`--network none`) | idem (modo nativo) |
| 10 | Documentação e procedimentos | este documento + `deploy/contabo/README.md` (seção R1) | — |
| 11 | Testes automatizados | `tests/ops/*`, passo de CI "R1 encrypted backup and isolated PITR rehearsal (local only)" | CI |

## 3. Arquitetura
```
nfcore-db (PostgreSQL 16)
  └─ archive_command (overlay opt-in) → /opt/fm/backups/nfcore-wal-spool/*.gz   (a cada ≤5 min)
db-r1-backup.sh wal-ship   (timer 5 min)  → restic tag nfcore-db-wal   → repositório remoto cifrado
db-r1-backup.sh daily      (timer 04:30)  → base (pg_basebackup -Ft -X fetch) + dump do backup.sh + prune + check 5%
db-restore-rehearsal.sh    (timer dom 05:00) → restic restore → PostgreSQL isolado sem rede → replay → contagens
ops-probe.py               (timer 5 min)  → banco, API, alertas internos, contêineres, backups, TLS, disco
Better Stack (gratuito): 2 monitores HTTP (API e Portal, com TLS e domínio) + 4 heartbeats
```
O repositório restic do R1 é separado do repositório do cofre A1 (o script recusa usar o mesmo).

## 4. Política de retenção, RPO e janela de recuperação
| Tag | O que guarda | Retenção remota | Local |
|---|---|---|---|
| `nfcore-db-base` | backup base + sha256 | 7 diários + 4 semanais | 2 últimos |
| `nfcore-db-wal` | segmentos WAL comprimidos | últimos 2 dias + o mais recente | spool 8 dias |
| `nfcore-db-dump` | dump do `backup.sh` | 14 diários + 8 semanais + 6 mensais | 7 dias (backup.sh) |

- **RPO:** até ~10 min (5 min de `archive_timeout` + 5 min do envio). Meta aprovada: ≤15 min.
- **PITR:** qualquer instante dos últimos 7 dias (base diária + WAL), e restauração lógica por dump
  até 6 meses.
- **Integridade:** `restic check --read-data-subset=5%` diário; o ensaio semanal comprova a restauração real.
- **RTO:** medido em cada ensaio (`rto_s=` na saída). Será registrado no primeiro ensaio autorizado no host.

## 5. Procedimentos
### 5.1 Ensaio de restauração (rotina ou manual)
```
sudo /opt/fm/nfcore/src/deploy/contabo/db-restore-rehearsal.sh
```
Saída esperada: `RESTORE_PITR_OK tabelas=… producao=… migracoes=… wal=… replay=… rto_s=…`.
Tudo roda num contêiner `postgres:16-alpine` sem rede e com 1 GB, apagado no fim. Produção só é
lida (`SELECT` de contagens).

### 5.2 PITR até um instante
`db-restore-rehearsal.sh --target-time '2026-12-20 17:05:00+00'` (horário em UTC; 14:05 de Brasília). O resultado fica no ambiente
isolado. **Restaurar sobre produção não é automático:** exige decisão do Diretor, parada do deploy
(`flock /tmp/nfcore-deploy.lock`), backup novo do estado atual e o runbook de cutover existente.

### 5.3 Restauração por dump (falha lógica)
Usa o `restore-test.sh`/`deploy-lib.sh` existentes com um dump restaurado de `nfcore-db-dump`.

### 5.4 Runbook de alertas
| Alerta | Primeira ação |
|---|---|
| Monitor API/Portal fora, `api_*`, `portal_unhealthy` | `docker compose ps`; `tail /opt/fm/nfcore/deploy.log`; `/health/ready` local |
| `db_unready` | `pg_isready`; espaço em disco; logs do `nfcore-db` |
| `wal_archive_*`, `wal_ship` / heartbeat wal_ship | `pg_stat_archiver` (falhas), espaço do spool, `db-r1-backup.sh status` |
| `backup_*` / heartbeat base_backup | `journalctl -u nfcore-db-r1-daily`; acesso ao destino remoto |
| heartbeat restore_rehearsal | `journalctl -u nfcore-db-restore-rehearsal`; não ignorar 2 semanas seguidas |
| `tls_*` | renovação do certificado no proxy reverso existente |
| `disk_*` | retenção local, imagens Docker antigas |
| `alert_<code>` | regra de alerta interna do runtime com o mesmo código |

## 6. Limites conhecidos
- O modo Docker do ensaio (`--network none`) não foi executado aqui (sem daemon); o modo nativo foi
  testado ponta a ponta. O primeiro ensaio autorizado no host fecha essa lacuna.
- Ativar o WAL exige recriar o `nfcore-db` **uma vez** com o overlay (reinício curto do banco).
- Better Stack gratuito alerta por e-mail; telefone/SMS seriam pagos e não estão previstos.

## 7. Ativação (somente com autorização específica do Diretor)
1. Escolher o destino remoto gratuito ou existente (ex.: Backblaze B2 10 GB grátis, ou servidor SFTP já contratado) e criar a credencial.
2. Gerar a senha do restic em `/etc/nfcore/db-r1-restic.pass` (`0400`), com cópia de custódia fora do servidor.
3. `NFCORE_R1_ACTIVATION_APPROVED=yes db-r1-backup.sh init-repo`.
4. Criar `/opt/fm/backups/nfcore-wal-spool` (dono uid 70, `0700`).
5. Incluir `compose.db-wal-archive.opt-in.yml` no Compose efetivo e recriar o `nfcore-db` uma vez, numa janela com o deploy pausado e backup recente.
6. Copiar `db-r1-backup.env.example`/`ops-probe.env.example` para `/etc/nfcore/` e ligar `NFCORE_R1_WAL_ENABLED=1` e `NFCORE_R1_OFFSITE_ENABLED=1`.
7. `NFCORE_R1_EXTERNAL_ACTIVATION_APPROVED=yes BETTERSTACK_API_TOKEN=… betterstack_monitors.py apply --owner-authorized`.
8. Instalar as unidades `*.example` do systemd, rodar `daily` e um ensaio manual, e registrar o RTO.

Antes do passo 7, `python scripts/ops/betterstack_monitors.py plan` mostra o que será criado sem usar rede.

---

## Hardening V2 Pré-CI (18/12/2026)

- **Limites de disco e TLS (`deploy/contabo/ops-probe.py`):**
  - **Disco (ocupação %):** `NFCORE_DISK_USED_WARNING_PCT` / `NFCORE_DISK_USED_CRITICAL_PCT` (e alias `NFCORE_DISK_WARNING_PCT` / `NFCORE_DISK_CRITICAL_PCT`) exigem `critical > warning` (ex.: warning `80%`, critical `90%`) e convertem deterministicamente para espaço livre (`100 - used`), preservando o default interno da sonda (`15%` livre = `85%` ocupação; `5%` livre = `95%` ocupação).
  - **Disco (espaço livre %):** `NFCORE_DISK_FREE_WARNING_PCT` / `NFCORE_DISK_FREE_CRITICAL_PCT` exigem `critical < warning` (ex.: `15%` / `5%`). Misturar variáveis de ocupação e espaço livre, bem como limites iguais, negativos, `> 100`, `NaN`, `Inf` ou não numéricos, falha fechado (`ValueError`).
  - **TLS (dias restantes):** `NFCORE_TLS_WARNING_DAYS` / `NFCORE_TLS_CRITICAL_DAYS` exigem `0 <= critical < warning` (ex.: warning `30` dias, critical `7` dias).
- **Entrega externa e deduplicação:** a arquitetura canônica externa da PR `#706` utiliza Better Stack (`deploy/monitoring/nfcore-external-monitors.json` + `scripts/ops/betterstack_monitors.py`, com 2 monitores HTTP + 4 heartbeats `/fail` e `confirmation_period: 60s`). `ops-probe.py` agora inclui retry controlado (3 tentativas) em `default_heartbeat_sender`, detecção de `clock_skew` em carimbos futuros (`age < -300s`) e `alert_fingerprint` determinístico no relatório JSON para correlação/deduplicação e detecção de recuperação.
- **Ativação externa:** permanece opt-in (`NFCORE_R1_EXTERNAL_ACTIVATION_APPROVED=yes`) sem alteração em produção.

## Hardening V3 — Deduplicacao Operacional de Alertas (2026-12-18)

- `ops-probe.py` persiste estado atomico em `<NFCORE_R1_STATE_DIR>/last-ops-alert-state.json` (com degradacao segura caso o diretorio nao exista ou seja somente leitura).
- Transicoes emitidas no JSON: `alert_state` em `ok | new | ongoing_deduped | recovered`, com `suppress_duplicate_alert` suprimindo envios repetidos de `/fail` dentro de `NFCORE_ALERT_DEDUP_WINDOW_SECONDS` (padrao `3600`s) e disparando ping de recuperacao ao retornar a `ok`.

A supressão só começa após o endpoint atual aceitar o envio. Falha, heartbeat
desligado, URL inválida, troca de destino ou estado antigo sem confirmação não
impedem nova tentativa. O estado armazena o hash do destino, nunca a URL.
Aceite HTTP não comprova a entrega final ao destinatário do Better Stack.

**Alvo PITR histórico:** com `--target-time`, só é elegível uma base cujo
envio ao Restic começou estritamente antes do alvo, depois de concluído o
`pg_basebackup`. Este é um limite conservador; sem base elegível o ensaio
falha. Sem alvo permanece `latest`. O PostgreSQL ainda precisa reaplicar WAL
contínuo até o alvo; o carimbo de envio não é prova de recuperabilidade.
O ensaio local/candidato não substitui a validação externa em R2/C5.
