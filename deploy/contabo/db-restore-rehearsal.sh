#!/usr/bin/env bash
# NFCore V1 R1: ensaio de restauracao PITR em ambiente isolado, a partir do repositorio cifrado.
#
# Uso: db-restore-rehearsal.sh [--target-time "AAAA-MM-DD HH:MM:SS+00"]
# 1. baixa a base mais recente elegivel (anterior ao alvo explicito) e o WAL do restic;
# 2. confere o sha256 da base e sobe um PostgreSQL descartavel SEM REDE, que reaplica o WAL;
# 3. compara com producao somente por SELECT de contagem e mede o tempo total (RTO do ensaio).
# Runtime: NFCORE_RESTORE_RUNTIME=docker (padrao no servidor, --network none) ou native (testes/CI).
# Nunca escreve no banco de producao. Nao imprime segredos nem a saida do restic.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=deploy/contabo/r1-lib.sh
source "$HERE/r1-lib.sh"

DBC="${NFCORE_DBCONT:-nfcore-db}"; DBN="${NFCORE_DBNAME:-nfcore}"; DBU="${NFCORE_DBUSER:-nfcore}"
RHOST="${NFCORE_R1_RESTIC_HOST:-nfcore-prod}"
RUNTIME="${NFCORE_RESTORE_RUNTIME:-docker}"
WORK="${NFCORE_RESTORE_WORKDIR:-/var/tmp}"
PG_BIN="${NFCORE_PG_BIN:-/usr/lib/postgresql/16/bin}"
IMAGE="${NFCORE_RESTORE_IMAGE:-postgres:16-alpine}"
WAIT_S="${NFCORE_RESTORE_WAIT_S:-600}"
TARGET_TIME=""
if [[ "${1:-}" == "--target-time" ]]; then
  TARGET_TIME="${2:-}"
  [[ "$TARGET_TIME" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}\ [0-9]{2}:[0-9]{2}:[0-9]{2}(\+00|Z)?$ ]] ||
    { echo "uso: $0 [--target-time 'AAAA-MM-DD HH:MM:SS+00']" >&2; exit 2; }
elif [[ -n "${1:-}" ]]; then
  echo "uso: $0 [--target-time 'AAAA-MM-DD HH:MM:SS+00']" >&2; exit 2
fi

TMP=""; CID=""; NATIVE_DATA=""
cleanup() {
  if [[ -n "$CID" ]]; then docker rm -fv "$CID" >/dev/null 2>&1 || true; fi
  if [[ -n "$NATIVE_DATA" && -f "$NATIVE_DATA/postmaster.pid" ]]; then
    "$PG_BIN/pg_ctl" -D "$NATIVE_DATA" -m immediate stop >/dev/null 2>&1 || true
  fi
  if [[ -n "$TMP" && -d "$TMP" && "$TMP" == "$WORK"/nfcore-pitr.* ]]; then
    rm -rf -- "$TMP"
  fi
}

q_restored() {
  if [[ "$RUNTIME" == docker ]]; then
    docker exec "$CID" psql -U "$DBU" -d "$DBN" -Atqc "$1"
  else
    "$PG_BIN/psql" -h "$TMP/sock" -p "$PORT" -U "$DBU" -d "$DBN" -Atqc "$1"
  fi
}
q_prod() { docker exec "$DBC" psql -U "$DBU" -d "$DBN" -Atqc "$1"; }

rehearse() {
  local t0 base wal_dir nwal data q r p rm_ p_m replay rto
  trap cleanup EXIT  # roda no fim do subshell que executa o ensaio
  t0="$(date -u +%s)"
  r1_require_restic_env
  [[ "$RUNTIME" == docker || "$RUNTIME" == native ]] || r1_fail "runtime_invalido" || return 1
  mkdir -p "$WORK"
  TMP="$(mktemp -d "$WORK/nfcore-pitr.XXXXXXXX")"
  chmod 0700 "$TMP"

  local base_snapshot=latest
  if [[ -n "$TARGET_TIME" ]]; then
    # O timestamp do snapshot e posterior ao pg_basebackup; nao usar o nome da base.
    base_snapshot="$(
      restic --retry-lock 5m snapshots --host "$RHOST" --tag nfcore-db-base --json 2>/dev/null |
        python3 "$HERE/select-pitr-base.py" "$TARGET_TIME"
    )" || { r1_fail "base_anterior_ao_alvo_nao_confirmada"; return 1; }
  fi
  r1_restic restore_base --retry-lock 5m restore "$base_snapshot" --host "$RHOST" --tag nfcore-db-base \
    --target "$TMP/r-base"
  base="$(find "$TMP/r-base" -type f -name 'nfcore-base-*.tar.gz' | sort | tail -n 1)"
  [[ -n "$base" ]] || r1_fail "base_nao_encontrada_no_repositorio" || return 1
  (cd "$(dirname "$base")" && sha256sum -c --quiet "$(basename "$base").sha256") ||
    r1_fail "base_sha256_invalido" || return 1

  r1_restic restore_wal --retry-lock 5m restore latest --host "$RHOST" --tag nfcore-db-wal \
    --target "$TMP/r-wal"
  wal_dir="$(find "$TMP/r-wal" -type f -name '*.gz' -printf '%h\n' | sort -u | head -n 1)"
  [[ -n "$wal_dir" ]] || r1_fail "wal_nao_encontrado_no_repositorio" || return 1
  nwal="$(find "$wal_dir" -maxdepth 1 -type f -name '*.gz' | wc -l)"

  data="$TMP/data"
  mkdir -m 0700 "$data"
  tar -xzf "$base" -C "$data"
  rm -f -- "$data/postmaster.pid"
  touch "$data/recovery.signal"
  local wal_in_runtime="$wal_dir"
  [[ "$RUNTIME" == docker ]] && wal_in_runtime=/wal
  {
    echo "# NFCore R1 restore rehearsal (ambiente isolado)"
    echo "archive_mode = 'off'"
    echo "restore_command = 'gunzip -c $wal_in_runtime/%f.gz > %p'"
    echo "recovery_target_action = 'promote'"
    [[ -n "$TARGET_TIME" ]] && echo "recovery_target_time = '$TARGET_TIME'"
  } >> "$data/postgresql.auto.conf"

  if [[ "$RUNTIME" == docker ]]; then
    chown -R 70:70 "$data" "$wal_dir"
    CID="$(docker run -d --network none --pull=never --memory 1g --cpus 1 --pids-limit 256 \
      -v "$data:/var/lib/postgresql/data" -v "$wal_dir:/wal:ro" "$IMAGE")"
  else
    PORT="${NFCORE_RESTORE_PORT:-55439}"
    mkdir -m 0700 "$TMP/sock"
    NATIVE_DATA="$data"
    "$PG_BIN/pg_ctl" -D "$data" -l "$TMP/postgres.log" -w -t "$WAIT_S" \
      -o "-c listen_addresses='' -c unix_socket_directories='$TMP/sock' -p $PORT" start \
      >/dev/null || r1_fail "postgres_isolado_nao_subiu" || return 1
  fi

  local i ok=0
  for ((i = 0; i < WAIT_S; i += 2)); do
    if [[ "$(q_restored 'select pg_is_in_recovery()' 2>/dev/null || true)" == "f" ]]; then
      ok=1; break
    fi
    sleep 2
  done
  (( ok == 1 )) || r1_fail "recuperacao_nao_terminou_em_${WAIT_S}s" || return 1

  q="select count(*) from information_schema.tables where table_schema='public'"
  r="$(q_restored "$q")"
  rm_="$(q_restored "select count(*) from fm_schema_migrations" 2>/dev/null || echo na)"
  replay="$(q_restored "select coalesce(to_char(pg_last_xact_replay_timestamp() at time zone 'UTC','YYYY-MM-DD\"T\"HH24:MI:SS\"Z\"'),'nenhum')")"
  [[ "$r" =~ ^[0-9]+$ ]] && (( r > 0 )) || r1_fail "restaurado_sem_tabelas" || return 1
  if [[ -n "${NFCORE_RESTORE_EXPECT_SQL:-}" ]]; then
    [[ "$(q_restored "$NFCORE_RESTORE_EXPECT_SQL")" == "${NFCORE_RESTORE_EXPECT_VALUE:-}" ]] ||
      r1_fail "verificacao_esperada_divergente" || return 1
  fi
  if [[ -z "$TARGET_TIME" ]]; then
    p="$(q_prod "$q")"
    p_m="$(q_prod "select count(*) from fm_schema_migrations" 2>/dev/null || echo na)"
    [[ "$r" == "$p" ]] || r1_fail "tabelas_restauradas_${r}_producao_${p}" || return 1
    [[ "$rm_" == "$p_m" ]] || r1_fail "migracoes_restauradas_${rm_}_producao_${p_m}" || return 1
  else
    p="nao_comparado_ponto_no_tempo"
  fi
  rto=$(( $(date -u +%s) - t0 ))
  r1_stamp last-restore-ok
  r1_log "RESTORE_PITR_OK tabelas=$r producao=$p migracoes=$rm_ wal=$nwal replay=$replay rto_s=$rto"
}

STEP_RC=0
set +e; ( set -e; rehearse ); STEP_RC=$?; set -e
if (( STEP_RC == 0 )); then
  r1_heartbeat NFCORE_HEARTBEAT_RESTORE_URL ok
else
  r1_log "RESTORE_PITR_FALHOU" >&2
  r1_heartbeat NFCORE_HEARTBEAT_RESTORE_URL fail
fi
exit "$STEP_RC"
