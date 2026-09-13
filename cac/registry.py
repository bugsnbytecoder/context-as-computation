from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from cac.paths import project_root

REGISTRY_PATH = "artifacts/registry.json"


def registry_path() -> Path:
    return project_root() / REGISTRY_PATH


def load_registry() -> dict[str, Any]:
    path = registry_path()
    if not path.exists():
        return {"runs": []}
    return json.loads(path.read_text())


def list_runs() -> list[dict[str, Any]]:
    return load_registry().get("runs", [])


def get_run(run_id: str) -> dict[str, Any]:
    for row in list_runs():
        if row.get("run_id") == run_id:
            return row
    raise KeyError(f"Unknown run_id: {run_id}")


def upsert_run(row: dict[str, Any]) -> None:
    data = load_registry()
    runs = data.get("runs", [])
    runs = [r for r in runs if r.get("run_id") != row["run_id"]]
    runs.append(row)
    data["runs"] = runs
    data["schema_version"] = data.get("schema_version", 1)
    data["project"] = data.get("project", "Context as Computation")
    from datetime import datetime, timezone

    data["updated_utc"] = datetime.now(timezone.utc).isoformat()
    registry_path().write_text(json.dumps(data, indent=2) + "\n")
