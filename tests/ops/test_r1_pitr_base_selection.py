"""PITR target must not use a base that was still being formed at that point."""
import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "deploy/contabo/select-pitr-base.py"


def _select(target: str, *snapshots: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), target],
        input=json.dumps(snapshots), capture_output=True, text=True, check=False,
    )


def test_pitr_selects_previous_base_and_accepts_restic_offset() -> None:
    newer = {"id": "b" * 64, "time": "2026-12-18T13:00:01-03:00"}
    older = {"id": "a" * 64, "time": "2026-12-18T15:00:00.100000001Z"}
    for target in ("2026-12-18 16:00:00+00", "2026-12-18 16:00:01+00"):
        result = _select(target, newer, older)
        assert result.returncode == 0 and result.stdout.strip() == older["id"]


def test_pitr_requires_verified_base_before_target() -> None:
    after = {"id": "b" * 64, "time": "2026-12-18T16:00:01Z"}
    assert _select("2026-12-18 16:00:00+00", after).returncode == 1
    assert _select("2026-12-18 16:00:00+00", {"time": "unknown"}).returncode == 2
