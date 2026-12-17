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
