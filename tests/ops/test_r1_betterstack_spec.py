"""NFCore V1 R1: especificacao dos monitores externos gratuitos (sem rede)."""
from __future__ import annotations

import copy
import importlib.util
import json
import stat
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "nfcore_r1_betterstack", ROOT / "scripts/ops/betterstack_monitors.py"
)
assert SPEC is not None and SPEC.loader is not None
bs = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = bs
SPEC.loader.exec_module(bs)
SPEC_FILE = ROOT / "deploy/monitoring/nfcore-external-monitors.json"


def _spec() -> dict[str, Any]:
    return json.loads(SPEC_FILE.read_text(encoding="utf-8"))


def test_spec_fits_free_plan_and_covers_r1_items() -> None:
    spec = bs.load_spec(SPEC_FILE)
    assert len(spec["monitors"]) + len(spec["heartbeats"]) <= 10
    urls = {m["url"] for m in spec["monitors"]}
    assert urls == {"https://api.nfcore.com.br/health/ready", "https://app.nfcore.com.br/"}
    assert all(m["ssl_expiration"] and m["verify_ssl"] for m in spec["monitors"])
    envs = {hb["env"] for hb in spec["heartbeats"]}
    assert envs == {
        "NFCORE_HEARTBEAT_OPS_PROBE_URL", "NFCORE_HEARTBEAT_WAL_SHIP_URL",
        "NFCORE_HEARTBEAT_BASE_BACKUP_URL", "NFCORE_HEARTBEAT_RESTORE_URL",
    }
    wal = next(hb for hb in spec["heartbeats"] if hb["key"] == "wal_ship")
    assert wal["period"] + wal["grace"] <= 15 * 60  # alerta dentro do RPO de 15 minutos


def test_env_names_match_the_scripts_that_ping() -> None:
    sources = "".join(
        (ROOT / "deploy/contabo" / name).read_text(encoding="utf-8")
        for name in ("db-r1-backup.sh", "db-restore-rehearsal.sh", "ops-probe.py")
    )
    for hb in _spec()["heartbeats"]:
        assert hb["env"] in sources


@pytest.mark.parametrize(
    "mutate",
    [
        lambda s: s["heartbeats"].extend(copy.deepcopy(s["heartbeats"])),
        lambda s: s["monitors"][0].update(check_frequency=30),
        lambda s: s["monitors"][0].update(url="http://api.nfcore.com.br/"),
        lambda s: s["monitors"][0].update(ssl_expiration=21),
        lambda s: s["monitors"][0].update(verify_ssl=False),
        lambda s: s["heartbeats"][0].update(env="OUTRA_VAR"),
        lambda s: s["heartbeats"][0].update(period=10),
    ],
)
def test_invalid_specs_are_refused(mutate: Any) -> None:
    spec = _spec()
    mutate(spec)
    with pytest.raises(bs.SpecError):
        bs.validate_spec(spec)


def test_plan_is_default_and_makes_no_network(capsys: pytest.CaptureFixture[str]) -> None:
    def no_network(*_args: object) -> dict[str, Any]:
        raise AssertionError("plan nao pode usar rede")

    assert bs.main([], env={}, transport=no_network) == 0
    out = capsys.readouterr().out
    assert "Nada foi criado" in out and "6 de 10" in out


@pytest.mark.parametrize(
    ("argv", "env"),
    [
        (
            ["apply"],
            {"NFCORE_R1_EXTERNAL_ACTIVATION_APPROVED": "yes", "BETTERSTACK_API_TOKEN": "t"},
        ),
        (["apply", "--owner-authorized"], {"BETTERSTACK_API_TOKEN": "t"}),
        (["apply", "--owner-authorized"], {"NFCORE_R1_EXTERNAL_ACTIVATION_APPROVED": "yes"}),
    ],
)
def test_apply_is_blocked_without_explicit_authorization(
    argv: list[str], env: dict[str, str]
) -> None:
    def no_network(*_args: object) -> dict[str, Any]:
        raise AssertionError("bloqueado nao pode usar rede")

    assert bs.main(argv, env=env, transport=no_network) == 3


def test_apply_is_idempotent_and_keeps_heartbeat_urls_secret(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[tuple[str, str]] = []
    existing_monitor = {"attributes": {"url": "https://app.nfcore.com.br/"}}

    def fake(method: str, path: str, body: Mapping[str, Any] | None, token: str) -> dict[str, Any]:
        assert token == "tok"
        calls.append((method, path.split("?")[0]))
        if method == "GET" and "monitors" in path:
            return {"data": [existing_monitor], "pagination": {"next": None}}
        if method == "GET":
            return {"data": [], "pagination": {"next": None}}
        assert body is not None
        if "heartbeats" in path:
            return {"data": {"attributes": {"url": f"https://hb.invalid/SEGREDO-{body['period']}"}}}
        return {"data": {"attributes": {}}}

    out_file = tmp_path / "hb.env"
    env = {"NFCORE_R1_EXTERNAL_ACTIVATION_APPROVED": "yes", "BETTERSTACK_API_TOKEN": "tok"}
    rc = bs.main(["apply", "--owner-authorized", "--heartbeat-env-out", str(out_file)],
                 env=env, transport=fake)
    assert rc == 0
    posts = [c for c in calls if c[0] == "POST"]
    assert posts.count(("POST", bs.MONITORS_PATH)) == 1  # o Portal ja existia
    assert posts.count(("POST", bs.HEARTBEATS_PATH)) == 4
    assert stat.S_IMODE(out_file.stat().st_mode) == 0o600
    assert "NFCORE_HEARTBEAT_WAL_SHIP_URL=https://hb.invalid/SEGREDO-300" in out_file.read_text()
    printed = capsys.readouterr()
    assert "SEGREDO" not in printed.out + printed.err and "tok" not in printed.out
