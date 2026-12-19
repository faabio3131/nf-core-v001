"""NFCore V1 R1: contrato dos artefatos de operacao (opt-in, sem segredos, sem ativacao)."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CONTABO = ROOT / "deploy/contabo"
UNITS = sorted(CONTABO.glob("nfcore-db-*.service.example")) + [
    CONTABO / "nfcore-ops-probe.service.example"
]
R1_FILES = [
    "r1-lib.sh", "db-r1-backup.sh", "db-restore-rehearsal.sh", "ops-probe.py",
    "compose.db-wal-archive.opt-in.yml", "db-r1-backup.env.example", "ops-probe.env.example",
]


def test_r1_units_exist_and_are_opt_in() -> None:
    names = {unit.name for unit in UNITS}
    assert names == {
        "nfcore-db-wal-ship.service.example", "nfcore-db-r1-daily.service.example",
        "nfcore-db-restore-rehearsal.service.example", "nfcore-ops-probe.service.example",
    }
    for unit in UNITS:
        text = unit.read_text(encoding="utf-8")
        assert text.startswith("# OPT-IN (NFCore V1 R1)")
        timer = unit.with_name(unit.name.replace(".service.", ".timer."))
        assert timer.exists() and "OPT-IN" in timer.read_text(encoding="utf-8")
        exec_line = next(line for line in text.splitlines() if line.startswith("ExecStart="))
        script = exec_line.split("/opt/fm/nfcore/src/", 1)[1].split()[0]
        assert (ROOT / script).exists(), script
        for env_line in (line for line in text.splitlines() if line.startswith("Environment")):
            assert env_line.startswith("EnvironmentFile=") and "/etc/nfcore/" in env_line


@pytest.mark.parametrize("name", ["deploy.sh", "install.sh", "deploy-lib.sh", "backup.sh"])
def test_existing_deploy_and_backup_never_enable_r1(name: str) -> None:
    text = (CONTABO / name).read_text(encoding="utf-8")
    for marker in ("db-r1-backup", "ops-probe", "wal-archive", "restore-rehearsal", "restic"):
        assert marker not in text


def test_wal_overlay_is_bind_mount_without_host_path_creation() -> None:
    text = (CONTABO / "compose.db-wal-archive.opt-in.yml").read_text(encoding="utf-8")
    assert "create_host_path: false" in text
    assert "archive_timeout=300" in text and "archive_mode=on" in text
    assert "$" not in text  # sem interpolacao nem segredo no overlay


def test_r1_files_hold_no_secret_values() -> None:
    secret = re.compile(
        r"(?i)(password|secret|token|key)[A-Z_]*[ \t]*=[ \t]*['\"]?(?!/)[A-Za-z0-9+_-]{12,}"
    )
    for name in R1_FILES:
        text = (CONTABO / name).read_text(encoding="utf-8")
        assert not secret.search(text), name
    env_example = (CONTABO / "db-r1-backup.env.example").read_text(encoding="utf-8")
    assert re.search(r"^RESTIC_REPOSITORY=$", env_example, re.M)


def test_shell_scripts_refuse_local_repository_and_env_password() -> None:
    lib = (CONTABO / "r1-lib.sh").read_text(encoding="utf-8")
    assert "RESTIC_REPOSITORY_precisa_ser_remoto" in lib
    assert "RESTIC_PASSWORD_em_variavel_proibido" in lib
    assert 'NFCORE_R1_TEST_MODE:-0}" == "1" && "${NFCORE_R1_TEST_ALLOW_LOCAL_REPO' in lib
    backup = (CONTABO / "db-r1-backup.sh").read_text(encoding="utf-8")
    assert 'NFCORE_R1_ACTIVATION_APPROVED:-}" == "yes"' in backup
    rehearsal = (CONTABO / "db-restore-rehearsal.sh").read_text(encoding="utf-8")
    assert "--network none" in rehearsal and "--pull=never" in rehearsal


def test_ci_runs_the_local_pitr_test() -> None:
    ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "bash deploy/contabo/test-db-pitr-r1.sh" in ci
