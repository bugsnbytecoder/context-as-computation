"""Run quality-aware BM25 calibration and, if lambda freezes, the held-out evaluation."""

from __future__ import annotations

import sys

from cac.quality_aware_run import (
    aggregate,
    calibrate,
    close,
    execute,
    preflight,
    timing,
    validate_hash_manifest,
    write_hash_manifest,
)
from cac.stage_a_runner import load_pinned_mlx


def main() -> int:
    phase = sys.argv[1] if len(sys.argv) > 1 else "run"
    if phase == "hash":
        print(write_hash_manifest())
        return 0
    validate_hash_manifest()
    model, tokenizer, _path = load_pinned_mlx()
    if phase == "calibrate":
        print(calibrate(tokenizer))
        return 0
    if phase == "preflight":
        print(preflight(tokenizer))
        return 0
    if phase in {"execute", "run"}:
        from cac.quality_aware_run import load_execution

        if phase == "run" and load_execution().get("selected_lambda") is None:
            print(calibrate(tokenizer))
        if phase == "run":
            print(preflight(tokenizer))
        print(execute(model, tokenizer))
        print(timing(model, tokenizer))
        print(aggregate())
        close()
        return 0
    if phase == "aggregate":
        print(aggregate())
        close()
        return 0
    raise SystemExit(f"unknown phase {phase}")


if __name__ == "__main__":
    raise SystemExit(main())
