#!/usr/bin/env python3
"""Stage B Task-1 development-40 nested BM25 context-budget sweep. Local Llama only."""

from __future__ import annotations

import json
import os
from pathlib import Path

from cac.paths import project_root
from cac.stage_b_runner import run_stage_b


def main() -> int:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    root = project_root()
    run_dir = root / "artifacts/stage_b/context_budget_sweep_v1_1"
    payload = run_stage_b(run_dir=run_dir, load_model=True, do_timing=True)
    safe = root / "docs/planning/stage_b_sanitized_aggregates.json"
    safe.parent.mkdir(parents=True, exist_ok=True)
    # Drop any accidental nested protected blobs
    dump = json.loads(json.dumps(payload))
    dump.pop("bundle", None)
    safe.write_text(json.dumps(dump, indent=2) + "\n")
    print(json.dumps({"n_items": dump.get("n_items"), "n_patients": dump.get("n_patients"), "p0": dump.get("p0_zero_document_tokens")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
