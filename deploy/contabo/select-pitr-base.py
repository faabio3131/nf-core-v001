"""Select the latest Restic base uploaded before the requested UTC point."""
from __future__ import annotations

import json
import re
import sys
from datetime import UTC, datetime


def select_snapshot(snapshots: object, target: datetime) -> str | None:
    if not isinstance(snapshots, list):
        raise ValueError("invalid snapshot listing")
    candidates: list[tuple[datetime, str]] = []
    for snapshot in snapshots:
        if not isinstance(snapshot, dict):
            raise ValueError("invalid snapshot")
        stamp, snapshot_id = snapshot.get("time"), snapshot.get("id")
        if not isinstance(stamp, str) or not isinstance(snapshot_id, str):
            raise ValueError("invalid metadata")
        upload_started = datetime.fromisoformat(stamp)
        if upload_started.tzinfo is None or not re.fullmatch(r"[0-9a-f]{64}", snapshot_id):
            raise ValueError("invalid metadata")
        if upload_started < target:
            candidates.append((upload_started, snapshot_id))
    return max(candidates)[1] if candidates else None


def main() -> int:
    try:
        target = datetime.fromisoformat(sys.argv[1])
        target = target.replace(tzinfo=UTC) if target.tzinfo is None else target
        snapshot = select_snapshot(json.load(sys.stdin), target)
    except (IndexError, ValueError, TypeError):
        return 2
    if snapshot is None:
        return 1
    print(snapshot)
    return 0


if __name__ == "__main__":
    sys.exit(main())
