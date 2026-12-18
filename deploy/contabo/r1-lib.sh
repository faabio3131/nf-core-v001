#!/usr/bin/env bash
# NFCore V1 R1: funcoes comuns dos scripts de backup/restauracao (sem segredos na saida).
# Este arquivo e carregado com "source"; nao executa nada sozinho.
# Regras: nenhum comando imprime URL de heartbeat, senha, repositorio restic ou saida do restic.

r1_log() { printf '%s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }
r1_fail() { r1_log "FALHA $*" >&2; return 1; }

# Valida o ambiente do restic sem imprimir valores.
# Producao: o repositorio precisa ser remoto (fora do servidor) e diferente do cofre A1.
# Teste: NFCORE_R1_TEST_MODE=1 e NFCORE_R1_TEST_ALLOW_LOCAL_REPO=1 liberam repositorio local.
r1_require_restic_env() {
  command -v restic >/dev/null 2>&1 || r1_fail "restic_ausente" || return 1
  local repo="${RESTIC_REPOSITORY:-}" pwf="${RESTIC_PASSWORD_FILE:-}"
  [[ -n "$repo" ]] || r1_fail "RESTIC_REPOSITORY_ausente" || return 1
  if [[ -n "${RESTIC_PASSWORD:-}" ]]; then
    r1_fail "RESTIC_PASSWORD_em_variavel_proibido_use_RESTIC_PASSWORD_FILE" || return 1
  fi
  case "$repo" in
    sftp:*|s3:*|b2:*|azure:*|gs:*|swift:*|rclone:*|rest:https://*) ;;
    *)
      if [[ "${NFCORE_R1_TEST_MODE:-0}" == "1" && "${NFCORE_R1_TEST_ALLOW_LOCAL_REPO:-0}" == "1" ]]; then
        :
      else
        r1_fail "RESTIC_REPOSITORY_precisa_ser_remoto" || return 1
      fi
      ;;
  esac
  if [[ -n "${NFCORE_A1_RESTIC_REPOSITORY:-}" && "$repo" == "${NFCORE_A1_RESTIC_REPOSITORY}" ]]; then
    r1_fail "repositorio_igual_ao_do_cofre_A1" || return 1
  fi
  [[ "$pwf" == /* ]] || r1_fail "RESTIC_PASSWORD_FILE_precisa_caminho_absoluto" || return 1
  [[ -f "$pwf" && -s "$pwf" ]] || r1_fail "RESTIC_PASSWORD_FILE_ausente_ou_vazio" || return 1
  local mode
  mode="$(stat -c '%a' "$pwf")"
  [[ "$mode" == "600" || "$mode" == "400" ]] || r1_fail "RESTIC_PASSWORD_FILE_permissao_${mode}_exige_600" || return 1
  return 0
}

# Executa o restic descartando a saida (pode conter caminhos do repositorio).
r1_restic() {
  local step="$1"; shift
  if restic --quiet "$@" >/dev/null 2>&1; then
    return 0
  fi
  r1_fail "restic_${step}"
}

# Heartbeat opcional: r1_heartbeat NOME_DA_VARIAVEL ok|fail
# A URL fica so no arquivo de ambiente (0600). Sem a variavel, nada e enviado.
r1_heartbeat() {
  local var="$1" status="$2" url
  url="${!var:-}"
  [[ -n "$url" ]] || return 0
  case "$url" in
    https://*) ;;
    *) r1_log "heartbeat_ignorado_url_nao_https var=$var"; return 0 ;;
  esac
  [[ "$status" == "ok" ]] || url="${url%/}/fail"
  if curl -fsS -m 10 --retry 3 -o /dev/null "$url" >/dev/null 2>&1; then
    r1_log "heartbeat_enviado var=$var status=$status"
  else
    r1_log "heartbeat_falhou var=$var status=$status"
  fi
  return 0
}

# Grava um carimbo de estado (epoch) lido pelo ops-probe.py.
r1_stamp() {
  local name="$1" dir="${NFCORE_R1_STATE_DIR:-/var/lib/nfcore-r1}"
  mkdir -p "$dir" && chmod 0750 "$dir"
  date -u +%s > "$dir/$name.tmp" && mv -f "$dir/$name.tmp" "$dir/$name"
}
