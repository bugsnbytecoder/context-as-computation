#!/usr/bin/env python3
"""Context Baseline Pilot 1. Same 40 items / prompt / parser / model as Oracle Gate 1."""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[1]
ORACLE_EXP = PROJECT / "experiments" / "oracle_gate_1_qwen25_1p5b"
ORACLE_SRC = ORACLE_EXP / "src"
sys.path.insert(0, str(ORACLE_SRC))
sys.path.insert(0, str(ROOT / "src"))

from data import DEV, RESERVED, load_dev_bundle  # noqa: E402
from chunking import chunk_patients  # noqa: E402
from infer import generate_one, load_model  # noqa: E402
from parse import gold_letter, parse_letter  # noqa: E402
from prompt import DOC_SEPARATOR, PROMPT_ID, SYSTEM_PROMPT, USER_TEMPLATE  # noqa: E402
from selection import gold_stats, original_order, select_bm25, select_head, select_random  # noqa: E402
from stats import summarize_numeric, wilson_interval  # noqa: E402

DATE_RE = re.compile(
    r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2}|(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4})\b",
    re.I,
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def assert_unchanged(cfg: dict) -> None:
    prompt_h = sha256_file(ORACLE_SRC / "prompt.py")
    parse_h = sha256_file(ORACLE_SRC / "parse.py")
    if prompt_h != cfg["prompt_py_sha256"] or parse_h != cfg["parse_py_sha256"]:
        raise RuntimeError("Oracle prompt.py or parse.py hash changed; stop for comparability.")


def sep_token_count(tokenizer) -> int:
    ids = tokenizer.encode(DOC_SEPARATOR, add_special_tokens=False)
    return len(list(ids))


def join_chunks(chunks) -> str:
    return DOC_SEPARATOR.join(c.text for c in chunks)


def full_patient_tokens(tokenizer, texts: dict[str, str], ordered_ids: list[str], sep_n: int) -> int:
    n = 0
    for i, tid in enumerate(ordered_ids):
        ids = tokenizer.encode(texts[tid], add_special_tokens=False)
        n += len(list(ids)) + (sep_n if i else 0)
    return n


def chronology_report(patients: dict) -> dict:
    """Inspect header-like dates in repository order. Does not prove clinical chronology."""
    per = {}
    verified = True
    for pid, bundle in patients.items():
        dates = []
        for tid in bundle["text_ids"]:
            head = bundle["texts"][tid][:500]
            found = DATE_RE.findall(head)
            dates.append({"text_id": tid, "header_date_strings": found[:3]})
        # Cannot claim verified chronology from noisy header strings alone.
        per[pid] = dates
        verified = False
    return {
        "chronology_verified": verified,
        "label_allowed": "repository_order_not_recent",
        "note": "Header dates exist but are not a validated clinical timeline. Do not call this recent or chronological.",
        "by_patient": per,
    }


def failure_category(any_gold: bool, correct: bool, validity: str, tech: str | None) -> str:
    if tech:
        return "technical_error"
    if validity != "valid":
        return "invalid_model_output"
    if any_gold and correct:
        return "gold_evidence_present_and_correct"
    if any_gold and not correct:
        return "gold_evidence_present_and_incorrect"
    if (not any_gold) and correct:
        return "gold_evidence_absent_and_correct"
    return "gold_evidence_absent_and_incorrect"


def evaluate_records(records: list[dict], n: int = 40) -> dict:
    n_correct = sum(1 for r in records if r["correct"])
    n_valid = sum(1 for r in records if r["output_validity"] == "valid")
    lo, hi = wilson_interval(n_correct, n)
    by_patient = defaultdict(lambda: [0, 0])
    for r in records:
        by_patient[r["patient_id"]][1] += 1
        by_patient[r["patient_id"]][0] += int(r["correct"])
    fail = defaultdict(int)
    for r in records:
        fail[r["failure_category"]] += 1
    timed = [r for r in records if not r.get("warmup")]
    return {
        "n": n,
        "n_correct": n_correct,
        "accuracy": n_correct / n,
        "wilson_95_ci": {"low": lo, "high": hi},
        "n_valid": n_valid,
        "n_invalid": n - n_valid,
        "valid_output_rate": n_valid / n,
        "n_technical_errors": sum(1 for r in records if r.get("technical_error")),
        "per_patient": {k: {"correct": v[0], "n": v[1], "accuracy": v[0] / v[1]} for k, v in sorted(by_patient.items())},
        "failure_table": dict(fail),
        "any_gold_rate": sum(1 for r in records if r["any_gold"]) / n,
        "all_gold_rate": sum(1 for r in records if r["all_gold"]) / n,
        "mean_document_recall": sum(r["document_recall"] or 0 for r in records) / n,
        "document_context_tokens": summarize_numeric([r["document_context_tokens"] for r in timed]),
        "total_prompt_tokens": summarize_numeric(
            [r["prompt_tokens"] for r in timed if r["prompt_tokens"] is not None]
        ),
        "latency_s": summarize_numeric([r["end_to_end_latency_s"] for r in timed]),
        "peak_metal_memory_gb": summarize_numeric(
            [r["peak_metal_memory_gb"] for r in timed if r["peak_metal_memory_gb"] is not None]
        ),
        "selected_context_ratio": summarize_numeric(
            [r["selected_context_ratio"] for r in timed if r.get("selected_context_ratio") is not None]
        ),
    }


def paired(a: dict[str, bool], b: dict[str, bool]) -> dict:
    ids = sorted(a)
    return {
        "n": len(ids),
        "a_only": sum(1 for i in ids if a[i] and not b[i]),
        "b_only": sum(1 for i in ids if b[i] and not a[i]),
        "both": sum(1 for i in ids if a[i] and b[i]),
        "neither": sum(1 for i in ids if (not a[i]) and (not b[i])),
        "acc_a": sum(a[i] for i in ids) / len(ids),
        "acc_b": sum(b[i] for i in ids) / len(ids),
        "acc_diff_a_minus_b": (sum(a[i] for i in ids) - sum(b[i] for i in ids)) / len(ids),
    }


def load_oracle_correctness() -> dict[str, bool]:
    path = ORACLE_EXP / "results" / "oracle_gate1_predictions.jsonl"
    rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    if len(rows) != 40:
        raise RuntimeError("Oracle predictions are not 40 rows; will not modify or rerun them.")
    return {r["item_id"]: bool(r["correct"]) for r in rows}


def main() -> None:
    t_all = time.perf_counter()
    cfg = json.loads((ROOT / "configs" / "pilot1.json").read_text())
    assert_unchanged(cfg)
    split = json.loads((ROOT / "splits" / "dev_reserved_split.json").read_text())
    dataset = PROJECT / cfg["dataset_json"]
    patients, items = load_dev_bundle(dataset, split)
    if set(patients) & set(RESERVED):
        raise RuntimeError("reserved access")

    model, tokenizer = load_model(cfg["model_repo"], cfg["model_revision"])
    sep_n = sep_token_count(tokenizer)
    chunks_by_patient = chunk_patients(
        tokenizer, patients, cfg["chunk_size_tokens"], cfg["chunk_overlap_tokens"]
    )
    chrono = chronology_report(patients)
    full_tok = {
        pid: full_patient_tokens(tokenizer, b["texts"], b["text_ids"], sep_n)
        for pid, b in patients.items()
    }

    conditions = []
    # Build manifests before any scored generation.
    for item in items:
        pid = item["patient_id"]
        chs = chunks_by_patient[pid]
        gold = item["evidence_text_ids"]
        query = item["question"]  # BM25 query: question only
        specs = [
            ("long_same_patient_16k", *select_head(chs, cfg["budget_long"], sep_n), None),
            ("repository_head_2048", *select_head(chs, cfg["budget_2048"], sep_n), None),
        ]
        rand_out = []
        for seed in cfg["random_seeds"]:
            sel, used = select_random(chs, cfg["budget_2048"], sep_n, seed)
            rand_out.append((f"random_2048_{seed}", sel, used, seed))
        bm_sel, bm_used, _scores = select_bm25(chs, cfg["budget_2048"], sep_n, query)
        specs.append(("bm25_2048", bm_sel, bm_used, None))
        specs.extend(rand_out)
        for name, sel, used, seed in specs:
            g = gold_stats(sel, gold)
            conditions.append(
                {
                    "condition": name,
                    "item_id": item["item_id"],
                    "patient_id": pid,
                    "question_no": item["question_no"],
                    "seed": seed,
                    "budget": cfg["budget_long"] if name.startswith("long_") else cfg["budget_2048"],
                    "document_context_tokens": used,
                    "n_chunks": len(sel),
                    "chunk_ids": [c.chunk_id for c in sel],
                    "text_ids": [c.text_id for c in sel],
                    "full_patient_document_tokens": full_tok[pid],
                    "selected_context_ratio": (used / full_tok[pid]) if full_tok[pid] else None,
                    **g,
                    "_selected": sel,
                    "_item": item,
                }
            )

    # Drop selected objects later; save compact manifests
    compact = []
    for row in conditions:
        d = {k: v for k, v in row.items() if not k.startswith("_")}
        compact.append(d)
    (ROOT / "manifests" / "selections.jsonl").write_text(
        "\n".join(json.dumps(x) for x in compact) + "\n"
    )
    (ROOT / "manifests" / "chronology.json").write_text(json.dumps(chrono, indent=2) + "\n")
    (ROOT / "manifests" / "items.json").write_text(
        json.dumps(
            [{"item_id": i["item_id"], "patient_id": i["patient_id"], "question_no": i["question_no"], "evidence_text_ids": i["evidence_text_ids"]} for i in items],
            indent=2,
        )
        + "\n"
    )

    # Warm-up (not scored, not in latency summary)
    warmup_item = dict(items[0])
    warmup_sel = original_order(chunks_by_patient[items[0]["patient_id"]])[:3]
    warmup_item["best_available_documents"] = [{"text_id": c.chunk_id, "text": c.text} for c in warmup_sel]
    warmup_item["context_label"] = "warmup"
    warmup_log = []
    for i in range(cfg["n_warmup"]):
        w = generate_one(model, tokenizer, warmup_item, max_tokens=cfg["max_tokens"])
        warmup_log.append({"i": i, "latency_s": w["end_to_end_latency_s"], "technical_error": w["technical_error"]})
    (ROOT / "logs" / "warmup.json").write_text(json.dumps(warmup_log, indent=2) + "\n")

    pred_path = ROOT / "results" / "predictions.jsonl"
    scored = []
    with pred_path.open("w") as pf:
        for row in conditions:
            item = dict(row["_item"])
            sel = row["_selected"]
            item["best_available_documents"] = [{"text_id": c.chunk_id, "text": c.text} for c in sel]
            item["context_label"] = row["condition"]
            gen = generate_one(model, tokenizer, item, max_tokens=cfg["max_tokens"])
            gold = gold_letter(item)
            letter, validity = parse_letter(gen["raw_output"])
            correct = validity == "valid" and letter == gold
            rec = {
                **{k: v for k, v in row.items() if not k.startswith("_")},
                "raw_output": gen["raw_output"],
                "prompt_tokens": gen["prompt_tokens"],
                "generation_tokens": gen["generation_tokens"],
                "end_to_end_latency_s": gen["end_to_end_latency_s"],
                "peak_metal_memory_gb": gen["peak_metal_memory_gb"],
                "process_max_rss_bytes": gen["process_max_rss_bytes"],
                "technical_error": gen["technical_error"],
                "gold_letter": gold,
                "parsed_letter": letter,
                "output_validity": validity,
                "correct": correct,
            }
            rec["failure_category"] = failure_category(
                rec["any_gold"], correct, validity, gen["technical_error"]
            )
            scored.append(rec)
            pf.write(json.dumps({k: v for k, v in rec.items() if k != "raw_output" or True}) + "\n")
            pf.flush()
            print(
                rec["condition"],
                rec["item_id"],
                rec["output_validity"],
                rec["parsed_letter"],
                rec["gold_letter"],
                "OK" if rec["correct"] else "WRONG",
                "gold" if rec["any_gold"] else "nogene",
                flush=True,
            )

    by_cond = defaultdict(list)
    for r in scored:
        by_cond[r["condition"]].append(r)

    summaries = {}
    for name, recs in by_cond.items():
        recs = sorted(recs, key=lambda x: x["item_id"])
        summaries[name] = evaluate_records(recs)

    # random mean of accuracies (not pooled outputs)
    rand_names = [f"random_2048_{s}" for s in cfg["random_seeds"]]
    rand_acc = [summaries[n]["accuracy"] for n in rand_names]
    random_mean_acc = sum(rand_acc) / len(rand_acc)

    oracle_corr = load_oracle_correctness()
    corr_maps = {"gold_documents_oracle": oracle_corr}
    for name, recs in by_cond.items():
        corr_maps[name] = {r["item_id"]: r["correct"] for r in recs}

    pairs = {}
    names = ["gold_documents_oracle", "long_same_patient_16k", "repository_head_2048", "bm25_2048"] + rand_names
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            pairs[f"{a}__vs__{b}"] = paired(corr_maps[a], corr_maps[b])

    bm = summaries["bm25_2048"]
    head = summaries["repository_head_2048"]
    bm25_rule = {
        "accuracy_ge_50": bm["accuracy"] >= 0.50,
        "accuracy_ge_random_mean": bm["accuracy"] >= random_mean_acc,
        "accuracy_ge_repository_head": bm["accuracy"] >= head["accuracy"],
        "any_gold_rate": bm["any_gold_rate"],
        "clear_majority_defined_as": ">= 0.50 of questions with at least one gold supporting document",
        "any_gold_ge_50": bm["any_gold_rate"] >= 0.50,
        "overall": (
            "Pass"
            if (
                bm["accuracy"] >= 0.50
                and bm["accuracy"] >= random_mean_acc
                and bm["accuracy"] >= head["accuracy"]
                and bm["any_gold_rate"] >= 0.50
            )
            else "Fail"
        ),
    }

    oracle_summary = json.loads((ORACLE_EXP / "results" / "oracle_gate1.json").read_text())
    out = {
        "experiment_id": cfg["experiment_id"],
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total_runtime_s": time.perf_counter() - t_all,
        "model_repo": cfg["model_repo"],
        "model_revision": cfg["model_revision"],
        "dataset_commit": cfg["dataset_commit"],
        "prompt_id": PROMPT_ID,
        "prompt_unchanged": True,
        "parser_unchanged": True,
        "dev_patients": DEV,
        "reserved_patients_accessed": False,
        "chronology": {"chronology_verified": chrono["chronology_verified"], "note": chrono["note"]},
        "longhealth_bm25": "LongHealth repository has no BM25/retrieval implementation. This pilot uses local Okapi BM25 on same-patient 256-token chunks; query is question text only.",
        "warmup": warmup_log,
        "oracle_gate_1_reference": {
            "n_correct": oracle_summary["n_correct"],
            "accuracy": oracle_summary["accuracy"],
            "wilson_95_ci": oracle_summary["wilson_95_ci"],
            "n_valid": oracle_summary["n_valid"],
            "not_rerun": True,
            "variable_length": True,
            "input_tokens": oracle_summary["input_tokens"],
        },
        "conditions": summaries,
        "random_mean_accuracy": random_mean_acc,
        "paired_differences": pairs,
        "bm25_decision_rule": bm25_rule,
        "long_vs_oracle_acc_diff": summaries["long_same_patient_16k"]["accuracy"] - oracle_summary["accuracy"],
        "long_vs_bm25_acc_diff": summaries["long_same_patient_16k"]["accuracy"] - bm["accuracy"],
        "system_prompt": SYSTEM_PROMPT,
        "user_template": USER_TEMPLATE,
        "sep_tokens": sep_n,
    }
    (ROOT / "results" / "aggregate.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({
        "runtime_s": out["total_runtime_s"],
        "random_mean": random_mean_acc,
        "bm25_rule": bm25_rule,
        "acc": {k: v["accuracy"] for k, v in summaries.items()},
    }, indent=2))


if __name__ == "__main__":
    main()
