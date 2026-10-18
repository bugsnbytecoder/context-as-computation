"""Build and validate development-only PubMedQA contradiction blocks."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from cac.pubmedqa_gate import identity_hash, sha256_file
from cac.pubmedqa_manipulations import (
    adjudicate,
    checkpoint_complete,
    confirmation_identifiers,
    contradiction_sentence,
    feasibility,
    fit_block,
    identity_for,
    length_group,
    load_development_items,
    original_context,
    select_claim,
    sha256_text,
    shared_neutral,
    shuffled,
    validate_pass,
)
from cac.synthetic_explanation import atomic_json

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "external" / "pubmedqa" / "ori_pqal.json"
TEST = ROOT / "data" / "external" / "pubmedqa" / "test_ground_truth.json"
PROTECTED = ROOT / "artifacts" / "pubmedqa_mechanism" / "development_manipulations"
REPORT = ROOT / "docs" / "planning" / "pubmedqa_development_manipulation_validation.json"
AMENDMENT = ROOT / "docs" / "protocols" / "PUBMEDQA_MECHANISM_AMENDMENT_1.md"
PROTOCOL = ROOT / "docs" / "protocols" / "PUBMEDQA_MECHANISM_PROTOCOL_v1.md"
TOKENIZERS = {
    "1B": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-1B-Instruct-mlx-4bit",
    "3B": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-3B-Instruct-mlx-4bit",
    "8B": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.1-8B-Instruct-mlx-4bit",
}


def _tokenizer(path: Path):
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(path, local_files_only=True)


PQA_SHA = "8b3276be8942ebbd77f3ddcda12c1749bf0e490045a736fd8438ee40cf37a41d"
TEST_SHA = "939fe566f09017d13b1ca64d2ddfee0bc2374b366048152997669cccedc44d51"
DEVELOPMENT_HASH = "e972a379009869e03bfce9c7b57d8acd319daa902b9f492d0b7d2e76642cb878"
CONFIRMATION_HASH = "406e3b89eff577ed38571eca5a5819734a6f49ac0437d171b6c64e5c3cd195f8"
TOKENIZER_SHA = "6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b"


def _judge(base: dict, tokenizers: dict, overlap: int) -> dict:
    if "failure" in base:
        return {"accept": False, "reasons": [base["failure"]]}
    item = {"QUESTION": base["question"], "CONTEXTS": base["contexts"], "final_decision": base["label"]}
    return validate_pass(item, base["claim"], base["section"], base["contradiction"], base["neutral"], tokenizers, overlap)


def run() -> dict:
    if sha256_file(DATA) != PQA_SHA or sha256_file(TEST) != TEST_SHA:
        raise SystemExit("official PubMedQA hash mismatch")
    for path in TOKENIZERS.values():
        if sha256_file(path / "tokenizer.json") != TOKENIZER_SHA:
            raise SystemExit("tokenizer artifact mismatch")
    confirmation = confirmation_identifiers(TEST)
    confirmation_hash = identity_hash(sorted(confirmation))
    if confirmation_hash != CONFIRMATION_HASH:
        raise SystemExit("confirmation identity mismatch")
    items = load_development_items(DATA, confirmation)
    if len(items) != 500:
        raise SystemExit("development population is not 500")
    development_hash = identity_hash(sorted(items))
    if development_hash != DEVELOPMENT_HASH:
        raise SystemExit("development identity mismatch")
    tokenizers = {name: _tokenizer(path) for name, path in TOKENIZERS.items()}
    canonical = tokenizers["3B"]
    neutral = shared_neutral(canonical)
    neutral_ids = {tuple(tokenizer.encode(neutral, add_special_tokens=False)) for tokenizer in tokenizers.values()}
    if len(neutral_ids) != 1 or len(next(iter(neutral_ids))) != 128:
        raise SystemExit("shared neutral block is not a shared 128-token sequence")
    PROTECTED.mkdir(parents=True, exist_ok=True)
    built = {}
    for identifier in shuffled(list(items), 20261002):
        item = items[identifier]
        identity = identity_for(identifier)
        destination = PROTECTED / f"{identity}.json"
        if checkpoint_complete(destination, identity):
            built[identity] = json.loads(destination.read_text(encoding="utf-8"))
            continue
        context = original_context(item)
        base = {
            "identity": identity,
            "label": item["final_decision"],
            "document_tokens": len(canonical.encode(context, add_special_tokens=False)),
            "question": item["QUESTION"],
            "contexts": item["CONTEXTS"],
            "long_answer": item.get("LONG_ANSWER"),
            "neutral": neutral,
        }
        selected = select_claim(item)
        if isinstance(selected, str):
            base.update(failure=selected)
        else:
            claim, section = selected
            block = fit_block(canonical, contradiction_sentence(claim))
            if block is None:
                base.update(failure="token-count failure")
            else:
                base.update(claim=claim, section=section, contradiction=block)
        atomic_json(PROTECTED / "blocks" / f"{identity}.json", base)
        built[identity] = base
    pass_one = {}
    for identity in shuffled(list(built), 20261002):
        if built[identity].get("verified") is True:
            continue
        pass_one[identity] = _judge(built[identity], tokenizers, 1)
        atomic_json(PROTECTED / "pass1" / f"{identity}.json", pass_one[identity])
    pass_two = {}
    for identity in shuffled(list(built), 20261003):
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
        if disagree:
            verdict = adjudicate(first, second, base.get("section", ""))
        else:
            verdict = "valid" if first["accept"] else "invalid"
        record = {
            **base,
            "verified": True,
            "verdict": verdict,
            "adjudicated": disagree,
            "pass_one_accept": first["accept"],
            "pass_two_accept": second["accept"],
            "reasons": sorted(set(first["reasons"] + second["reasons"])),
        }
        atomic_json(PROTECTED / f"{identity}.json", record)
        rows.append(record)
    valid = [row for row in rows if row["verdict"] == "valid"]
    reasons = Counter(reason for row in rows if row["verdict"] != "valid" for reason in row["reasons"])
    compared = [row for row in rows if "pass_one_accept" in row]
    agreed = sum(row["pass_one_accept"] == row["pass_two_accept"] for row in compared)
    summary = {
        "attempted": len(rows),
        "valid": len(valid),
        "invalid": sum(row["verdict"] == "invalid" for row in rows),
        "uncertain": sum(row["verdict"] == "uncertain" for row in rows),
        "validation_agreement": round(agreed / len(compared), 4) if compared else None,
        "adjudication_count": sum(bool(row.get("adjudicated")) for row in rows),
        "failure_reasons": dict(sorted(reasons.items())),
        "valid_by_label": {label: sum(row["label"] == label for row in valid) for label in ("yes", "no", "maybe")},
        "valid_by_length": {name: sum(length_group(row["document_tokens"]) == name for row in valid) for name in ("short", "middle", "long")},
        "decision": feasibility(len(valid)),
        "neutral_block_sha256": sha256_text(neutral),
        "amendment_sha256": hashlib.sha256(AMENDMENT.read_bytes()).hexdigest(),
        "protocol_sha256": hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
        "development_identity_sha256": development_hash,
        "confirmation_identity_sha256": confirmation_hash,
        "cross_tokenizer_compatible": not any("tokenizer mismatch" in row.get("reasons", []) for row in rows),
        "confirmation_records_written": 0,
        "model_weights_loaded": False,
        "inference_ran": False,
        "inference_authorized": False,
        "validation": "AI-assisted development validation. Not clinician-validated.",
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
    print(json.dumps({key: summary[key] for key in ("attempted", "valid", "invalid", "uncertain", "decision", "adjudication_count")}))


if __name__ == "__main__":
    main()
