#!/usr/bin/env python3
"""NFCore V1 R1: sonda operacional do host (somente leitura).

Verifica, a cada execucao (timer de 5 minutos, opt-in):
- banco (pg_isready) e arquivamento de WAL (pg_stat_archiver), quando habilitado;
- API (/health/ready) e os alertas internos ja calculados pelo runtime
  (``alert_candidates`` de /internal/metrics, regras de runtime/alert_rules.py);
- Portal e Worker (status e healthcheck dos containers; Worker ausente e informativo);
- execucao dos backups (dump diario, base, envio de WAL, envio cifrado, ensaio de restauracao);
- validade dos certificados TLS publicos;
- espaco livre em disco.

O resultado sai como uma linha JSON (so codigos, sem segredos) e, se configurado, vira um
heartbeat externo: sucesso na URL, problema na URL + "/fail". A URL do heartbeat fica so no
arquivo de ambiente 0600 e nunca e impressa. Nada aqui altera containers, banco ou arquivos.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

SEVERITY_ORDER = {"ok": 0, "info": 0, "warning": 1, "critical": 2}
HOUR = 3600
DAY = 24 * HOUR

Runner = Callable[[Sequence[str], float], tuple[int, str]]
TlsProbe = Callable[[str], float]
HeartbeatSender = Callable[[str], bool]

_API_READY = (
    "import json,urllib.request,urllib.error\n"
    "try:\n"
    "    r=urllib.request.urlopen('http://127.0.0.1:8080/health/ready',timeout=5)\n"
    "    c=r.status; b=r.read()\n"
    "except urllib.error.HTTPError as e:\n"
    "    c=e.code; b=e.read()\n"
    "try:\n"
    "    reason=json.loads(b).get('reason') or ''\n"
    "except Exception:\n"
    "    reason=''\n"
    "print(c); print(reason)\n"
)
_API_ALERTS = (
    "import json,urllib.request\n"
    "d=json.load(urllib.request.urlopen('http://127.0.0.1:8080/internal/metrics',timeout=5))\n"
    "print(json.dumps([{'code':c.get('code'),'severity':c.get('severity')}"
    " for c in d.get('alert_candidates',[])]))\n"
)
_SAFE = re.compile(r"[^a-z0-9_.-]+")


def _safe(text: object, limit: int = 60) -> str:
    """Reduz qualquer texto externo a um codigo curto sem dados sensiveis."""
    return _SAFE.sub("_", str(text).strip().lower())[:limit].strip("_") or "vazio"


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str
    detail: str = ""


@dataclass(frozen=True)
class ProbeConfig:
    db_container: str = "nfcore-db"
    db_name: str = "nfcore"
    db_user: str = "nfcore"
    api_container: str = "nfcore-api"
    portal_container: str = "nfcore-portal"
    worker_containers: tuple[str, ...] = ("nfcore-worker", "nfcore-bling-worker")
    tls_hosts: tuple[str, ...] = ("api.nfcore.com.br", "app.nfcore.com.br")
    tls_warning_days: int = 21
    tls_critical_days: int = 7
    dump_dir: str = "/opt/fm/backups/nfcore-diario"
    state_dir: str = "/var/lib/nfcore-r1"
    wal_enabled: bool = False
    offsite_enabled: bool = False
    disk_paths: tuple[str, ...] = ("/", "/opt/fm/backups")
    disk_warning_pct: float = 15.0
    disk_critical_pct: float = 5.0
    alert_dedup_window_seconds: int = 3600

    @classmethod
    def from_env(cls, env: dict[str, str]) -> ProbeConfig:
        def items(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
            raw = env.get(name)
            if raw is None:
                return default
            return tuple(part.strip() for part in raw.split(",") if part.strip())

        def parse_int(name: str, default: int) -> int:
            raw = env.get(name)
            if raw is None or not str(raw).strip():
                return default
            try:
                value = int(str(raw).strip())
            except ValueError as exc:
                raise ValueError(f"{name} deve ser inteiro valido") from exc
            if value < 0:
                raise ValueError(f"{name} nao pode ser negativo")
            return value

        def parse_pct(name: str, default: float) -> float:
            raw = env.get(name)
            if raw is None or not str(raw).strip():
                return default
            try:
                value = float(str(raw).strip())
            except ValueError as exc:
                raise ValueError(f"{name} deve ser percentual numerico valido") from exc
            if not math.isfinite(value) or value < 0.0 or value > 100.0:
                raise ValueError(f"{name} deve ser finito e estar entre 0 e 100")
            return value

        # TLS: dias restantes — quanto MENOR, maior a gravidade (ex.: warning=30, critical=7).
        tls_warn = parse_int("NFCORE_TLS_WARNING_DAYS", cls.tls_warning_days)
        tls_crit = parse_int("NFCORE_TLS_CRITICAL_DAYS", cls.tls_critical_days)
        if tls_crit >= tls_warn:
            raise ValueError(
                "NFCORE_TLS_CRITICAL_DAYS deve ser estritamente menor que NFCORE_TLS_WARNING_DAYS"
            )

        # Disco: o motor interno mede espaco LIVRE (disk_warning_pct=15.0, disk_critical_pct=5.0).
        # Aceita overrides explicitos de OCUPACAO (NFCORE_DISK_USED_*, ou legado NFCORE_DISK_*_PCT
        # como ocupacao quando informados: warning=80, critical=90 -> critical > warning) OU de
        # ESPACO LIVRE (NFCORE_DISK_FREE_*: warning=15, critical=5 -> critical < warning).
        used_keys = (
            "NFCORE_DISK_USED_WARNING_PCT",
            "NFCORE_DISK_USED_CRITICAL_PCT",
            "NFCORE_DISK_WARNING_PCT",
            "NFCORE_DISK_CRITICAL_PCT",
        )
        free_keys = ("NFCORE_DISK_FREE_WARNING_PCT", "NFCORE_DISK_FREE_CRITICAL_PCT")
        has_used = any(k in env for k in used_keys)
        has_free = any(k in env for k in free_keys)
        if has_used and has_free:
            raise ValueError(
                "nao misture NFCORE_DISK_USED_*/NFCORE_DISK_*_PCT com NFCORE_DISK_FREE_*"
            )

        if has_used:
            warn_key = (
                "NFCORE_DISK_USED_WARNING_PCT"
                if "NFCORE_DISK_USED_WARNING_PCT" in env
                else "NFCORE_DISK_WARNING_PCT"
            )
            crit_key = (
                "NFCORE_DISK_USED_CRITICAL_PCT"
                if "NFCORE_DISK_USED_CRITICAL_PCT" in env
                else "NFCORE_DISK_CRITICAL_PCT"
            )
            used_warn = parse_pct(warn_key, 100.0 - cls.disk_warning_pct)
            used_crit = parse_pct(crit_key, 100.0 - cls.disk_critical_pct)
            if used_crit <= used_warn:
                raise ValueError(
                    f"{crit_key} deve ser estritamente superior a {warn_key} (ocupacao %)"
                )
            disk_warn = round(100.0 - used_warn, 6)
            disk_crit = round(100.0 - used_crit, 6)
        elif has_free:
            disk_warn = parse_pct("NFCORE_DISK_FREE_WARNING_PCT", cls.disk_warning_pct)
            disk_crit = parse_pct("NFCORE_DISK_FREE_CRITICAL_PCT", cls.disk_critical_pct)
            if disk_crit >= disk_warn:
                raise ValueError(
                    "NFCORE_DISK_FREE_CRITICAL_PCT deve ser estritamente menor que "
                    "NFCORE_DISK_FREE_WARNING_PCT (espaco livre %)"
                )
        else:
            disk_warn = cls.disk_warning_pct
            disk_crit = cls.disk_critical_pct

        return cls(
            db_container=env.get("NFCORE_DBCONT", cls.db_container),
            db_name=env.get("NFCORE_DBNAME", cls.db_name),
            db_user=env.get("NFCORE_DBUSER", cls.db_user),
            api_container=env.get("NFCORE_API_CONTAINER", cls.api_container),
            portal_container=env.get("NFCORE_PORTAL_CONTAINER", cls.portal_container),
            worker_containers=items("NFCORE_WORKER_CONTAINERS", cls.worker_containers),
            tls_hosts=items("NFCORE_TLS_HOSTS", cls.tls_hosts),
            tls_warning_days=tls_warn,
            tls_critical_days=tls_crit,
            dump_dir=env.get("NFCORE_BACKUP_DIR", cls.dump_dir),
            state_dir=env.get("NFCORE_R1_STATE_DIR", cls.state_dir),
            wal_enabled=env.get("NFCORE_R1_WAL_ENABLED", "0") == "1",
            offsite_enabled=env.get("NFCORE_R1_OFFSITE_ENABLED", "0") == "1",
            disk_paths=items("NFCORE_DISK_PATHS", cls.disk_paths),
            disk_warning_pct=disk_warn,
            disk_critical_pct=disk_crit,
            alert_dedup_window_seconds=parse_int(
                "NFCORE_ALERT_DEDUP_WINDOW_SECONDS", cls.alert_dedup_window_seconds
            ),
        )


def default_runner(argv: Sequence[str], timeout: float) -> tuple[int, str]:
    try:
        done = subprocess.run(  # noqa: S603 - argv fixo, sem shell
            list(argv), capture_output=True, text=True, timeout=timeout, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return 127, ""
    return done.returncode, done.stdout


def default_tls_probe(host: str) -> float:
    """Devolve o epoch de expiracao do certificado apresentado por host:443."""
    context = ssl.create_default_context()
    with socket.create_connection((host, 443), timeout=10) as raw:
        with context.wrap_socket(raw, server_hostname=host) as tls:
            cert = tls.getpeercert()
    if not cert or "notAfter" not in cert:
        raise ssl.SSLError("certificado sem notAfter")
    return ssl.cert_time_to_seconds(str(cert["notAfter"]))


def default_heartbeat_sender(url: str, *, retries: int = 3, delay_s: float = 0.5) -> bool:
    for attempt in range(max(1, retries)):
        try:
            with urllib.request.urlopen(url, timeout=10) as response:  # noqa: S310 - https validado
                if 200 <= response.status < 300:
                    return True
        except OSError:
            pass
        if attempt + 1 < retries and delay_s > 0:
            time.sleep(delay_s)
    return False


class Probe:
    def __init__(
        self,
        config: ProbeConfig,
        *,
        runner: Runner = default_runner,
        tls_probe: TlsProbe = default_tls_probe,
        now: Callable[[], float] = time.time,
        disk_usage: Callable[[str], tuple[int, int, int]] = shutil.disk_usage,
    ) -> None:
        self.config = config
        self.run = runner
        self.tls_probe = tls_probe
        self.now = now
        self.disk_usage = disk_usage

    # --- banco -----------------------------------------------------------------------------
    def _psql(self, sql: str) -> tuple[int, str]:
        c = self.config
        return self.run(
            ["docker", "exec", c.db_container, "psql", "-U", c.db_user, "-d", c.db_name,
             "-Atqc", sql],
            15,
        )

    def check_database(self) -> list[Finding]:
        c = self.config
        rc, _ = self.run(
            ["docker", "exec", c.db_container, "pg_isready", "-U", c.db_user, "-d", c.db_name], 15
        )
        if rc != 0:
            return [Finding("db_unready", "critical")]
        findings = [Finding("db_ready", "ok")]
        if not c.wal_enabled:
            return findings
        rc, mode = self._psql("show archive_mode")
        if rc != 0 or mode.strip() != "on":
            return [*findings, Finding("wal_archive_off", "critical")]
        rc, out = self._psql(
            "select coalesce(extract(epoch from last_archived_time)::bigint,0),"
            "coalesce(extract(epoch from last_failed_time)::bigint,0) from pg_stat_archiver"
        )
        try:
            archived, failed = (int(part) for part in out.strip().split("|"))
        except ValueError:
            return [*findings, Finding("wal_archive_status_unavailable", "warning")]
        if failed > archived:
            findings.append(Finding("wal_archive_failing", "critical"))
        else:
            findings.append(Finding("wal_archive_ok", "ok"))
        return findings

    # --- API, alertas internos, Portal e Worker --------------------------------------------
    def check_api(self) -> list[Finding]:
        rc, out = self.run(
            ["docker", "exec", self.config.api_container, "python", "-c", _API_READY], 20
        )
        lines = out.strip().splitlines()
        if rc != 0 or not lines:
            return [Finding("api_unreachable", "critical")]
        if lines[0].strip() == "200":
            return [Finding("api_ready", "ok")]
        reason = lines[1] if len(lines) > 1 else ""
        return [Finding("api_not_ready", "critical", _safe(reason))]

    def check_internal_alerts(self) -> list[Finding]:
        rc, out = self.run(
            ["docker", "exec", self.config.api_container, "python", "-c", _API_ALERTS], 20
        )
        if rc != 0:
            return [Finding("internal_alerts_unavailable", "warning")]
        try:
            candidates = json.loads(out.strip() or "[]")
        except json.JSONDecodeError:
            return [Finding("internal_alerts_unavailable", "warning")]
        findings: list[Finding] = []
        for candidate in candidates if isinstance(candidates, list) else []:
            if not isinstance(candidate, dict):
                continue
            severity = "critical" if candidate.get("severity") == "critical" else "warning"
            findings.append(Finding(f"alert_{_safe(candidate.get('code'), 40)}", severity))
        return findings or [Finding("internal_alerts_none", "ok")]

    def _container(self, name: str) -> tuple[bool, str]:
        rc, out = self.run(
            ["docker", "inspect", "-f",
             "{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}",
             name],
            15,
        )
        return rc == 0, out.strip()

    def check_containers(self) -> list[Finding]:
        findings: list[Finding] = []
        exists, state = self._container(self.config.portal_container)
        if exists and state == "running healthy":
            findings.append(Finding("portal_healthy", "ok"))
        else:
            findings.append(Finding("portal_unhealthy", "critical", _safe(state or "ausente")))
        for name in self.config.worker_containers:
            exists, state = self._container(name)
            code = _safe(name, 40).replace("-", "_")
            if not exists:
                findings.append(Finding(f"{code}_not_deployed", "info"))
            elif state == "running healthy":
                findings.append(Finding(f"{code}_healthy", "ok"))
            else:
                findings.append(Finding(f"{code}_unhealthy", "critical", _safe(state)))
        return findings

    # --- backups -----------------------------------------------------------------------------
    def _age_of_newest(self, directory: str, pattern: str) -> float | None:
        files = list(Path(directory).glob(pattern))
        if not files:
            return None
        return self.now() - max(path.stat().st_mtime for path in files)

    def _stamp_age(self, name: str) -> float | None:
        try:
            raw = (Path(self.config.state_dir) / name).read_text(encoding="utf-8").strip()
            return self.now() - float(raw)
        except (OSError, ValueError):
            return None

    @staticmethod
    def _freshness(code: str, age: float | None, limit: float, severity: str) -> Finding:
        if age is None:
            return Finding(f"{code}_missing", severity)
        if age < -300:
            return Finding(f"{code}_clock_skew", "warning", f"adiantado_s={abs(age):.0f}")
        if age > limit:
            return Finding(f"{code}_stale", severity, f"idade_h={age / HOUR:.1f}")
        return Finding(f"{code}_fresh", "ok")

    def check_backups(self) -> list[Finding]:
        c = self.config
        findings = [
            self._freshness(
                "backup_dump_local", self._age_of_newest(c.dump_dir, "nfcore-*.dump"),
                26 * HOUR, "critical",
            )
        ]
        if c.wal_enabled:
            findings.append(
                self._freshness("wal_ship", self._stamp_age("last-wal-ship-ok"), 15 * 60,
                                "critical")
            )
        if c.offsite_enabled:
            findings += [
                self._freshness("backup_base", self._stamp_age("last-base-ok"), 26 * HOUR,
                                "critical"),
                self._freshness("backup_dump_offsite", self._stamp_age("last-dump-ship-ok"),
                                26 * HOUR, "critical"),
                self._freshness("backup_retention", self._stamp_age("last-prune-ok"),
                                26 * HOUR, "warning"),
                self._freshness("restore_rehearsal", self._stamp_age("last-restore-ok"),
                                8 * DAY, "warning"),
            ]
        return findings

    # --- TLS e disco ---------------------------------------------------------------------------
    def check_tls(self) -> list[Finding]:
        findings: list[Finding] = []
        for host in self.config.tls_hosts:
            code = "tls_" + _safe(host, 50).replace(".", "_").replace("-", "_")
            try:
                expires = self.tls_probe(host)
            except (OSError, ValueError):
                findings.append(Finding(f"{code}_unreachable", "critical"))
                continue
            days = (expires - self.now()) / DAY
            detail = f"dias={days:.0f}"
            if days <= self.config.tls_critical_days:
                findings.append(Finding(f"{code}_expiring", "critical", detail))
            elif days <= self.config.tls_warning_days:
                findings.append(Finding(f"{code}_expiring", "warning", detail))
            else:
                findings.append(Finding(f"{code}_valid", "ok", detail))
        return findings

    def check_disk(self) -> list[Finding]:
        findings: list[Finding] = []
        for path in self.config.disk_paths:
            name = path.strip("/")
            code = "disk_" + (_safe(name, 40).replace("/", "_") if name else "root")
            try:
                total, _used, free = self.disk_usage(path)
            except OSError:
                findings.append(Finding(f"{code}_unavailable", "warning"))
                continue
            pct = 100.0 * free / total if total else 0.0
            detail = f"livre_pct={pct:.1f}"
            if pct < self.config.disk_critical_pct:
                findings.append(Finding(f"{code}_low", "critical", detail))
            elif pct < self.config.disk_warning_pct:
                findings.append(Finding(f"{code}_low", "warning", detail))
            else:
                findings.append(Finding(f"{code}_ok", "ok", detail))
        return findings

    def run_all(self) -> list[Finding]:
        findings: list[Finding] = []
        for check in (self.check_database, self.check_api, self.check_internal_alerts,
                      self.check_containers, self.check_backups, self.check_tls,
                      self.check_disk):
            try:
                findings += check()
            except Exception as exc:  # noqa: BLE001 - a sonda nunca pode parar no meio
                findings.append(Finding(f"probe_error_{_safe(check.__name__, 30)}", "warning",
                                        _safe(type(exc).__name__)))
        return findings


def overall_status(findings: Sequence[Finding]) -> str:
    worst = max((SEVERITY_ORDER.get(f.severity, 2) for f in findings), default=0)
    return {0: "ok", 1: "warning", 2: "critical"}[worst]


def heartbeat_url(base: str, status: str) -> str | None:
    if not base.startswith("https://"):
        return None
    return base if status == "ok" else base.rstrip("/") + "/fail"



def _read_alert_state(state_file: Path) -> dict[str, object]:
    try:
        loaded = json.loads(state_file.read_text(encoding="utf-8"))
        return loaded if isinstance(loaded, dict) else {}
    except (OSError, ValueError):
        return {}


def evaluate_alert_dedup(
    state_dir: str,
    status: str,
    fingerprint: str,
    now_ts: int,
    dedup_window_seconds: int,
    *,
    destination: str | None = None,
) -> tuple[str, bool]:
    """Deduplica somente sinais aceitos pelo destinatario atual."""
    prev = _read_alert_state(Path(state_dir) / "last-ops-alert-state.json")
    if status == "ok":
        return ("recovered" if prev.get("status", "ok") != "ok" else "ok"), False
    sent = prev.get("delivered_at")
    if (
        destination is not None
        and prev.get("destination") == destination
        and prev.get("status") == status
        and prev.get("fingerprint") == fingerprint
        and isinstance(sent, int)
        and not isinstance(sent, bool)
        and 0 <= now_ts - sent < dedup_window_seconds
    ):
        return "ongoing_deduped", True
    return "new", False


def _write_alert_state(state_file: Path, state: dict[str, object]) -> None:
    tmp: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=state_file.parent, delete=False
        ) as out:
            tmp = Path(out.name)
            json.dump(state, out, ensure_ascii=False, sort_keys=True)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, state_file)
    except OSError:
        pass  # Nao suprime um novo envio pela ausencia do comprovante local.
    finally:
        if tmp is not None:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass


def main(
    argv: Sequence[str] | None = None,
    *,
    env: dict[str, str] | None = None,
    probe: Probe | None = None,
    sender: HeartbeatSender = default_heartbeat_sender,
) -> int:
    parser = argparse.ArgumentParser(description="Sonda operacional NFCore V1 R1 (somente leitura)")
    parser.add_argument("--no-heartbeat", action="store_true", help="nao envia heartbeat externo")
    args = parser.parse_args(argv)
    environment = dict(os.environ) if env is None else env
    probe = probe or Probe(ProbeConfig.from_env(environment))
    findings = probe.run_all()
    status = overall_status(findings)
    active_alerts = sorted(
        f"{f.severity}:{f.code}" for f in findings if SEVERITY_ORDER.get(f.severity, 2) > 0
    )
    alert_fingerprint = (
        hashlib.sha256("|".join(active_alerts).encode("utf-8")).hexdigest()[:16]
        if active_alerts
        else "ok"
    )
    now_ts = int(probe.now())
    hb = environment.get("NFCORE_HEARTBEAT_OPS_PROBE_URL", "")
    url = heartbeat_url(hb, status) if hb and not args.no_heartbeat else None
    destination = hashlib.sha256(url.encode("utf-8")).hexdigest() if url else None
    alert_state, suppress_duplicate = evaluate_alert_dedup(
        probe.config.state_dir,
        status,
        alert_fingerprint,
        now_ts,
        probe.config.alert_dedup_window_seconds,
        destination=destination,
    )
    report: dict[str, object] = {
        "status": status,
        "alert_fingerprint": alert_fingerprint,
        "alert_state": alert_state,
        "suppress_duplicate_alert": suppress_duplicate,
        "checked_at": now_ts,
        "findings": [asdict(f) for f in findings],
    }
    delivered = False
    if hb and not args.no_heartbeat:
        if url is None:
            report["heartbeat"] = "ignored_not_https"
        elif suppress_duplicate:
            report["heartbeat"] = "suppressed_dedup"
        else:
            try:
                delivered = sender(url)
            except (OSError, ValueError):
                delivered = False
            report["heartbeat"] = "sent" if delivered else "failed"
    if not suppress_duplicate:
        _write_alert_state(
            Path(probe.config.state_dir) / "last-ops-alert-state.json",
            {
                "status": status,
                "fingerprint": alert_fingerprint,
                "destination": destination,
                "delivered_at": now_ts if delivered else None,
            },
        )
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return SEVERITY_ORDER[status]


if __name__ == "__main__":
    sys.exit(main())
