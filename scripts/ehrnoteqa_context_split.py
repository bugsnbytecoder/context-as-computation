#!/usr/bin/env python3
"""Build the label-blind EHRNoteQA patient split.

Reads only level, note count, and the patient key. Writes the mapping under
the gitignored protected directory and a count-only aggregate in docs.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cac.ehrnoteqa_context_protocol import (  # noqa: E402
    POPULATION_N,
    assign_split,
    public_split_summary,
)
from cac.synthetic_explanation import atomic_json  # noqa: E402

QUESTIONS = ROOT / "physionet-protected" / "ehrnoteqa-v1.0.1"
MAPPING = ROOT / "physionet-protected" / "ehrnoteqa-context-amount-v1" / "patient_split_v1.json"
PUBLIC = ROOT / "docs" / "planning" / "ehrnoteqa_context_amount_split_v1.json"
KEEP = ("patient_id", "category", "num_notes")


def _assert_ignored() -> None:
    targets = [
        "Context_as_Computation/physionet-protected/ehrnoteqa-v1.0.1",
        "Context_as_Computation/physionet-protected/mimic-iv-note-v2.2",
        "Context_as_Computation/physionet-protected/ehrnoteqa-context-amount-v1/patient_split_v1.json",
    ]
    repo = ROOT.parent
    for target in targets:
        result = subprocess.run(
            ["git", "check-ignore", "-q", target],
            cwd=repo,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError("protected path is not ignored")
    tracked = subprocess.run(
        ["git", "ls-files", "**/physionet-protected/**"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    if tracked.stdout.strip():
        raise RuntimeError("protected path is tracked")


def _load_structural(directory: Path) -> list[dict]:
    matches = [path for path in directory.rglob("EHRNoteQA.jsonl") if path.is_file()]
    if len(matches) != 1:
        raise RuntimeError("question file was not found exactly once")
    rows = []
    with matches[0].open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            raw = json.loads(line)
            rows.append({field: raw[field] for field in KEEP})
            del raw
    return rows


def main() -> None:
    _assert_ignored()
    records = _load_structural(QUESTIONS)
    result = assign_split(records)
    if len(result["development"]) + len(result["confirmation"]) != POPULATION_N:
        raise RuntimeError("population size changed")
    payload = {
        "protocol_id": "ehrnoteqa_context_amount_v1",
        "items": result["development"] + result["confirmation"],
    }
    MAPPING.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    MAPPING.write_text(encoded, encoding="utf-8")
    import hashlib

    digest = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    summary = public_split_summary(result, mapping_sha256=digest)
    atomic_json(PUBLIC, summary)
    print(
        "SPLIT",
        summary["n_development"],
        summary["n_confirmation"],
        "overlap",
        summary["overlap_patients"],
        "mapping_sha256",
        digest,
        flush=True,
    )


if __name__ == "__main__":
    main()
