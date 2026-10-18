"""Run one greedy synthetic generation per validated condition.

Llama 3.1 8B is included only when its feasibility decision is pass or
conditional_pass. This script does not download a fallback model.
"""

from __future__ import annotations

import argparse
import gc
import json
import time
from pathlib import Path

from transformers import AutoTokenizer

from cac.llama31_feasibility import assert_no_clinical_content
from cac.prompts import LLAMA_PROMPT_ID, build_messages
from cac.secrets import load_project_env
from cac.synthetic_explanation import (
    BUDGET,
    atomic_json,
    build_fixtures,
    call_identity,
    call_is_verified,
    classify_tokenizer_fairness,
    validate_fixtures,
    write_call_unless_verified,
)

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "artifacts" / "feasibility" / "synthetic_explanation"
CALLS = STATE / "calls"
CANONICAL = ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-3B-Instruct-mlx-4bit"
EIGHT_B = ROOT / "artifacts" / "models" / "meta-llama-Llama-3.1-8B-Instruct-mlx-4bit"
MODELS = {
    "llama32_1b": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-1B-Instruct-mlx-4bit",
    "llama32_3b": CANONICAL,
}


def _item(condition: dict) -> dict:
    choices = condition["choices"]
    return {
        "question": condition["question"],
        "answer_a": choices["A"],
        "answer_b": choices["B"],
        "answer_c": choices["C"],
        "answer_d": choices["D"],
        "answer_e": choices["E"],
    }


def prepare() -> tuple[list[dict], dict]:
    load_project_env()
    canonical = AutoTokenizer.from_pretrained(CANONICAL, local_files_only=True)
    first = build_fixtures(canonical)
    second = build_fixtures(canonical)
    if [item["document_token_ids"] for item in first] != [item["document_token_ids"] for item in second]:
        raise RuntimeError("Fixture generation was not deterministic.")
    evidence = canonical.encode(
        "The town garden keeps red marbles beside the library books.",
        add_special_tokens=False,
    )
    errors = validate_fixtures(first, evidence_ids=evidence)
    if errors:
        raise RuntimeError("Fixture validation failed: " + "; ".join(errors))
    other = AutoTokenizer.from_pretrained(MODELS["llama32_1b"], local_files_only=True)
    fairness = classify_tokenizer_fairness(
        {item["condition_id"]: item["document_token_ids"] for item in first},
        {"llama32_1b": other},
    )
    atomic_json(
        STATE / "fixtures_validated.json",
        {
            "condition_count": len(first),
            "validation_errors": errors,
            "tokenizer_fairness": fairness["rule"],
            "exact_token_equality": fairness["exact_token_equality"],
            "seed": first[0]["seed"],
            "fixed_budget": BUDGET,
        },
    )
    return first, fairness


def _generate(model, tokenizer, condition: dict) -> dict:
    import mlx.core as mx
    from mlx_lm.generate import stream_generate
    from mlx_lm.sample_utils import make_sampler

    messages = build_messages(_item(condition), condition["document_text"], LLAMA_PROMPT_ID)
    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    prompt_ids = tokenizer.encode(prompt, add_special_tokens=False)
    document_ids = condition["document_token_ids"]
    present = False
    for index in range(0, len(prompt_ids) - len(document_ids) + 1):
        if prompt_ids[index : index + len(document_ids)] == document_ids:
            present = True
            break
    try:
        mx.reset_peak_memory()
    except Exception:
        mx.metal.reset_peak_memory()
    sampler = make_sampler(temp=0.0, top_p=0.0)
    started = time.perf_counter()
    pieces = []
    finish = None
    for response in stream_generate(model, tokenizer, prompt, max_tokens=64, sampler=sampler):
        pieces.append(response.text)
        finish = getattr(response, "finish_reason", None)
    elapsed = time.perf_counter() - started
    completion = "".join(pieces)
    assert_no_clinical_content(condition["document_text"] + "\n" + completion)
    from cac.parse import parse_letter

    letter, status = parse_letter(completion)
    generated = tokenizer.encode(completion, add_special_tokens=False)
    return {
        "requested_document_tokens": condition["requested_document_tokens"],
        "effective_document_tokens": len(document_ids) if present else None,
        "document_ids_present_in_prompt": present,
        "prompt_overhead_tokens": len(prompt_ids) - len(document_ids) if present else None,
        "total_prompt_tokens": len(prompt_ids),
        "generated_tokens": len(generated),
        "parsed_answer": letter,
        "parser_status": status,
        "latency_seconds": round(elapsed, 4),
        "peak_metal_gb": round(mx.get_peak_memory() / (1024**3), 4),
        "finish_reason": finish,
        "silent_truncation": (not present) or finish == "length",
        "completion_sha256": __import__("hashlib").sha256(completion.encode()).hexdigest(),
    }


def run_models(fixtures: list[dict], models: dict[str, Path] | None = None) -> list[dict]:
    from mlx_lm import load

    saved = []
    for model_id, path in (models or MODELS).items():
        atomic_json(STATE / f"load_{model_id}.json", {"model_id": model_id, "status": "loading"})
        model, tokenizer = load(str(path))
        atomic_json(STATE / f"load_{model_id}.json", {"model_id": model_id, "status": "loaded"})
        for condition in fixtures:
            identity = call_identity(model_id, condition)
            destination = CALLS / f"{model_id}__{condition['condition_id']}.json"
            if destination.is_file() and call_is_verified(json.loads(destination.read_text()), identity):
                saved.append(json.loads(destination.read_text()))
                continue
            row = _generate(model, tokenizer, condition)
            payload = {
                "completed": True,
                "error": None,
                "identity": identity,
                "model_id": model_id,
                "condition_id": condition["condition_id"],
                "manipulation": condition["manipulation"],
                "role": condition["role"],
                "gold": condition["gold"],
                **row,
            }
            saved.append(write_call_unless_verified(destination, payload, identity))
            print(f"DONE {model_id} {condition['condition_id']}", flush=True)
        del model
        gc.collect()
        try:
            import mlx.core as mx

            mx.clear_cache()
        except Exception:
            pass
        atomic_json(STATE / f"load_{model_id}.json", {"model_id": model_id, "status": "released"})
    return saved


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--only", choices=["llama31_8b"])
    args = parser.parse_args()
    fixtures, fairness = prepare()
    if args.prepare_only:
        print(f"PREPARED {len(fixtures)} {fairness['rule']}")
        return
    if args.only == "llama31_8b":
        if not EIGHT_B.exists():
            raise SystemExit("Llama 3.1 8B MLX model is not present. No fallback was downloaded.")
        eight = AutoTokenizer.from_pretrained(EIGHT_B, local_files_only=True)
        eight_fairness = classify_tokenizer_fairness(
            {item["condition_id"]: item["document_token_ids"] for item in fixtures},
            {"llama31_8b": eight},
        )
        atomic_json(STATE / "tokenizer_fairness_llama31_8b.json", eight_fairness)
        rows = run_models(fixtures, {"llama31_8b": EIGHT_B})
        atomic_json(
            STATE / "aggregate_llama31_8b.json",
            {
                "call_count": len(rows),
                "condition_count": len(fixtures),
                "context_token_fairness": eight_fairness["rule"],
                "exact_context_token_equality": eight_fairness["exact_token_equality"],
                "models": ["llama31_8b"],
                "preserved_existing_models": ["llama32_1b", "llama32_3b"],
            },
        )
        print(f"CALLS {len(rows)} {eight_fairness['rule']}")
        return
    rows = run_models(fixtures)
    atomic_json(
        STATE / "aggregate.json",
        {
            "call_count": len(rows),
            "condition_count": len(fixtures),
            "tokenizer_fairness": fairness["rule"],
            "models": list(MODELS),
            "llama31_8b_included": False,
            "llama31_8b_omission": "terminal_feasibility_file_access_denied",
        },
    )
    print(f"CALLS {len(rows)}")


if __name__ == "__main__":
    main()
