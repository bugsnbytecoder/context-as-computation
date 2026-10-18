"""Run the frozen synthetic mechanism benchmark. No clinical files."""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import shutil
import subprocess
import time
from pathlib import Path

from transformers import AutoTokenizer

from cac.llama31_feasibility import power_status, sha256_file
from cac.parse import parse_letter
from cac.synthetic_explanation import atomic_json, call_identity, call_is_verified, write_call_unless_verified
from cac.synthetic_mechanism import (
    BUDGET_4K,
    COMMON,
    SEED,
    TIMING_CONDITIONS,
    TIMING_ITEMS,
    bootstrap_diffs,
    build_conditions,
    classify_signal,
    corrected_interval,
    packet_identity,
    validate_benchmark,
)
from cac.template_fairness import canonical_message, render_native
from cac.verified_evidence_pilot import exact_binom_twosided, holm

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "artifacts" / "synthetic_mechanism"
CALLS = STATE / "calls"
PROTOCOL = ROOT / "docs" / "protocols" / "SYNTHETIC_MECHANISM_BENCHMARK_v1.md"
CONFIG = ROOT / "configs" / "synthetic_mechanism_benchmark_v1.json"
MODELS = {
    "llama32_1b": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-1B-Instruct-mlx-4bit",
    "llama32_3b": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-3B-Instruct-mlx-4bit",
    "llama31_8b": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.1-8B-Instruct-mlx-4bit",
}
FINGERPRINTS = {
    "llama32_1b": {
        "revision": "9213176726f574b556790deb65791e0c5aa438b6",
        "files": {
            "config.json": "44606383117cdb27a71cd6e47bd3c0c61dbe0aab2c42c7c9402d1cc7264f1160",
            "tokenizer.json": "6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b",
            "model.safetensors": "69dedb12a33e97738dc79622fb4bb79d55b5ea7557f9e2181b18c9791a84f877",
        },
    },
    "llama32_3b": {
        "revision": "0cb88a4f764b7a12671c53f0838cd831a0843b95",
        "files": {
            "config.json": "044d0f298f5ea8503143b32af701d3b8f8f68dd20fa7edac560ebf52284f4c2a",
            "tokenizer.json": "6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b",
            "model.safetensors": "69111688464f655efd55cd444df44ecd265ac4c2d27d9d77741c53f141f3c395",
        },
    },
    "llama31_8b": {
        "revision": "0e9e39f249a16976918f6564b8830bc894c89659",
        "files": {
            "config.json": "c04abd4ff9e86be6468d19a40a217360b2a2e59c987e30e8fd9c32f0031fc040",
            "model.safetensors": "fe36d962309a5c379bc203996f56a6dde228652d0bb3ed78d4bf60dc9ea7da6c",
        },
    },
}
LENGTH_CONTRASTS = (
    ("c2_medium_neutral", "c1_short_clean", "length_4k_vs_1k"),
    ("c3_long_neutral", "c2_medium_neutral", "length_8k_vs_4k"),
    ("c3_long_neutral", "c1_short_clean", "length_8k_vs_1k"),
)
COMPOSITION_CONTRASTS = (
    ("c4_irrelevance", "c2_medium_neutral", "irrelevance_vs_neutral"),
    ("c5_redundancy", "c2_medium_neutral", "redundancy_vs_neutral"),
    ("c6_contradiction", "c2_medium_neutral", "contradiction_vs_neutral"),
    ("c10_lexical_lure", "c2_medium_neutral", "lure_vs_neutral"),
)
POSITION_CONTRASTS = (
    ("c8_evidence_middle", "c7_evidence_early", "middle_vs_early"),
    ("c9_evidence_late", "c8_evidence_middle", "late_vs_middle"),
    ("c9_evidence_late", "c7_evidence_early", "late_vs_early"),
)
TASK_CONTRASTS = (
    ("c11_staleness", "c2_medium_neutral", "staleness_vs_neutral", "temporal"),
    ("c12_evidence_dispersion", "c2_medium_neutral", "dispersion_vs_neutral", "composition"),
)
INTERACTIONS = (
    "length_8k_vs_1k",
    "contradiction_vs_neutral",
    "late_vs_early",
    "staleness_vs_neutral",
    "dispersion_vs_neutral",
)


def _sha_text(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _prompt_ok(tokenizer, ids: list[int], item: dict) -> bool:
    document = tokenizer.decode(ids)
    message = canonical_message(document=document, question=item["question"], choices=item["choices"])
    prompt = render_native(tokenizer, message)
    prompt_ids = tokenizer.encode(prompt, add_special_tokens=False)
    width = len(ids)
    return any(prompt_ids[index : index + width] == ids for index in range(0, len(prompt_ids) - width + 1))


def _public_packet(packet: dict) -> dict:
    items = []
    for item in packet["items"]:
        items.append(
            {
                "item_id": item["item_id"],
                "family": item["family"],
                "question": item["question"],
                "choices": item["choices"],
                "gold": item["gold"],
                "lure_letter": item["lure_letter"],
                "conflict_letter": item["conflict_letter"],
                "conditions": item["conditions"],
            }
        )
    return {"seed": SEED, "identity": packet_identity(packet), "items": items}


def prepare() -> dict:
    started = time.perf_counter()
    canonical = AutoTokenizer.from_pretrained(MODELS["llama32_3b"], local_files_only=True)
    packet = build_conditions(canonical)
    errors = validate_benchmark(canonical, packet)
    if errors:
        raise RuntimeError("validation failed: " + "; ".join(errors[:8]))
    others = {
        name: AutoTokenizer.from_pretrained(path, local_files_only=True)
        for name, path in MODELS.items()
        if name != "llama32_3b"
    }
    calls = 0
    for item in packet["items"]:
        for name, ids in item["conditions"].items():
            calls += 1
            text = canonical.decode(ids)
            for model_name, tokenizer in {"llama32_3b": canonical, **others}.items():
                if tokenizer.encode(text, add_special_tokens=False) != ids:
                    raise RuntimeError(f"tokenizer mismatch {item['item_id']} {name} {model_name}")
                if not _prompt_ok(tokenizer, ids, item):
                    raise RuntimeError(f"prompt span failed {item['item_id']} {name} {model_name}")
    if calls != 640:
        raise RuntimeError(f"expected 640 item-conditions, found {calls}")
    identity = packet_identity(packet)
    atomic_json(STATE / "packet.json", _public_packet(packet))
    summary = {
        "seed": SEED,
        "n_items": 60,
        "n_item_conditions": calls,
        "identity_sha256": identity,
        "protocol_sha256": _sha_text(PROTOCOL),
        "config_sha256_before_inference": _sha_text(CONFIG),
        "validation_errors": 0,
        "document_token_ids_equal": True,
        "prompt_span_ok": True,
        "construction_seconds": round(time.perf_counter() - started, 3),
        "families": {"single_fact": 20, "temporal": 20, "composition": 20},
        "gold_letters_each": 12,
        "common_conditions": list(COMMON),
    }
    atomic_json(ROOT / "docs" / "planning" / "synthetic_mechanism_validation.json", summary)
    atomic_json(STATE / "freeze.json", summary)
    print("PREPARED", calls, identity[:12], flush=True)
    return summary


def verify_fingerprints() -> dict:
    checked = {}
    for model_id, spec in FINGERPRINTS.items():
        folder = MODELS[model_id]
        config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        quant = config.get("quantization") or {}
        if quant.get("bits") != 4 or quant.get("group_size") != 64:
            raise RuntimeError(f"{model_id}: quantization is not 4-bit group 64")
        files = {}
        for name, expected in spec["files"].items():
            observed = sha256_file(folder / name)
            if observed != expected:
                raise RuntimeError(f"fingerprint mismatch {model_id} {name}")
            files[name] = observed
        checked[model_id] = {"revision": spec["revision"], "quantization": quant, "files": files}
    return checked


def _identity(model_id: str, item: dict, condition_id: str) -> str:
    return call_identity(
        model_id,
        {
            "condition_id": f"{item['item_id']}__{condition_id}",
            "seed": SEED,
            "gold": item["gold"],
            "requested_document_tokens": len(item["conditions"][condition_id]),
            "document_token_ids": item["conditions"][condition_id],
        },
    )


def _generate(model, tokenizer, item: dict, condition_id: str) -> dict:
    import mlx.core as mx
    from mlx_lm.generate import stream_generate
    from mlx_lm.sample_utils import make_sampler

    ids = item["conditions"][condition_id]
    document = tokenizer.decode(ids)
    prompt = render_native(tokenizer, canonical_message(document=document, question=item["question"], choices=item["choices"]))
    prompt_ids = tokenizer.encode(prompt, add_special_tokens=False)
    present = any(prompt_ids[index : index + len(ids)] == ids for index in range(0, len(prompt_ids) - len(ids) + 1))
    try:
        mx.reset_peak_memory()
    except Exception:
        mx.metal.reset_peak_memory()
    sampler = make_sampler(temp=0.0, top_p=0.0)
    started = time.perf_counter()
    first = None
    pieces = []
    finish = None
    for response in stream_generate(model, tokenizer, prompt, max_tokens=64, sampler=sampler):
        if first is None:
            first = time.perf_counter()
        pieces.append(response.text)
        finish = getattr(response, "finish_reason", None)
    finished = time.perf_counter()
    completion = "".join(pieces)
    letter, status = parse_letter(completion)
    prompt_seconds = (first - started) if first else None
    generate_seconds = (finished - first) if first else None
    generated = tokenizer.encode(completion, add_special_tokens=False)
    return {
        "completed": True,
        "error": None,
        "requested_document_tokens": len(ids),
        "document_ids_present_in_prompt": present,
        "prompt_tokens": len(prompt_ids),
        "generated_tokens": len(generated),
        "parsed_answer": letter,
        "parser_status": status,
        "correct": bool(letter) and letter == item["gold"],
        "latency_seconds": round(finished - started, 4),
        "prompt_seconds": None if prompt_seconds is None else round(prompt_seconds, 4),
        "generate_seconds": None if generate_seconds is None else round(generate_seconds, 4),
        "peak_metal_gb": round(mx.get_peak_memory() / (1024**3), 4),
        "finish_reason": finish,
        "generation_hit_cap": finish == "length",
        "silent_truncation": not present,
    }


def _call_path(model_id: str, item_id: str, condition_id: str) -> Path:
    return CALLS / f"{model_id}__{item_id}__{condition_id}.json"


def run_accuracy(packet: dict) -> None:
    from mlx_lm import load

    planned = [(model_id, item, name) for model_id in MODELS for item in packet["items"] for name in item["conditions"]]
    done = 0
    for model_id, path in MODELS.items():
        print(f"ACCURACY {model_id} loading", flush=True)
        model, tokenizer = load(str(path))
        skipped = 0
        for item in packet["items"]:
            for condition_id in item["conditions"]:
                destination = _call_path(model_id, item["item_id"], condition_id)
                identity = _identity(model_id, item, condition_id)
                if destination.is_file() and call_is_verified(json.loads(destination.read_text(encoding="utf-8")), identity):
                    done += 1
                    skipped += 1
                    continue
                row = None
                for attempt in (1, 2):
                    try:
                        row = _generate(model, tokenizer, item, condition_id)
                        break
                    except Exception as exc:
                        atomic_json(STATE / "retries.json", {"model_id": model_id, "item_id": item["item_id"], "condition_id": condition_id, "attempt": attempt, "error_type": type(exc).__name__})
                        if attempt == 2:
                            raise
                if row["silent_truncation"]:
                    raise RuntimeError(f"prompt truncation {model_id} {item['item_id']} {condition_id}")
                payload = {**row, "identity": identity, "model_id": model_id, "item_id": item["item_id"], "condition_id": condition_id, "family": item["family"], "gold": item["gold"]}
                write_call_unless_verified(destination, payload, identity)
                done += 1
                if done % 20 == 0:
                    print(f"PROGRESS {done}/{len(planned)}", flush=True)
        del model
        gc.collect()
        try:
            import mlx.core as mx

            mx.clear_cache()
        except Exception:
            pass
        print(f"ACCURACY {model_id} done {done}/{len(planned)} skipped {skipped}", flush=True)
    print(f"PROGRESS {done}/{len(planned)}", flush=True)


def run_timing(packet: dict) -> dict:
    from mlx_lm import load

    by_id = {item["item_id"]: item for item in packet["items"]}
    rows = []
    planned = len(MODELS) * len(TIMING_ITEMS) * len(TIMING_CONDITIONS) * 5
    done = 0
    print(f"TIMING 0/{planned}", flush=True)
    for model_id, path in MODELS.items():
        print(f"TIMING {model_id} loading", flush=True)
        model, tokenizer = load(str(path))
        for item_id in TIMING_ITEMS:
            item = by_id[item_id]
            for condition_id in TIMING_CONDITIONS:
                for repeat in range(5):
                    measured = _generate(model, tokenizer, item, condition_id)
                    done += 1
                    label = "warmup" if repeat < 2 else "measured"
                    print(f"TIMING {done}/{planned} {model_id} {item_id} {condition_id} {label}", flush=True)
                    if repeat >= 2:
                        rows.append(
                            {
                                "model_id": model_id,
                                "item_id": item_id,
                                "condition_id": condition_id,
                                "latency_seconds": measured["latency_seconds"],
                                "prompt_seconds": measured["prompt_seconds"],
                                "generate_seconds": measured["generate_seconds"],
                                "peak_metal_gb": measured["peak_metal_gb"],
                                "prompt_tokens": measured["prompt_tokens"],
                                "generated_tokens": measured["generated_tokens"],
                            }
                        )
        del model
        gc.collect()
    summary = {"warmups_discarded": 2, "measured_repeats": 3, "rows": rows}
    atomic_json(STATE / "timing.json", summary)
    return summary


def _rows(calls: list[dict], model_id: str, condition_id: str, family: str | None = None) -> dict[str, dict]:
    selected = [row for row in calls if row["model_id"] == model_id and row["condition_id"] == condition_id and (family is None or row["family"] == family)]
    return {row["item_id"]: row for row in selected}


def _contrast(calls, model_id, left_name, right_name, label, family_size, family=None):
    left = _rows(calls, model_id, left_name, family)
    right = _rows(calls, model_id, right_name, family)
    shared = sorted(set(left) & set(right))
    left_correct = [bool(left[item]["correct"]) for item in shared]
    right_correct = [bool(right[item]["correct"]) for item in shared]
    diffs = bootstrap_diffs(right_correct, left_correct, f"{model_id}:{label}")
    low, high = corrected_interval(diffs, family_size)
    point = (sum(left_correct) - sum(right_correct)) / len(shared)
    lost = gained = valid_lost = valid_gained = 0
    for item in shared:
        baseline = right[item]
        changed = left[item]
        if baseline["correct"] and not changed["correct"]:
            lost += 1
            valid_lost += int(changed["parser_status"] == "valid")
        elif changed["correct"] and not baseline["correct"]:
            gained += 1
            valid_gained += int(changed["parser_status"] == "valid")
    content = valid_lost if point < 0 else valid_gained if point > 0 else 0
    return {
        "n": len(shared),
        "difference": round(point, 4),
        "interval": [low, high],
        "interval_excludes_zero": low > 0 or high < 0,
        "correct_to_incorrect": lost,
        "incorrect_to_correct": gained,
        "content_flips": content,
        "invalid_only": content == 0 and ((point < 0 and lost > 0) or (point > 0 and gained > 0)),
        "p_unadjusted": exact_binom_twosided(lost, lost + gained),
    }


def analyze(packet: dict, timing: dict | None) -> dict:
    calls = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(CALLS.glob("*.json"))]
    accuracy = {}
    for model_id in MODELS:
        accuracy[model_id] = {}
        for condition_id in COMMON + ("c11_staleness", "c12_evidence_dispersion"):
            rows = [row for row in calls if row["model_id"] == model_id and row["condition_id"] == condition_id]
            if not rows:
                continue
            correct = sum(1 for row in rows if row["correct"])
            accuracy[model_id][condition_id] = {
                "n": len(rows),
                "n_correct": correct,
                "accuracy": round(correct / len(rows), 4),
                "invalid": sum(1 for row in rows if row["parser_status"] != "valid"),
            }
    families = (
        ("length", LENGTH_CONTRASTS, None, 9),
        ("composition", COMPOSITION_CONTRASTS, None, 12),
        ("position", POSITION_CONTRASTS, None, 9),
    )
    contrasts = {}
    holm_rows = []
    signals = {}
    for family_name, spec, _unused, family_size in families:
        contrasts[family_name] = {}
        per_label = {}
        family_p = []
        for left, right, label in spec:
            contrasts[family_name][label] = {}
            per_label[label] = {}
            for model_id in MODELS:
                row = _contrast(calls, model_id, left, right, label, family_size)
                contrasts[family_name][label][model_id] = row
                per_label[label][model_id] = row
                if row["p_unadjusted"] is not None:
                    family_p.append((f"{model_id}:{label}", row["p_unadjusted"]))
        holm_rows.extend({**row, "family": family_name} for row in holm(family_p))
        for label, model_rows in per_label.items():
            signals[label] = classify_signal(model_rows)
    task_rows = {}
    contrasts["task_specific"] = {}
    family_p = []
    for left, right, label, family in TASK_CONTRASTS:
        contrasts["task_specific"][label] = {}
        task_rows[label] = {}
        for model_id in MODELS:
            row = _contrast(calls, model_id, left, right, label, 6, family)
            contrasts["task_specific"][label][model_id] = row
            task_rows[label][model_id] = row
            if row["p_unadjusted"] is not None:
                family_p.append((f"{model_id}:{label}", row["p_unadjusted"]))
        signals[label] = classify_signal(task_rows[label])
    holm_rows.extend({**row, "family": "task_specific"} for row in holm(family_p))
    interactions = {}
    interaction_p = []
    for label in INTERACTIONS:
        source = None
        for group in contrasts.values():
            if label in group:
                source = group[label]
        if source is None:
            continue
        effect_1b = source["llama32_1b"]["difference"]
        effect_8b = source["llama31_8b"]["difference"]
        interactions[label] = {"effect_8b_minus_1b": round(effect_8b - effect_1b, 4)}
    family_accuracy = {}
    for model_id in MODELS:
        family_accuracy[model_id] = {}
        for family in ("single_fact", "temporal", "composition"):
            rows = [row for row in calls if row["model_id"] == model_id and row["family"] == family and row["condition_id"] == "c2_medium_neutral"]
            correct = sum(1 for row in rows if row["correct"])
            family_accuracy[model_id][family] = {"n": len(rows), "n_correct": correct, "accuracy": round(correct / len(rows), 4) if rows else None}
    agreement = []
    for condition_id in COMMON:
        comparable = same = 0
        item_ids = sorted({row["item_id"] for row in calls if row["condition_id"] == condition_id})
        for item_id in item_ids:
            letters = [row["parsed_answer"] for row in calls if row["item_id"] == item_id and row["condition_id"] == condition_id]
            if len(letters) == 3:
                comparable += 1
                same += int(len(set(letters)) == 1)
        agreement.append({"condition_id": condition_id, "n": comparable, "exact_agreement": same})
    public = {
        "n_items": 60,
        "n_calls": len(calls),
        "identity_sha256": packet["identity"],
        "accuracy": accuracy,
        "family_accuracy_neutral_4k": family_accuracy,
        "contrasts": contrasts,
        "signals": signals,
        "interactions_8b_minus_1b": interactions,
        "holm": holm_rows,
        "cross_model_exact_agreement": agreement,
        "timing_summary": _timing_public(timing),
        "silent_truncation": sum(1 for row in calls if row.get("silent_truncation")),
        "generation_hit_cap": sum(1 for row in calls if row.get("generation_hit_cap")),
    }
    atomic_json(ROOT / "docs" / "planning" / "synthetic_mechanism_results.json", public)
    print("CALLS", len(calls), flush=True)
    return public


def _timing_public(timing: dict | None) -> dict | None:
    if not timing:
        return None
    grouped = {}
    for row in timing["rows"]:
        key = f"{row['model_id']}|{row['condition_id']}"
        grouped.setdefault(key, []).append(row)
    summary = {}
    for key, rows in grouped.items():
        summary[key] = {
            "n": len(rows),
            "mean_latency_seconds": round(sum(row["latency_seconds"] for row in rows) / len(rows), 4),
            "max_peak_metal_gb": max(row["peak_metal_gb"] for row in rows),
            "mean_prompt_tokens_per_second": round(sum(row["prompt_tokens"] / row["prompt_seconds"] for row in rows if row["prompt_seconds"]) / len(rows), 3),
            "mean_generated_tokens_per_second": round(sum(row["generated_tokens"] / row["generate_seconds"] for row in rows if row["generate_seconds"]) / len(rows), 3),
        }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--analyze-only", action="store_true")
    args = parser.parse_args()
    if args.analyze_only:
        packet = json.loads((STATE / "packet.json").read_text(encoding="utf-8"))
        timing = json.loads((STATE / "timing.json").read_text(encoding="utf-8")) if (STATE / "timing.json").is_file() else None
        analyze(packet, timing)
        return
    summary = prepare()
    if args.prepare_only:
        return
    if _sha_text(PROTOCOL) != summary["protocol_sha256"]:
        raise RuntimeError("protocol changed after the freeze")
    free_gb = shutil.disk_usage(ROOT).free / (1024**3)
    power = power_status(subprocess.check_output(["pmset", "-g", "batt"], text=True))
    atomic_json(STATE / "operations.json", {"free_gb": round(free_gb, 2), "power": power})
    if free_gb < 5:
        raise RuntimeError("not enough free disk for checkpoints")
    atomic_json(STATE / "fingerprints.json", verify_fingerprints())
    packet = json.loads((STATE / "packet.json").read_text(encoding="utf-8"))
    run_accuracy(packet)
    timing = run_timing(packet)
    analyze(packet, timing)


if __name__ == "__main__":
    main()
