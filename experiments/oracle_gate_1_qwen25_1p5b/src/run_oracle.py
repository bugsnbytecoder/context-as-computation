#!/usr/bin/env python3
"""Oracle Gate 1: Qwen2.5-1.5B-Instruct 4-bit, best-available document-level evidence only."""
from __future__ import annotations

import argparse
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = ROOT.parents[1]  # .../ResponsibleAILabs/Context_as_Computation
SRC = Path(__file__).resolve().parent
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from infer import generate_one, load_model  # noqa: E402
from parse import gold_letter, parse_letter  # noqa: E402
from prompt import PROMPT_ID, SYSTEM_PROMPT, USER_TEMPLATE  # noqa: E402
from split import extract_dev_items, load_patient_ids, make_split  # noqa: E402
from stats import summarize_numeric, wilson_interval  # noqa: E402

CFG_PATH = ROOT / "configs" / "oracle_gate1.json"


def load_cfg() -> dict:
    return json.loads(CFG_PATH.read_text())


def dataset_path(cfg: dict) -> Path:
    raw = Path(cfg["dataset_json"])
    path = raw if raw.is_absolute() else PROJECT_ROOT / raw
    if not path.exists():
        raise FileNotFoundError(path)
    return path


def ensure_split(cfg: dict) -> dict:
    split_path = ROOT / "splits" / "dev_reserved_split.json"
    dataset = dataset_path(cfg)
    ids = load_patient_ids(dataset)
    split = make_split(ids, cfg["seed"], cfg["n_dev_patients"])
    if split_path.exists():
        existing = json.loads(split_path.read_text())
        if existing["dev_patients"] != split["dev_patients"]:
            raise RuntimeError("Existing split does not match recomputed split; aborting.")
        return existing
    split_path.write_text(json.dumps(split, indent=2) + "\n")
    return split


def resolve_revision(repo: str) -> str:
    info = HfApi().model_info(repo)
    return info.sha


def evaluate_record(item: dict, gen: dict) -> dict:
    gold = gold_letter(item)
    letter, validity = parse_letter(gen["raw_output"])
    correct = validity == "valid" and letter == gold
    rec = dict(gen)
    rec.update(
        {
            "gold_letter": gold,
            "parsed_letter": letter,
            "output_validity": validity,
            "correct": correct,
        }
    )
    return rec


def decision(n_correct: int, n_valid: int, n: int = 40) -> str:
    acc = n_correct / n
    valid_rate = n_valid / n
    if acc >= 0.50 and valid_rate >= 0.95:
        return "pass"
    if acc >= 0.35:
        return "borderline"
    return "fail"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()

    cfg = load_cfg()
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "logs").mkdir(exist_ok=True)
    split = ensure_split(cfg)
    items = extract_dev_items(dataset_path(cfg), split)
    if args.smoke:
        items = items[:1]
        out_json = ROOT / "results" / "smoke.json"
        pred_path = ROOT / "results" / "smoke_predictions.jsonl"
    else:
        out_json = ROOT / "results" / "oracle_gate1.json"
        pred_path = ROOT / "results" / "oracle_gate1_predictions.jsonl"

    repo = cfg["model_repo"]
    revision = resolve_revision(repo)
    cfg_out = dict(cfg)
    cfg_out["model_revision"] = revision
    (ROOT / "configs" / "oracle_gate1.resolved.json").write_text(
        json.dumps(cfg_out, indent=2) + "\n"
    )

    model, tokenizer = load_model(repo, revision)
    records = []
    with pred_path.open("w") as pred_f:
        for item in items:
            gen = generate_one(model, tokenizer, item, max_tokens=cfg["max_tokens"])
            rec = evaluate_record(item, gen)
            records.append(rec)
            pred_f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            pred_f.flush()
            print(
                rec["item_id"],
                rec["output_validity"],
                rec["parsed_letter"],
                rec["gold_letter"],
                "OK" if rec["correct"] else "WRONG",
                flush=True,
            )

    n = len(records)
    n_correct = sum(1 for r in records if r["correct"])
    n_valid = sum(1 for r in records if r["output_validity"] == "valid")
    n_invalid = n - n_valid
    n_tech = sum(1 for r in records if r["technical_error"])
    acc = n_correct / n
    lo, hi = wilson_interval(n_correct, n)
    summary = {
        "experiment_id": cfg["experiment_id"],
        "mode": "smoke" if args.smoke else "oracle_gate",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "seed": cfg["seed"],
        "prompt_id": PROMPT_ID,
        "system_prompt": SYSTEM_PROMPT,
        "user_template": USER_TEMPLATE,
        "model_repo": repo,
        "model_revision": revision,
        "quantization": cfg["quantization"],
        "license_base": cfg["license_base"],
        "dataset_json": str(dataset_path(cfg)),
        "dataset_commit": cfg["dataset_commit"],
        "dev_patients": split["dev_patients"],
        "n_dev_patients": split["n_dev_patients"],
        "reserved_patients": split["reserved_patients"],
        "n_reserved_patients": split["n_reserved_patients"],
        "n_items": n,
        "n_correct": n_correct,
        "n_valid": n_valid,
        "n_invalid": n_invalid,
        "n_technical_errors": n_tech,
        "accuracy": acc,
        "valid_output_rate": n_valid / n,
        "wilson_95_ci": {"low": lo, "high": hi},
        "wilson_lower_above_chance_20pct": lo > 0.20,
        "decision": None if args.smoke else decision(n_correct, n_valid, n),
        "input_tokens": summarize_numeric(
            [r["prompt_tokens"] for r in records if r["prompt_tokens"] is not None]
        ),
        "generation_tokens": summarize_numeric(
            [r["generation_tokens"] for r in records if r["generation_tokens"] is not None]
        ),
        "latency_s": summarize_numeric([r["end_to_end_latency_s"] for r in records]),
        "peak_metal_memory_gb": summarize_numeric(
            [r["peak_metal_memory_gb"] for r in records if r["peak_metal_memory_gb"] is not None]
        ),
        "process_max_rss_bytes": max(
            (r["process_max_rss_bytes"] for r in records), default=None
        ),
        "hardware": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "python": sys.version,
        },
        "gate_rule": "pass iff accuracy >= 0.50 and valid-output rate >= 0.95",
        "context": "Best-available document-level evidence only. No retrieval baselines. No reserved patients.",
    }
    out_json.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: summary[k] for k in ["n_items", "n_correct", "accuracy", "n_valid", "decision"]}, indent=2))


if __name__ == "__main__":
    main()
