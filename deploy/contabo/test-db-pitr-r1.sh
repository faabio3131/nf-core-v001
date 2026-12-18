#!/usr/bin/env bash
# Teste ponta a ponta do R1 (backup cifrado + WAL + restauracao PITR isolada), 100% local:
# PostgreSQL 16 nativo descartavel, repositorio restic local (so em modo de teste), docker e curl
# simulados. Nao acessa rede, producao nem servicos externos.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PG_BIN="${NFCORE_PG_BIN:-/usr/lib/postgresql/16/bin}"
fail() { echo "TESTE_R1_FALHOU: $*" >&2; exit 1; }
[[ "$(id -u)" != 0 ]] || fail "rode como usuario comum (initdb recusa root)"
[[ -x "$PG_BIN/initdb" ]] || fail "PostgreSQL 16 ausente em $PG_BIN"
command -v restic >/dev/null || fail "restic ausente"

T="$(mktemp -d "${TMPDIR:-/tmp}/nfcore-r1-test.XXXXXXXX")"
SRC="$T/src"; SOCK="$T/sock"; PORT=55438
cleanup() {
  "$PG_BIN/pg_ctl" -D "$SRC" -m immediate stop >/dev/null 2>&1 || true
  [[ "$T" == "${TMPDIR:-/tmp}"/nfcore-r1-test.* ]] && rm -rf -- "$T"
}
trap cleanup EXIT
mkdir -m 0700 "$SOCK" "$T/bin" "$T/spool" "$T/base" "$T/dump" "$T/state" "$T/work"

# archive_command real do overlay de producao, so com o caminho do spool trocado.
ARCHIVE_CMD="$(python3 - "$HERE/compose.db-wal-archive.opt-in.yml" <<'PY'
import sys
lines = open(sys.argv[1], encoding="utf-8").read().splitlines()
start = next(i for i, line in enumerate(lines) if line.strip() == "- >-")
indent = len(lines[start + 1]) - len(lines[start + 1].lstrip())
block = []
for line in lines[start + 1:]:
    if not line.strip() or len(line) - len(line.lstrip()) < indent:
        break
    block.append(line.strip())
text = " ".join(block)
assert text.startswith("archive_command="), text
print(text.split("=", 1)[1])
PY
)"
ARCHIVE_CMD="${ARCHIVE_CMD//\/var\/lib\/postgresql\/wal-archive/$T/spool}"

"$PG_BIN/initdb" -D "$SRC" -U nfcore --auth=trust >/dev/null
cat >> "$SRC/postgresql.conf" <<CONF
listen_addresses = ''
port = $PORT
unix_socket_directories = '$SOCK'
wal_level = replica
archive_mode = on
archive_timeout = 300
archive_command = '${ARCHIVE_CMD//\'/\'\'}'
CONF
"$PG_BIN/pg_ctl" -D "$SRC" -l "$T/src.log" -w start >/dev/null
export PGHOST="$SOCK" PGPORT="$PORT"
P() { "$PG_BIN/psql" -U nfcore -d "${2:-nfcore}" -v ON_ERROR_STOP=1 -Atqc "$1"; }
P "create database nfcore" postgres
P "create table fm_schema_migrations (version int primary key)"
P "insert into fm_schema_migrations values (21),(22),(23)"
P "create table r1_sentinel (id int primary key, v text not null)"
P "insert into r1_sentinel values (1,'base')"

# docker simulado: "docker exec [-i] nfcore-db CMD..." roda CMD no cluster de teste.
cat > "$T/bin/docker" <<SHIM
#!/usr/bin/env bash
[[ "\$1" == exec ]] || { echo "docker simulado: so 'exec'" >&2; exit 97; }
shift; [[ "\$1" == -i ]] && shift
[[ "\$1" == nfcore-db ]] || { echo "docker simulado: container inesperado" >&2; exit 97; }
shift; exec "\$@"
SHIM
# curl simulado: registra a URL chamada, sem rede.
cat > "$T/bin/curl" <<SHIM
#!/usr/bin/env bash
printf '%s\n' "\${@: -1}" >> "$T/curl-calls"
SHIM
chmod +x "$T/bin/docker" "$T/bin/curl"
export PATH="$T/bin:$PG_BIN:$PATH"

export NFCORE_R1_BASE_DIR="$T/base" NFCORE_R1_WAL_SPOOL="$T/spool" NFCORE_BACKUP_DIR="$T/dump"
export NFCORE_R1_STATE_DIR="$T/state" NFCORE_RESTORE_WORKDIR="$T/work" NFCORE_RESTORE_RUNTIME=native
export RESTIC_REPOSITORY="$T/repo" RESTIC_PASSWORD_FILE="$T/restic.pass" RESTIC_CACHE_DIR="$T/cache"
export NFCORE_HEARTBEAT_WAL_SHIP_URL="https://hb.invalid/wal-token-123"
head -c 32 /dev/urandom | base64 > "$RESTIC_PASSWORD_FILE"; chmod 0644 "$RESTIC_PASSWORD_FILE"
B="$HERE/db-r1-backup.sh"; R="$HERE/db-restore-rehearsal.sh"
OUT="$T/out.log"

# 1. Travas: repositorio local, senha em variavel, permissao e init sem autorizacao.
bash "$B" dump-ship >"$OUT" 2>&1 && fail "aceitou repositorio local fora do modo de teste"
grep -q RESTIC_REPOSITORY_precisa_ser_remoto "$OUT" || fail "mensagem de repositorio remoto"
export NFCORE_R1_TEST_MODE=1 NFCORE_R1_TEST_ALLOW_LOCAL_REPO=1
bash "$B" dump-ship >"$OUT" 2>&1 && fail "aceitou arquivo de senha 0644"
grep -q 'permissao_644' "$OUT" || fail "mensagem de permissao"
chmod 0600 "$RESTIC_PASSWORD_FILE"
RESTIC_PASSWORD=x bash "$B" dump-ship >"$OUT" 2>&1 && fail "aceitou RESTIC_PASSWORD"
bash "$B" init-repo >"$OUT" 2>&1 && fail "init-repo sem autorizacao"
NFCORE_R1_ACTIVATION_APPROVED=yes bash "$B" init-repo >"$OUT" 2>&1 || fail "init-repo autorizado"

# 2. Base, WAL e dump enviados ao repositorio cifrado.
bash "$B" base >"$OUT" 2>&1 || { cat "$OUT"; fail "base"; }
grep -q "OK base nfcore-base-" "$OUT" || fail "saida da base"
sleep 2; T1="$(P "select to_char(now() at time zone 'UTC','YYYY-MM-DD HH24:MI:SS')")+00"; sleep 2
P "insert into r1_sentinel values (2,'after-base')"
P "select pg_switch_wal()" >/dev/null
for _ in $(seq 1 30); do
  [[ "$(P "select coalesce(last_archived_wal,'') from pg_stat_archiver")" != "" ]] &&
    [[ "$(P "select failed_count from pg_stat_archiver")" == 0 ]] && break
  sleep 1
done
[[ "$(P "select failed_count from pg_stat_archiver")" == 0 ]] || fail "archive_command falhou"
ls "$T/spool"/*.gz >/dev/null 2>&1 || fail "spool sem WAL comprimido"
bash "$B" wal-ship >"$OUT" 2>&1 || { cat "$OUT"; fail "wal-ship"; }
grep -qx "https://hb.invalid/wal-token-123" "$T/curl-calls" || fail "heartbeat ok nao enviado"
pg_dump -U nfcore -d nfcore --format=custom > "$T/dump/nfcore-20261217-034500.dump"
(cd "$T/dump" && sha256sum nfcore-20261217-034500.dump > nfcore-20261217-034500.dump.sha256)
bash "$B" dump-ship >"$OUT" 2>&1 || { cat "$OUT"; fail "dump-ship"; }
bash "$B" prune >"$OUT" 2>&1 || { cat "$OUT"; fail "prune"; }
# Linha gravada depois do ultimo WAL arquivado: nao pode aparecer na restauracao.
P "insert into r1_sentinel values (3,'not-archived')"

# 3. Restauracao PITR completa (ate o fim do WAL enviado) em ambiente isolado.
NFCORE_RESTORE_EXPECT_SQL="select string_agg(v, ',' order by id) from r1_sentinel" \
NFCORE_RESTORE_EXPECT_VALUE="base,after-base" bash "$R" >"$OUT" 2>&1 || { cat "$OUT"; fail "restore"; }
grep -q "RESTORE_PITR_OK tabelas=2 producao=2 migracoes=3" "$OUT" || { cat "$OUT"; fail "saida restore"; }

# 4. Com duas bases, o alvo entre elas deve usar a antiga.
bash "$B" base >"$OUT" 2>&1 || { cat "$OUT"; fail "segunda base"; }
NFCORE_RESTORE_EXPECT_SQL="select string_agg(v, ',' order by id) from r1_sentinel" \
NFCORE_RESTORE_EXPECT_VALUE="base" bash "$R" --target-time "$T1" >"$OUT" 2>&1 ||
  { cat "$OUT"; fail "restore ponto no tempo"; }
grep -q "producao=nao_comparado_ponto_no_tempo" "$OUT" || fail "saida PITR"

NFCORE_RESTORE_EXPECT_VALUE="base" bash "$R" --target-time "2000-01-01 00:00:00+00" \
  >"$T/out-old-target.log" 2>&1 && fail "aceitou alvo sem base elegivel"
grep -q "base_anterior_ao_alvo_nao_confirmada" "$T/out-old-target.log" || fail "saida alvo sem base"

# 5. Falha de envio gera heartbeat /fail; nenhuma saida contem segredo ou caminho do repositorio.
NFCORE_R1_WAL_SPOOL="$T/vazio" bash "$B" wal-ship >"$T/out-fail.log" 2>&1 && fail "wal-ship sem spool"
grep -qx "https://hb.invalid/wal-token-123/fail" "$T/curl-calls" || fail "heartbeat /fail"
for f in "$OUT" "$T/out-fail.log"; do
  ! grep -q "wal-token-123" "$f" || fail "URL de heartbeat vazou na saida"
  ! grep -qF "$T/repo" "$f" || fail "repositorio vazou na saida"
  ! grep -qF "$(cat "$RESTIC_PASSWORD_FILE")" "$f" || fail "senha vazou na saida"
done
bash "$B" status | grep -q "last-restore-ok idade_s=" || fail "carimbo de restauracao"
[[ -z "$(find "$T/work" -mindepth 1 -maxdepth 1)" ]] || fail "ensaio deixou arquivos temporarios"
echo "TESTE_R1_PITR_OK"
