"""NFCore V1 R1: testes sinteticos da sonda operacional (sem docker, rede ou producao)."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "nfcore_r1_ops_probe",
    Path(__file__).resolve().parents[2] / "deploy/contabo/ops-probe.py",
)
assert SPEC is not None and SPEC.loader is not None
probe_mod = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = probe_mod  # dataclasses resolvem anotacoes pelo modulo
SPEC.loader.exec_module(probe_mod)

NOW = 1_800_000_000.0
DAY = 86_400


class FakeHost:
    """Simula docker/psql. Cada chave e um trecho do comando; o valor e (rc, stdout)."""

    def __init__(self, **overrides: tuple[int, str]) -> None:
        self.answers: dict[str, tuple[int, str]] = {
            "pg_isready": (0, ""),
            "show archive_mode": (0, "on\n"),
            "pg_stat_archiver": (0, f"{int(NOW) - 60}|0\n"),
            "/health/ready": (0, "200\nready\n"),
            "/internal/metrics": (0, "[]\n"),
            "inspect nfcore-portal": (0, "running healthy\n"),
            "inspect nfcore-worker": (1, ""),
            "inspect nfcore-bling-worker": (1, ""),
        }
        self.answers.update(overrides)
        self.calls: list[list[str]] = []

    def __call__(self, argv: Sequence[str], timeout: float) -> tuple[int, str]:
        self.calls.append(list(argv))
        text = " ".join(argv)
        if argv[1] == "inspect":
            text = "inspect " + argv[-1]
        for key, answer in self.answers.items():
            if key in text:
                return answer
        raise AssertionError(f"comando inesperado: {text}")


def _config(tmp_path: Path, **kwargs: object) -> object:
    dump = tmp_path / "dump"
    state = tmp_path / "state"
    dump.mkdir()
    state.mkdir()
    base = {
        "dump_dir": str(dump),
        "state_dir": str(state),
        "disk_paths": ("/",),
        "worker_containers": ("nfcore-worker", "nfcore-bling-worker"),
    }
    base.update(kwargs)
    return probe_mod.ProbeConfig(**base)


def _fresh_files(cfg: object) -> None:
    dump = Path(cfg.dump_dir) / "nfcore-20261217-034500.dump"
    dump.write_bytes(b"x")
    os.utime(dump, (NOW - 3600, NOW - 3600))
    for name in ("last-wal-ship-ok", "last-base-ok", "last-dump-ship-ok", "last-prune-ok",
                 "last-restore-ok"):
        (Path(cfg.state_dir) / name).write_text(str(int(NOW - 120)), encoding="utf-8")


def _probe(cfg: object, host: FakeHost, *, tls_days: float = 60, free_pct: float = 50):
    return probe_mod.Probe(
        cfg,
        runner=host,
        tls_probe=lambda _host: NOW + tls_days * DAY,
        now=lambda: NOW,
        disk_usage=lambda _p: (100, int(100 - free_pct), int(free_pct)),
    )


def _codes(findings: Sequence[object]) -> dict[str, str]:
    return {f.code: f.severity for f in findings}


def test_healthy_host_is_ok_and_absent_worker_is_only_informative(tmp_path: Path) -> None:
    cfg = _config(tmp_path, wal_enabled=True, offsite_enabled=True)
    _fresh_files(cfg)
    findings = _probe(cfg, FakeHost()).run_all()
    codes = _codes(findings)
    assert probe_mod.overall_status(findings) == "ok"
    assert codes["nfcore_worker_not_deployed"] == "info"
    assert codes["wal_archive_ok"] == "ok"
    assert codes["restore_rehearsal_fresh"] == "ok"
    assert codes["tls_api_nfcore_com_br_valid"] == "ok"


def test_probe_never_writes_or_restarts_anything(tmp_path: Path) -> None:
    cfg = _config(tmp_path, wal_enabled=True)
    _fresh_files(cfg)
    host = FakeHost()
    _probe(cfg, host).run_all()
    forbidden = {"restart", "stop", "rm", "kill", "up", "down", "run", "update", "pull"}
    for argv in host.calls:
        assert argv[0] == "docker"
        assert argv[1] in {"exec", "inspect"}
        assert not forbidden.intersection(argv[1:2])
        if "psql" in argv:
            sql = argv[-1].lower()
            assert sql.startswith(("select", "show"))


@pytest.mark.parametrize(
    ("override", "code"),
    [
        ({"pg_isready": (2, "")}, "db_unready"),
        ({"/health/ready": (0, "503\ndatabase_unreachable\n")}, "api_not_ready"),
        ({"/health/ready": (1, "")}, "api_unreachable"),
        ({"inspect nfcore-portal": (0, "running unhealthy\n")}, "portal_unhealthy"),
        ({"inspect nfcore-worker": (0, "running unhealthy\n")}, "nfcore_worker_unhealthy"),
        ({"show archive_mode": (0, "off\n")}, "wal_archive_off"),
        ({"pg_stat_archiver": (0, f"{int(NOW) - 900}|{int(NOW) - 60}\n")},
         "wal_archive_failing"),
    ],
)
def test_operational_failures_are_critical(
    tmp_path: Path, override: dict[str, tuple[int, str]], code: str
) -> None:
    cfg = _config(tmp_path, wal_enabled=True)
    _fresh_files(cfg)
    findings = _probe(cfg, FakeHost(**override)).run_all()
    assert _codes(findings)[code] == "critical"
    assert probe_mod.overall_status(findings) == "critical"


def test_internal_alert_candidates_reach_the_external_signal(tmp_path: Path) -> None:
    cfg = _config(tmp_path)
    _fresh_files(cfg)
    alerts = json.dumps([
        {"code": "worker_dead_letter", "severity": "critical"},
        {"code": "http_5xx", "severity": "warning"},
    ])
    codes = _codes(_probe(cfg, FakeHost(**{"/internal/metrics": (0, alerts)})).run_all())
    assert codes["alert_worker_dead_letter"] == "critical"
    assert codes["alert_http_5xx"] == "warning"


def test_api_reason_is_reduced_to_a_safe_code(tmp_path: Path) -> None:
    cfg = _config(tmp_path)
    _fresh_files(cfg)
    leak = "503\npostgresql://nfcore:SENHA@db/x token=abc\n"
    findings = _probe(cfg, FakeHost(**{"/health/ready": (0, leak)})).check_api()
    assert findings[0].code == "api_not_ready"
    assert "@" not in findings[0].detail and ":" not in findings[0].detail
    assert " " not in findings[0].detail and "=" not in findings[0].detail


@pytest.mark.parametrize(("days", "severity"), [(60, "ok"), (20, "warning"), (5, "critical")])
def test_tls_expiry_thresholds(tmp_path: Path, days: float, severity: str) -> None:
    cfg = _config(tmp_path, tls_hosts=("app.nfcore.com.br",))
    findings = _probe(cfg, FakeHost(), tls_days=days).check_tls()
    assert findings[0].severity == severity


def test_tls_unreachable_is_critical(tmp_path: Path) -> None:
    cfg = _config(tmp_path, tls_hosts=("api.nfcore.com.br",))

    def broken(_host: str) -> float:
        raise OSError("timeout")

    probe = probe_mod.Probe(cfg, runner=FakeHost(), tls_probe=broken, now=lambda: NOW)
    assert probe.check_tls()[0].code == "tls_api_nfcore_com_br_unreachable"


def test_missing_and_stale_backups(tmp_path: Path) -> None:
    cfg = _config(tmp_path, wal_enabled=True, offsite_enabled=True)
    codes = _codes(_probe(cfg, FakeHost()).check_backups())
    assert codes["backup_dump_local_missing"] == "critical"
    assert codes["wal_ship_missing"] == "critical"
    assert codes["restore_rehearsal_missing"] == "warning"
    _fresh_files(cfg)
    (Path(cfg.state_dir) / "last-wal-ship-ok").write_text(str(int(NOW - 1200)), encoding="utf-8")
    codes = _codes(_probe(cfg, FakeHost()).check_backups())
    assert codes["wal_ship_stale"] == "critical"  # mais de 15 min sem envio = RPO em risco


def test_offsite_checks_stay_off_until_activated(tmp_path: Path) -> None:
    cfg = _config(tmp_path)
    _fresh_files(cfg)
    codes = _codes(_probe(cfg, FakeHost()).check_backups())
    assert set(codes) == {"backup_dump_local_fresh"}


@pytest.mark.parametrize(("free", "severity"), [(50, "ok"), (10, "warning"), (3, "critical")])
def test_disk_thresholds(tmp_path: Path, free: float, severity: str) -> None:
    cfg = _config(tmp_path)
    assert _probe(cfg, FakeHost(), free_pct=free).check_disk()[0].severity == severity


def test_heartbeat_ok_fail_and_secret_never_printed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = _config(tmp_path)
    _fresh_files(cfg)
    sent: list[str] = []
    secret = "https://uptime.betterstack.com/api/v1/heartbeat/SEGREDO123"

    def sender(url: str) -> bool:
        sent.append(url)
        return True

    env = {"NFCORE_HEARTBEAT_OPS_PROBE_URL": secret}
    rc = probe_mod.main([], env=env, probe=_probe(cfg, FakeHost()), sender=sender)
    assert rc == 0 and sent == [secret]
    rc = probe_mod.main(
        [], env=env, probe=_probe(cfg, FakeHost(pg_isready=(2, ""))), sender=sender
    )
    assert rc == 2 and sent[-1] == secret + "/fail"
    out = capsys.readouterr().out
    assert "SEGREDO123" not in out
    assert json.loads(out.strip().splitlines()[-1])["heartbeat"] == "sent"


def test_heartbeat_requires_https_and_can_be_disabled(tmp_path: Path) -> None:
    cfg = _config(tmp_path)
    _fresh_files(cfg)
    sent: list[str] = []
    env = {"NFCORE_HEARTBEAT_OPS_PROBE_URL": "http://inseguro.invalid/x"}
    probe_mod.main([], env=env, probe=_probe(cfg, FakeHost()), sender=sent.append)
    probe_mod.main(
        ["--no-heartbeat"],
        env={"NFCORE_HEARTBEAT_OPS_PROBE_URL": "https://hb.invalid/x"},
        probe=_probe(cfg, FakeHost()),
        sender=sent.append,
    )
    assert sent == []


def test_config_from_env_defaults_and_overrides() -> None:
    cfg = probe_mod.ProbeConfig.from_env({})
    assert cfg.tls_hosts == ("api.nfcore.com.br", "app.nfcore.com.br")
    assert not cfg.wal_enabled and not cfg.offsite_enabled
    cfg = probe_mod.ProbeConfig.from_env(
        {"NFCORE_R1_WAL_ENABLED": "1", "NFCORE_WORKER_CONTAINERS": "", "NFCORE_TLS_HOSTS": "a.b"}
    )
    assert cfg.wal_enabled and cfg.worker_containers == () and cfg.tls_hosts == ("a.b",)


def test_future_backup_stamp_flags_clock_skew(tmp_path: Path) -> None:
    cfg = _config(tmp_path, wal_enabled=True)
    _fresh_files(cfg)
    (Path(cfg.state_dir) / "last-wal-ship-ok").write_text(str(int(NOW + 900)), encoding="utf-8")
    codes = _codes(_probe(cfg, FakeHost()).check_backups())
    assert codes["wal_ship_clock_skew"] == "warning"


def test_heartbeat_failure_reports_failed_and_dedup_fingerprint(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = _config(tmp_path)
    _fresh_files(cfg)
    secret = "https://uptime.betterstack.com/api/v1/heartbeat/SEGREDO_FALHA"
    rc = probe_mod.main(
        [],
        env={"NFCORE_HEARTBEAT_OPS_PROBE_URL": secret},
        probe=_probe(cfg, FakeHost()),
        sender=lambda _url: False,
    )
    assert rc == 0
    out = capsys.readouterr().out
    assert "SEGREDO_FALHA" not in out
    payload = json.loads(out.strip().splitlines()[-1])
    assert payload["heartbeat"] == "failed"
    assert payload["alert_fingerprint"] == "ok"


def test_run_all_isolates_unexpected_check_exception(tmp_path: Path) -> None:
    cfg = _config(tmp_path)
    _fresh_files(cfg)

    def boom(_path: str) -> tuple[int, int, int]:
        raise RuntimeError("disk probe boom")

    probe = probe_mod.Probe(
        cfg,
        runner=FakeHost(),
        tls_probe=lambda _h: NOW + 60 * 86400,
        now=lambda: NOW,
        disk_usage=boom,
    )
    codes = _codes(probe.run_all())
    assert codes["probe_error_check_disk"] == "warning"
    assert codes["db_ready"] == "ok"


def test_disk_used_thresholds_valid_rejected_and_classification(tmp_path: Path) -> None:
    # Ocupacao 80% warning / 90% critical -> aceito (equivale a 20% / 10% livre)
    cfg = probe_mod.ProbeConfig.from_env(
        {"NFCORE_DISK_WARNING_PCT": "80", "NFCORE_DISK_CRITICAL_PCT": "90"}
    )
    assert cfg.disk_warning_pct == 20.0 and cfg.disk_critical_pct == 10.0

    # Classificacao com 80%/90% ocupacao (25% livre=ok, 15% livre=warning, 5% livre=critical)
    base = _config(
        tmp_path,
        disk_warning_pct=cfg.disk_warning_pct,
        disk_critical_pct=cfg.disk_critical_pct,
    )
    assert _probe(base, FakeHost(), free_pct=25).check_disk()[0].severity == "ok"
    assert _probe(base, FakeHost(), free_pct=15).check_disk()[0].severity == "warning"
    assert _probe(base, FakeHost(), free_pct=5).check_disk()[0].severity == "critical"

    # Ocupacao invertida (90% warning, 80% critical) ou igual (80%/80%) -> rejeitada
    with pytest.raises(ValueError, match="estritamente superior"):
        probe_mod.ProbeConfig.from_env(
            {"NFCORE_DISK_WARNING_PCT": "90", "NFCORE_DISK_CRITICAL_PCT": "80"}
        )
    with pytest.raises(ValueError, match="estritamente superior"):
        probe_mod.ProbeConfig.from_env(
            {"NFCORE_DISK_USED_WARNING_PCT": "80", "NFCORE_DISK_USED_CRITICAL_PCT": "80"}
        )

    # Espaco livre explicito (15% warning, 5% critical -> aceito; 5%/15% -> rejeitado)
    cfg_free = probe_mod.ProbeConfig.from_env(
        {"NFCORE_DISK_FREE_WARNING_PCT": "15", "NFCORE_DISK_FREE_CRITICAL_PCT": "5"}
    )
    assert cfg_free.disk_warning_pct == 15.0 and cfg_free.disk_critical_pct == 5.0
    with pytest.raises(ValueError, match="estritamente menor"):
        probe_mod.ProbeConfig.from_env(
            {"NFCORE_DISK_FREE_WARNING_PCT": "5", "NFCORE_DISK_FREE_CRITICAL_PCT": "15"}
        )

    # Misturar USED e FREE -> rejeitado
    with pytest.raises(ValueError, match="nao misture"):
        probe_mod.ProbeConfig.from_env(
            {"NFCORE_DISK_USED_WARNING_PCT": "80", "NFCORE_DISK_FREE_CRITICAL_PCT": "5"}
        )


@pytest.mark.parametrize("bad", ["-1", "101", "nan", "inf", "-inf", "abc"])
def test_disk_invalid_numeric_values_are_rejected(bad: str) -> None:
    with pytest.raises(ValueError):
        probe_mod.ProbeConfig.from_env(
            {"NFCORE_DISK_WARNING_PCT": bad, "NFCORE_DISK_CRITICAL_PCT": "90"}
        )


def test_tls_threshold_invariants_are_validated() -> None:
    cfg = probe_mod.ProbeConfig.from_env(
        {"NFCORE_TLS_WARNING_DAYS": "30", "NFCORE_TLS_CRITICAL_DAYS": "7"}
    )
    assert cfg.tls_warning_days == 30 and cfg.tls_critical_days == 7
    with pytest.raises(ValueError, match="estritamente menor"):
        probe_mod.ProbeConfig.from_env(
            {"NFCORE_TLS_WARNING_DAYS": "7", "NFCORE_TLS_CRITICAL_DAYS": "30"}
        )
    with pytest.raises(ValueError, match="estritamente menor"):
        probe_mod.ProbeConfig.from_env(
            {"NFCORE_TLS_WARNING_DAYS": "7", "NFCORE_TLS_CRITICAL_DAYS": "7"}
        )
    with pytest.raises(ValueError, match="negativo"):
        probe_mod.ProbeConfig.from_env(
            {"NFCORE_TLS_WARNING_DAYS": "30", "NFCORE_TLS_CRITICAL_DAYS": "-1"}
        )


def test_v3_operational_alert_dedup_transitions_and_recovery(tmp_path, capsys):
    """V3: new -> ongoing_deduped -> window_expired (new) -> recovered -> ok."""
    state_dir = tmp_path / "state"
    state_dir.mkdir()
    dump_dir = tmp_path / "dumps"
    dump_dir.mkdir()
    dump_file = dump_dir / "nfcore-2026-12-18.dump"
    dump_file.write_bytes(b"ok")

    clock = [float(int(dump_file.stat().st_mtime)) + 60.0]

    def fake_runner(argv, _timeout):
        if "pg_isready" in argv:
            return 0, ""
        if "inspect" in argv:
            return 0, "running healthy"
        if any("/health/ready" in a for a in argv):
            return 0, "200\n"
        return 0, "[]"

    sent_urls: list[str] = []

    def fake_sender(url: str) -> bool:
        sent_urls.append(url)
        return True

    def run_once(free_bytes: int) -> dict:
        cfg = probe_mod.ProbeConfig(
            dump_dir=str(dump_dir),
            state_dir=str(state_dir),
            disk_paths=("/",),
            tls_hosts=("api.nfcore.com.br",),
            alert_dedup_window_seconds=3600,
        )
        probe = probe_mod.Probe(
            cfg,
            runner=fake_runner,
            tls_probe=lambda _h: clock[0] + 60 * probe_mod.DAY,
            now=lambda: clock[0],
            disk_usage=lambda _p: (1000, 1000 - free_bytes, free_bytes),
        )
        probe_mod.main(
            [],
            env={
                "NFCORE_HEARTBEAT_OPS_PROBE_URL": "https://uptime.betterstack.com/api/v1/hb/test"
            },
            probe=probe,
            sender=fake_sender,
        )
        return json.loads(capsys.readouterr().out)

    r1 = run_once(10)
    assert r1["status"] == "critical"
    assert r1["alert_state"] == "new"
    assert r1["suppress_duplicate_alert"] is False
    assert r1["heartbeat"] == "sent"
    assert len(sent_urls) == 1 and sent_urls[-1].endswith("/fail")

    clock[0] += 300
    r2 = run_once(10)
    assert r2["alert_state"] == "ongoing_deduped"
    assert r2["suppress_duplicate_alert"] is True
    assert r2["heartbeat"] == "suppressed_dedup"
    assert len(sent_urls) == 1

    clock[0] += 3600
    r3 = run_once(10)
    assert r3["alert_state"] == "new"
    assert r3["suppress_duplicate_alert"] is False
    assert r3["heartbeat"] == "sent"
    assert len(sent_urls) == 2

    clock[0] += 300
    r4 = run_once(500)
    assert r4["status"] == "ok"
    assert r4["alert_state"] == "recovered"
    assert r4["suppress_duplicate_alert"] is False
    assert r4["heartbeat"] == "sent"
    assert len(sent_urls) == 3 and not sent_urls[-1].endswith("/fail")

    clock[0] += 300
    r5 = run_once(500)
    assert r5["alert_state"] == "ok"
    assert r5["heartbeat"] == "sent"
    assert len(sent_urls) == 4


@pytest.mark.parametrize("first_attempt", ["failed", "no-heartbeat", "invalid-url", "legacy"])
def test_v3_dedup_retries_without_confirmed_delivery(tmp_path, capsys, first_attempt):
    cfg = _config(tmp_path)
    state = Path(cfg.state_dir) / "last-ops-alert-state.json"
    sent = []
    base = "https://example.invalid/heartbeat"

    def run_once(url, *, enabled=True, success=True):
        def sender(target):
            sent.append(target)
            return success

        probe_mod.main(
            [] if enabled else ["--no-heartbeat"],
            env={"NFCORE_HEARTBEAT_OPS_PROBE_URL": url},
            probe=_probe(cfg, FakeHost(), free_pct=1),
            sender=sender,
        )
        return json.loads(capsys.readouterr().out)

    first = run_once(
        "http://example.invalid" if first_attempt == "invalid-url" else base,
        enabled=first_attempt != "no-heartbeat",
        success=first_attempt == "legacy",
    )
    if first_attempt == "legacy":
        state.write_text(json.dumps({
            "status": first["status"], "fingerprint": first["alert_fingerprint"],
            "first_seen": first["checked_at"],
        }), encoding="utf-8")
    delivered = run_once(base)
    assert delivered["heartbeat"] == "sent"
    assert run_once(base)["heartbeat"] == "suppressed_dedup"
    assert run_once(base + "-new")["heartbeat"] == "sent"
    assert sent[-1] == base + "-new/fail"


def test_v3_dedup_missing_state_dir_degrades_gracefully(tmp_path):
    missing = str(tmp_path / "does-not-exist")
    state, suppress = probe_mod.evaluate_alert_dedup(missing, "critical", "abc123", 1000, 3600)
    assert state == "new"
    assert suppress is False
