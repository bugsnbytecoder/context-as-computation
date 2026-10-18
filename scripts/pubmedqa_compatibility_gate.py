#!/usr/bin/env python3
"""P0 PubMedQA metadata gate. Does not load weights or generate answers."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from transformers import AutoTokenizer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cac.pubmedqa_gate import (  # noqa: E402
    assert_inference_disabled,
    assert_public,
    identity_hash,
    load_pqa_l,
    load_test_ids,
    metadata,
    official_split,
    sha256_file,
    tokenize_population,
    validate_population,
)
from cac.synthetic_explanation import atomic_json  # noqa: E402

CONFIG = ROOT / "configs" / "pubmedqa_mechanism_v1.json"
DATA = ROOT / "data" / "external" / "pubmedqa" / "ori_pqal.json"
TEST_IDS = ROOT / "data" / "external" / "pubmedqa" / "test_ground_truth.json"
REPORT = ROOT / "docs" / "planning" / "pubmedqa_compatibility_gate.json"
MODELS = {
    "llama32_1b": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-1B-Instruct-mlx-4bit",
    "llama32_3b": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-3B-Instruct-mlx-4bit",
    "llama31_8b": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.1-8B-Instruct-mlx-4bit",
}


def main() -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    assert_inference_disabled(config)
    records = load_pqa_l(DATA)
    errors = validate_population(records)
    if errors:
        raise SystemExit("population validation failed")
    test_ids = load_test_ids(TEST_IDS)
    development, confirmation = official_split(records, test_ids)
    import transformers

    tokenizers = {}
    fingerprints = {}
    for name, folder in MODELS.items():
        fingerprints[name] = sha256_file(folder / "tokenizer.json")
        tokenizers[name] = AutoTokenizer.from_pretrained(folder, local_files_only=True)
    summary = metadata(records)
    tokens = tokenize_population(records, tokenizers)
    long_enough = tokens["long_context_budget_supported"]
    decision = "CONDITIONAL_PASS" if not long_enough else "PASS"
    report = {
        "decision": decision,
        "reason": (
            "PQA-L can host a fixed-length contradiction test. "
            "Abstracts are too short for a natural 4K or 8K budget curve. "
            "Staleness has no label and is excluded."
        ),
        "source": {
            "repository": "https://github.com/pubmedqa/pubmedqa",
            "revision": "1cbae8e92f72f20c8d3747cbb3bf5bc53554d997",
            "download_date": "2026-10-02",
            "license": "MIT",
            "pqa_l_sha256": sha256_file(DATA),
            "test_identity_file_sha256": sha256_file(TEST_IDS),
            "files": ["data/ori_pqal.json", "data/test_ground_truth.json"],
        },
        "population": summary,
        "split": {
            "rule": "official published test identities; remainder is the 10-fold development pool",
            "paper": "500 PQA-L items for 10-fold cross-validation and 500 for the test set",
            "development_n": len(development),
            "confirmation_n": len(confirmation),
            "development_identity_sha256": identity_hash(development),
            "confirmation_identity_sha256": identity_hash(confirmation),
            "disjoint": True,
        },
        "tokenization": tokens,
        "tokenizer_sha256": fingerprints,
        "software": {"python": sys.version.split()[0], "transformers": transformers.__version__},
        "inference_performed": False,
        "weights_loaded": False,
        "budget_frozen_as_4k_or_8k": False,
        "staleness_included": False,
    }
    assert_public(report)
    atomic_json(REPORT, report)
    print("PUBMEDQA_GATE", decision, summary["n_items"], flush=True)


if __name__ == "__main__":
    main()
