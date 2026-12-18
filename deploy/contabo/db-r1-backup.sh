#!/usr/bin/env bash
# NFCore V1 R1: backup cifrado fora do servidor (restic) com RPO de ate 15 minutos.
#
# Uso: db-r1-backup.sh base|wal-ship|dump-ship|prune|daily|status|init-repo
#   base       pg_basebackup (tar+gzip+sha256) do nfcore-db e envio cifrado (tag nfcore-db-base)
#   wal-ship   envia o spool de WAL arquivado ao repositorio cifrado (tag nfcore-db-wal), a cada 5 min
#   dump-ship  envia o pg_dump diario mais recente do backup.sh (tag nfcore-db-dump)
#   prune      aplica a politica de retencao (forget --prune) e verifica 5% dos dados
#   daily      base + dump-ship + prune (timer diario)
#   status     mostra a idade dos ultimos envios (somente leitura, sem restic)
#   init-repo  cria o repositorio remoto; exige NFCORE_R1_ACTIVATION_APPROVED=yes
#
# Nao altera o backup.sh existente nem o deploy.sh. Nao imprime segredos nem saida do restic.
# Retencao: base 7 diarios + 4 semanais; WAL 2 dias de snapshots (cada um traz 8 dias de WAL);
#           dump 14 diarios + 8 semanais + 6 mensais.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=deploy/contabo/r1-lib.sh
source "$HERE/r1-lib.sh"

DBC="${NFCORE_DBCONT:-nfcore-db}"; DBN="${NFCORE_DBNAME:-nfcore}"; DBU="${NFCORE_DBUSER:-nfcore}"
BASE_DIR="${NFCORE_R1_BASE_DIR:-/opt/fm/backups/nfcore-base}"
SPOOL="${NFCORE_R1_WAL_SPOOL:-/opt/fm/backups/nfcore-wal-spool}"
DUMP_DIR="${NFCORE_BACKUP_DIR:-/opt/fm/backups/nfcore-diario}"
STATE="${NFCORE_R1_STATE_DIR:-/var/lib/nfcore-r1}"
RHOST="${NFCORE_R1_RESTIC_HOST:-nfcore-prod}"
KEEP_LOCAL_BASE="${NFCORE_R1_BASE_KEEP_LOCAL:-2}"
WAL_LOCAL_DAYS="${NFCORE_R1_WAL_LOCAL_DAYS:-8}"
RETRY_LOCK="${NFCORE_R1_RETRY_LOCK:-5m}"
umask 077

psql_prod() { docker exec "$DBC" psql -U "$DBU" -d "$DBN" -Atqc "$1"; }

cmd_base() {
  r1_require_restic_env
  [[ "$(psql_prod 'show archive_mode')" == "on" ]] || r1_fail "wal_archive_desligado_no_banco" || return 1
  mkdir -p "$BASE_DIR"
  local f tmp
  f="$BASE_DIR/nfcore-base-$(date -u +%Y%m%dT%H%M%SZ).tar.gz"
  tmp="$f.partial"
  if ! docker exec "$DBC" pg_basebackup -U "$DBU" -D - -Ft -X fetch -c fast | gzip -c > "$tmp"; then
    rm -f -- "$tmp"; r1_fail "pg_basebackup"; return 1
  fi
  gzip -t "$tmp" || { rm -f -- "$tmp"; r1_fail "base_gzip_invalido"; return 1; }
  local members
  members="$(tar -tzf "$tmp")"
  grep -qx 'PG_VERSION' <<<"$members" && grep -qx 'backup_label' <<<"$members" ||
    { rm -f -- "$tmp"; r1_fail "base_incompleta"; return 1; }
  mv -f -- "$tmp" "$f"
  (cd "$BASE_DIR" && sha256sum "$(basename "$f")" > "$(basename "$f").sha256")
  r1_restic base_backup --retry-lock "$RETRY_LOCK" backup --host "$RHOST" --tag nfcore-db-base \
    "$f" "$f.sha256"
  # Mantem localmente so as N bases mais recentes (as demais ficam no repositorio remoto).
  local old
  while IFS= read -r old; do
    [[ -n "$old" ]] && rm -f -- "$old" "$old.sha256"
  done < <(ls -1t "$BASE_DIR"/nfcore-base-*.tar.gz 2>/dev/null | tail -n +"$((KEEP_LOCAL_BASE + 1))")
  r1_stamp last-base-ok
  r1_log "OK base $(basename "$f") bytes $(stat -c %s "$f")"
}

cmd_wal_ship() {
  r1_require_restic_env
  mkdir -p "$STATE"
  exec 9>"$STATE/wal-ship.lock"
  flock -n 9 || { r1_log "wal-ship ja em execucao; pulando"; return 0; }
  [[ -d "$SPOOL" ]] || r1_fail "spool_ausente" || return 1
  local n
  n="$(find "$SPOOL" -maxdepth 1 -type f -name '*.gz' | wc -l)"
  (( n > 0 )) || r1_fail "spool_sem_wal_arquivado" || return 1
  r1_restic wal_backup --retry-lock "$RETRY_LOCK" backup --host "$RHOST" --tag nfcore-db-wal \
    --exclude '*.tmp' "$SPOOL"
  # So apaga do spool local o que ja passou do periodo local; o snapshot acima ja contem tudo.
  find "$SPOOL" -maxdepth 1 -type f -name '*.gz' -mtime +"$WAL_LOCAL_DAYS" -delete
  r1_stamp last-wal-ship-ok
  r1_log "OK wal-ship arquivos $n"
}

cmd_dump_ship() {
  r1_require_restic_env
  local d
  d="$(ls -1t "$DUMP_DIR"/nfcore-*.dump 2>/dev/null | head -n 1 || true)"
  [[ -n "$d" ]] || r1_fail "nenhum_dump_local" || return 1
  (cd "$DUMP_DIR" && sha256sum -c --quiet "$(basename "$d").sha256") ||
    r1_fail "dump_sha256_invalido" || return 1
  r1_restic dump_backup --retry-lock "$RETRY_LOCK" backup --host "$RHOST" --tag nfcore-db-dump \
    "$d" "$d.sha256"
  r1_stamp last-dump-ship-ok
  r1_log "OK dump-ship $(basename "$d")"
}

cmd_prune() {
  r1_require_restic_env
  r1_restic forget_base --retry-lock "$RETRY_LOCK" forget --host "$RHOST" --tag nfcore-db-base \
    --group-by host,tags --keep-daily 7 --keep-weekly 4 --prune
  r1_restic forget_wal --retry-lock "$RETRY_LOCK" forget --host "$RHOST" --tag nfcore-db-wal \
    --group-by host,tags --keep-within 2d --keep-last 1 --prune
  r1_restic forget_dump --retry-lock "$RETRY_LOCK" forget --host "$RHOST" --tag nfcore-db-dump \
    --group-by host,tags --keep-daily 14 --keep-weekly 8 --keep-monthly 6 --prune
  r1_restic check --retry-lock "$RETRY_LOCK" check --read-data-subset=5%
  r1_stamp last-prune-ok
  r1_log "OK prune"
}

cmd_status() {
  local name now
  now="$(date -u +%s)"
  for name in last-base-ok last-wal-ship-ok last-dump-ship-ok last-prune-ok last-restore-ok; do
    if [[ -s "$STATE/$name" ]]; then
      r1_log "$name idade_s=$(( now - $(cat "$STATE/$name") ))"
    else
      r1_log "$name nunca"
    fi
  done
}

cmd_init_repo() {
  [[ "${NFCORE_R1_ACTIVATION_APPROVED:-}" == "yes" ]] ||
    r1_fail "init-repo_exige_NFCORE_R1_ACTIVATION_APPROVED=yes_(autorizacao_do_proprietario)" || return 1
  r1_require_restic_env
  r1_restic init init
  r1_log "OK repositorio criado"
}

# Executa cada etapa num subshell com "set -e" efetivo (dentro de if/|| o bash ignoraria o -e).
STEP_RC=0
step() { set +e; ( set -e; "$@" ); STEP_RC=$?; set -e; }

main() {
  local c="${1:-}" rc=0
  case "$c" in
    base|wal-ship)
      local fn=cmd_base hb=NFCORE_HEARTBEAT_BASE_BACKUP_URL
      [[ "$c" == wal-ship ]] && { fn=cmd_wal_ship; hb=NFCORE_HEARTBEAT_WAL_SHIP_URL; }
      step "$fn"; rc=$STEP_RC ;;
    dump-ship) step cmd_dump_ship; rc=$STEP_RC ;;
    prune) step cmd_prune; rc=$STEP_RC ;;
    daily)
      local hb=NFCORE_HEARTBEAT_BASE_BACKUP_URL
      step cmd_base; (( STEP_RC == 0 )) || rc=1
      step cmd_dump_ship; (( STEP_RC == 0 )) || rc=1
      step cmd_prune; (( STEP_RC == 0 )) || rc=1 ;;
    status) cmd_status; return 0 ;;
    init-repo) step cmd_init_repo; return "$STEP_RC" ;;
    *) echo "uso: $0 base|wal-ship|dump-ship|prune|daily|status|init-repo" >&2; return 2 ;;
  esac
  if [[ -n "${hb:-}" ]]; then
    if (( rc == 0 )); then r1_heartbeat "$hb" ok; else r1_heartbeat "$hb" fail; fi
  fi
  (( rc == 0 )) || r1_log "FALHA etapa=$c"
  return "$rc"
}

main "$@"
