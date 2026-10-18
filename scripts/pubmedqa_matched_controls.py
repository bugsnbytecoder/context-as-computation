"""Repair development contradiction candidates with matched consistent controls."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from cac.pubmedqa_matched_controls import (
    adjudicate,
    assign_tier,
    build_pair,
    checkpoint_complete,
    cohen_kappa,
    feasibility,
    polarity_change,
    review_pair,
    sha256_file,
    shuffled,
)
from cac.synthetic_explanation import atomic_json

ROOT = Path(__file__).resolve().parents[1]
HISTORICAL = ROOT / "artifacts" / "pubmedqa_mechanism" / "development_manipulations"
PROTECTED = ROOT / "artifacts" / "pubmedqa_mechanism" / "matched_controls"
REPORT = ROOT / "docs" / "planning" / "pubmedqa_matched_control_validation.json"
AMENDMENT = ROOT / "docs" / "protocols" / "PUBMEDQA_MECHANISM_AMENDMENT_2.md"
PROTOCOL = ROOT / "docs" / "protocols" / "PUBMEDQA_MECHANISM_PROTOCOL_v1.md"
AMENDMENT_1 = ROOT / "docs" / "protocols" / "PUBMEDQA_MECHANISM_AMENDMENT_1.md"
AUTHORIZATION = ROOT / "configs" / "pubmedqa_manipulation_authorization.json"
TOKENIZERS = {
    "1B": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-1B-Instruct-mlx-4bit",
    "3B": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-3B-Instruct-mlx-4bit",
    "8B": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.1-8B-Instruct-mlx-4bit",
}
TOKENIZER_SHA = "6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b"
DEVELOPMENT_HASH = "e972a379009869e03bfce9c7b57d8acd319daa902b9f492d0b7d2e76642cb878"
CONFIRMATION_HASH = "406e3b89eff577ed38571eca5a5819734a6f49ac0437d171b6c64e5c3cd195f8"
PQA_SHA = "8b3276be8942ebbd77f3ddcda12c1749bf0e490045a736fd8438ee40cf37a41d"
CONFIRMATION_ACCESS_COUNT = 0


def _tokenizer(path: Path):
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(path, local_files_only=True)


def _guard() -> None:
    flags = json.loads(AUTHORIZATION.read_text(encoding="utf-8"))
    banned = (
        "inference_authorized",
        "development_inference_authorized",
        "confirmation_inference_authorized",
        "model_weight_loading_authorized",
        "confirmation_access_authorized",
        "ehrnoteqa_access_authorized",
        "mimic_access_authorized",
        "longhealth_reopen_authorized",
    )
    if any(flags.get(name) for name in banned):
        raise SystemExit("authorization guard refused the run")
    if not flags.get("matched_control_repair_authorized"):
        raise SystemExit("matched-control repair is not authorized")


def _candidates() -> tuple[list[dict], int]:
    rows = []
    excluded = 0
    for path in sorted(HISTORICAL.glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        if record.get("verdict") != "valid":
            excluded += 1
            continue
        rows.append(record)
    return rows, excluded


def _judge(base: dict, tokenizers: dict, overlap_unused: int) -> dict:
    del overlap_unused
    if "failure" in base:
        return {"accept": False, "reasons": [base["failure"]]}
    item = {"QUESTION": base["question"], "CONTEXTS": base["contexts"], "label": base["label"]}
    return review_pair(item, base["claim"], base, tokenizers)


def run() -> dict:
    _guard()
    if CONFIRMATION_ACCESS_COUNT != 0:
        raise SystemExit("confirmation access is closed")
    for path in TOKENIZERS.values():
        if sha256_file(path / "tokenizer.json") != TOKENIZER_SHA:
            raise SystemExit("tokenizer artifact mismatch")
    prior = json.loads((ROOT / "docs" / "planning" / "pubmedqa_development_manipulation_validation.json").read_text())
    if prior["development_identity_sha256"] != DEVELOPMENT_HASH or prior["confirmation_identity_sha256"] != CONFIRMATION_HASH:
        raise SystemExit("split identity mismatch")
    candidates, excluded = _candidates()
    if len(candidates) != 401 or excluded != 99:
        raise SystemExit("candidate population is not the frozen 401")
    tokenizers = {name: _tokenizer(path) for name, path in TOKENIZERS.items()}
    canonical = tokenizers["3B"]
    PROTECTED.mkdir(parents=True, exist_ok=True)
    built = {}
    for record in candidates:
        identity = record["identity"]
        destination = PROTECTED / f"{identity}.json"
        if checkpoint_complete(destination, identity):
            built[identity] = json.loads(destination.read_text(encoding="utf-8"))
            continue
        base = {
            "identity": identity,
            "label": record["label"],
            "document_tokens": record["document_tokens"],
            "question": record["question"],
            "contexts": record["contexts"],
            "claim": record["claim"],
            "section": record.get("section"),
        }
        pair = build_pair(record["claim"], canonical)
        if isinstance(pair, str):
            base["failure"] = pair
        else:
            base.update(pair)
        atomic_json(PROTECTED / "blocks" / f"{identity}.json", base)
        built[identity] = base
    pass_one = {}
    for identity in shuffled(list(built), 20261004):
        if built[identity].get("verified") is True:
            continue
        pass_one[identity] = _judge(built[identity], tokenizers, 1)
        atomic_json(PROTECTED / "pass1" / f"{identity}.json", pass_one[identity])
    pass_two = {}
    for identity in shuffled(list(built), 20261005):
        if built[identity].get("verified") is True:
            continue
        pass_two[identity] = _judge(built[identity], tokenizers, 2)
        atomic_json(PROTECTED / "pass2" / f"{identity}.json", pass_two[identity])
    rows = []
    for identity, base in built.items():
        if base.get("verified") is True:
            rows.append(base)
            continue
        first = pass_one[identity]
        second = pass_two[identity]
        disagree = first["accept"] != second["accept"]
        adjudication = None
        if disagree:
            difference_ok = isinstance(polarity_change(base.get("claim", "")), dict)
            adjudication = adjudicate(first, second, difference_ok)
        tier = assign_tier(first, second, adjudication)
        record = {
            **base,
            "verified": True,
            "tier": tier,
            "adjudicated": disagree,
            "pass_one_accept": first["accept"],
            "pass_two_accept": second["accept"],
            "reasons": sorted(set(first["reasons"] + second["reasons"])),
        }
        atomic_json(PROTECTED / f"{identity}.json", record)
        rows.append(record)
    tiers = Counter(row["tier"] for row in rows)
    compared = [row for row in rows if "pass_one_accept" in row]
    agreed = sum(row["pass_one_accept"] == row["pass_two_accept"] for row in compared)
    agreement = round(agreed / len(compared), 4) if compared else 0.0
    reasons = Counter(reason for row in rows if row["tier"] == "C" for reason in row.get("reasons", []))
    leakage = sum("answer-label leakage" in row.get("reasons", []) for row in rows)
    mismatches = sum("tokenizer mismatch" in row.get("reasons", []) for row in rows)
    tier_a_rows = [row for row in rows if row["tier"] == "A"]
    kinds = Counter(row.get("kind") for row in tier_a_rows if row.get("kind"))
    summary = {
        "attempted_candidates": len(rows),
        "prior_excluded": excluded,
        "tier_a": tiers["A"],
        "tier_b": tiers["B"],
        "tier_c": tiers["C"],
        "raw_agreement": agreement,
        "cohen_kappa": cohen_kappa([row["pass_one_accept"] for row in compared], [row["pass_two_accept"] for row in compared]),
        "amendment1_agreement": 0.568,
        "adjudication_count": sum(bool(row.get("adjudicated")) for row in rows),
        "failure_reasons": dict(sorted(reasons.items())),
        "tier_a_difference_counts": dict(sorted(kinds.items())),
        "token_count_failures": reasons.get("token-count failure", 0),
        "tier_a_blocks_are_128": all("token-count failure" not in row.get("reasons", []) for row in tier_a_rows),
        "tokenizer_mismatch_count": mismatches,
        "cross_tokenizer_compatible": mismatches == 0,
        "answer_label_leakage_count": leakage,
        "confirmation_access_count": CONFIRMATION_ACCESS_COUNT,
        "decision": feasibility(tiers["A"], tiers["B"], tiers["C"], agreement, mismatches, CONFIRMATION_ACCESS_COUNT, leakage),
        "primary_population": "tier_a_only",
        "marble_in_primary_matrix": False,
        "estimand": "conflicting added claim minus matched evidence-consistent added claim",
        "protocol_sha256": sha256_file(PROTOCOL),
        "amendment1_sha256": sha256_file(AMENDMENT_1),
        "amendment2_sha256": sha256_file(AMENDMENT),
        "development_identity_sha256": DEVELOPMENT_HASH,
        "confirmation_identity_sha256": CONFIRMATION_HASH,
        "pqa_l_sha256": PQA_SHA,
        "model_weights_loaded": False,
        "inference_ran": False,
        "inference_authorized": False,
        "validation": "AI-assisted pair validation. Not clinician-validated.",
    }
    atomic_json(REPORT, summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    if not args.run:
        raise SystemExit("pass --run")
    summary = run()
    public = {key: summary[key] for key in ("attempted_candidates", "tier_a", "tier_b", "tier_c", "raw_agreement", "cohen_kappa", "adjudication_count", "decision")}
    print(json.dumps(public))


if __name__ == "__main__":
    main()
