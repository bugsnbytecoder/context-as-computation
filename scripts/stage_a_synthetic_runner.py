#!/usr/bin/env python3
"""Stage A synthetic runner-on-hardware validation. Never opens LongHealth."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from cac.context_budget_protocol import assert_stage_a_synthetic_allowed
from cac.paths import project_root
from cac.stage_a_runner import (
    generate_llama,
    load_pinned_mlx,
    run_stage_a,
    verify_local_artifacts,
    verify_protocol_hashes,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", default="artifacts/stage_a/synthetic_runner_validation_v1")
    parser.add_argument("--sanitized-out", default="docs/planning/stage_a_synthetic_validation.json")
    parser.add_argument("--skip-timing", action="store_true")
    args = parser.parse_args()
    root = project_root()
    assert_stage_a_synthetic_allowed()
    verify_protocol_hashes()
    verify_local_artifacts()
    model, tokenizer, path = load_pinned_mlx()
    dest = root / args.out_dir
    payload = run_stage_a(
        generate_fn=generate_llama,
        tokenizer=tokenizer,
        run_dir=dest,
        do_timing=not args.skip_timing,
        timing_budgets=(0, 512),
        model=model,
    )
    payload["summary"]["mlx_path"] = "artifacts/models/meta-llama-Llama-3.2-3B-Instruct-mlx-4bit"
    payload["summary"]["timing_budgets"] = [0, 512]
    out = root / args.sanitized_out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload["summary"], indent=2))
    return 0 if payload["summary"]["stage_a_status"] == "validated" else 1


if __name__ == "__main__":
    raise SystemExit(main())
