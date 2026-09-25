"""Feasibility, preflight, and bounded execution for the RQ3 1B-vs-3B comparison."""

from __future__ import annotations

import sys

from cac.model_policy import assert_weight_load_allowed
from cac.rq3_scale import (
    aggregate,
    close,
    execute,
    freeze_artifact_hashes,
    load_1b,
    load_protocol,
    preflight,
    run_synthetic_feasibility,
    write_hash_manifest,
)


def main() -> int:
    phase = sys.argv[1] if len(sys.argv) > 1 else "run"
    if phase == "hash":
        print(write_hash_manifest())
        return 0
    if phase == "preflight":
        print(preflight())
        return 0
    if phase == "aggregate":
        print(aggregate())
        close()
        return 0
    reader = load_protocol()["readers"]["llama_3_2_1b"]
    assert_weight_load_allowed(reader["official_model_repository"], reader["exact_revision"], "Meta")
    model, tokenizer, _path = load_1b()
    if phase == "feasibility":
        print(run_synthetic_feasibility(model, tokenizer))
        print(freeze_artifact_hashes())
        print(write_hash_manifest())
        return 0
    if phase == "execute":
        print(execute(model, tokenizer))
        print(aggregate())
        close()
        return 0
    raise SystemExit(f"unknown phase {phase}")


if __name__ == "__main__":
    raise SystemExit(main())
