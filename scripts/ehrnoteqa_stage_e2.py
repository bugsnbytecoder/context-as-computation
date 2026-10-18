#!/usr/bin/env python3
"""Run frozen EHRNoteQA Stage E2 confirmation inference locally.

Development patients are rejected. This script does not reopen Stage E1.
"""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_DATASETS_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cac.ehrnoteqa_context_protocol import REQUESTED_CONFIRMATION  # noqa: E402
from cac.ehrnoteqa_stage_e1 import (  # noqa: E402
    CONFIG_SHA256,
    CONTEXT_LIMIT,
    E2_CLOSED,
    E2_SCOPE,
    MAPPING_SHA256,
    MODEL_ORDER,
    PROTOCOL_SHA256,
    AuthorizationError,
    assert_confirmation_keys,
    assert_free_disk,
    assert_stage_e2_open,
    build_items,
    confirmation_decision,
    development_records,
    execute_matrix,
    load_confirmation_questions,
    load_development_notes,
    sha256_file,
    _subgroups,
)
from cac.model_policy import assert_weight_load_allowed  # noqa: E402
from cac.synthetic_explanation import atomic_json  # noqa: E402

AUTH = ROOT / "configs" / "ehrnoteqa_context_amount_authorization_v1.json"
PROTOCOL = ROOT / "docs" / "protocols" / "EHRNOTEQA_CONTEXT_AMOUNT_PROTOCOL_v1.md"
CONFIG = ROOT / "configs" / "ehrnoteqa_context_amount_protocol_v1.json"
MAPPING = ROOT / "physionet-protected" / "ehrnoteqa-context-amount-v1" / "patient_split_v1.json"
PROTECTED = ROOT / "physionet-protected" / "ehrnoteqa-context-amount-v1" / "stage_e2"
QUESTIONS = ROOT / "physionet-protected" / "ehrnoteqa-v1.0.1"
DISCHARGE = ROOT / "physionet-protected" / "mimic-iv-note-v2.2"
E1_AGGREGATE = ROOT / "docs" / "planning" / "ehrnoteqa_stage_e1_aggregates.json"
MODELS = {
    "llama32_1b": {
        "repo": "meta-llama/Llama-3.2-1B-Instruct",
        "revision": "9213176726f574b556790deb65791e0c5aa438b6",
        "path": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-1B-Instruct-mlx-4bit",
        "weight_sha256": "69dedb12a33e97738dc79622fb4bb79d55b5ea7557f9e2181b18c9791a84f877",
    },
    "llama32_3b": {
        "repo": "meta-llama/Llama-3.2-3B-Instruct",
        "revision": "0cb88a4f764b7a12671c53f0838cd831a0843b95",
        "path": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-3B-Instruct-mlx-4bit",
        "weight_sha256": "69111688464f655efd55cd444df44ecd265ac4c2d27d9d77741c53f141f3c395",
    },
    "llama31_8b": {
        "repo": "meta-llama/Llama-3.1-8B-Instruct",
        "revision": "0e9e39f249a16976918f6564b8830bc894c89659",
        "path": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.1-8B-Instruct-mlx-4bit",
        "weight_sha256": "fe36d962309a5c379bc203996f56a6dde228652d0bb3ed78d4bf60dc9ea7da6c",
    },
}
TOKENIZER_SHA256 = "6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b"


def _ignore_ok() -> None:
    repo = ROOT.parent
    targets = [
        "Context_as_Computation/physionet-protected/ehrnoteqa-v1.0.1",
        "Context_as_Computation/physionet-protected/mimic-iv-note-v2.2",
        "Context_as_Computation/physionet-protected/ehrnoteqa-context-amount-v1/patient_split_v1.json",
        "Context_as_Computation/physionet-protected/ehrnoteqa-context-amount-v1/stage_e2/checkpoints",
        "Context_as_Computation/physionet-protected/ehrnoteqa-context-amount-v1/stage_e2/prompts",
    ]
    for target in targets:
        result = subprocess.run(["git", "check-ignore", "-q", target], cwd=repo, check=False)
        if result.returncode != 0:
            raise AuthorizationError("protected path is not ignored")
    tracked = subprocess.run(["git", "ls-files", "**/physionet-protected/**"], cwd=repo, check=True, capture_output=True, text=True)
    if tracked.stdout.strip():
        raise AuthorizationError("protected path is tracked")


def _verify_identities() -> None:
    if sha256_file(PROTOCOL) != PROTOCOL_SHA256 or sha256_file(CONFIG) != CONFIG_SHA256:
        raise AuthorizationError("protocol hash does not match")
    if sha256_file(MAPPING) != MAPPING_SHA256:
        raise AuthorizationError("confirmation split identity does not match")
    if tuple(REQUESTED_CONFIRMATION) != ("P_2048", "P_full"):
        raise AuthorizationError("confirmation conditions changed")
    for spec in MODELS.values():
        if sha256_file(spec["path"] / "tokenizer.json") != TOKENIZER_SHA256:
            raise AuthorizationError("tokenizer hash does not match")
        if sha256_file(spec["path"] / "model.safetensors") != spec["weight_sha256"]:
            raise AuthorizationError("model hash does not match")
        config = json.loads((spec["path"] / "config.json").read_text(encoding="utf-8"))
        if int(config.get("max_position_embeddings") or 0) != CONTEXT_LIMIT:
            raise AuthorizationError("context length does not match the frozen models")


def _question_file() -> Path:
    matches = [path for path in QUESTIONS.rglob("EHRNoteQA.jsonl") if path.is_file()]
    if len(matches) != 1:
        raise AuthorizationError("question file was not found exactly once")
    return matches[0]


def _discharge_file() -> Path:
    matches = [path for path in DISCHARGE.rglob("discharge.csv.gz") if path.is_file() and path.name == "discharge.csv.gz"]
    if len(matches) != 1:
        raise AuthorizationError("discharge table was not found exactly once")
    return matches[0]


def _open_authorization() -> None:
    current = json.loads(AUTH.read_text(encoding="utf-8"))
    if current.get("status") == E2_CLOSED:
        raise AuthorizationError("stage E2 is not authorized")
    if current.get("status") == "ehrnoteqa_stage_e2_confirmation_running":
        assert_stage_e2_open(current)
        return
    history = list(current.get("history") or [])
    history.append(
        {
            "authorized_by": "Nirman Khadka",
            "authorized_scope": E2_SCOPE,
            "starting_commit": "06cc7348db1eceba27847cbba7809cbc7a23faf5",
            "protocol_sha256": PROTOCOL_SHA256,
            "config_sha256": CONFIG_SHA256,
            "mapping_sha256": MAPPING_SHA256,
            "opened_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
    )
    payload = {
        "protocol_id": "ehrnoteqa_context_amount_v1",
        "status": "ehrnoteqa_stage_e2_confirmation_running",
        "authorized_by": "Nirman Khadka",
        "authorized_scope": E2_SCOPE,
        "stage_e1_authorized": False,
        "stage_e1_status": "completed_pending_human_review",
        "stage_e2_authorized": True,
        "model_loading_authorized": True,
        "model_inference_authorized": True,
        "accuracy_calculation_authorized": True,
        "timing_inference_authorized": False,
        "retrieval_authorized": False,
        "real_prompt_execution_authorized": True,
        "confirmation_access_authorized": True,
        "confirmation_access": True,
        "external_network_authorized": False,
        "external_inference": False,
        "scientific_execution_authorized": True,
        "open_unrelated_mimic_data": False,
        "load_model": True,
        "execute_inference": True,
        "weights_loaded": False,
        "inference_performed": True,
        "history": history,
        "models": {key: {"revision": value["revision"], "weight_sha256": value["weight_sha256"]} for key, value in MODELS.items()},
    }
    atomic_json(AUTH, payload)


def close_authorization() -> None:
    current = json.loads(AUTH.read_text(encoding="utf-8"))
    history = list(current.get("history") or [])
    history.append({"closed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "status": E2_CLOSED})
    payload = {
        "protocol_id": "ehrnoteqa_context_amount_v1",
        "status": E2_CLOSED,
        "stage_e1_authorized": False,
        "stage_e1_status": "completed_pending_human_review",
        "stage_e2_authorized": False,
        "stage_e2_status": "completed_pending_human_review",
        "confirmation_access": False,
        "confirmation_access_authorized": False,
        "load_model": False,
        "model_loading_authorized": False,
        "execute_inference": False,
        "model_inference_authorized": False,
        "accuracy_calculation_authorized": False,
        "timing_inference_authorized": False,
        "scientific_execution_authorized": False,
        "external_inference": False,
        "external_network_authorized": False,
        "retrieval_authorized": False,
        "real_prompt_execution_authorized": False,
        "open_unrelated_mimic_data": False,
        "authorized_by": None,
        "weights_loaded": False,
        "inference_performed": True,
        "history": history,
    }
    atomic_json(AUTH, payload)


def _prepare(confirmation, dev_keys, conf_keys):
    prepared_path = PROTECTED / "prepared_confirmation.json"
    if prepared_path.exists():
        items = json.loads(prepared_path.read_text(encoding="utf-8"))
        if len(items) != 770:
            raise AuthorizationError("prepared confirmation count is not 770")
        assert_confirmation_keys([row["internal_key"] for row in items], conf_keys, dev_keys)
        return items
    from mlx_lm.tokenizer_utils import load

    tokenizers = {name: load(spec["path"]) for name, spec in MODELS.items()}
    questions = load_confirmation_questions(_question_file(), conf_keys, dev_keys)
    notes = load_development_notes(_discharge_file(), questions)
    items = build_items(confirmation, questions, notes, tokenizers, rejected_keys=dev_keys)
    slim = []
    for item in items:
        saved = dict(item)
        saved.pop("document_text", None)
        slim.append(saved)
    atomic_json(prepared_path, slim)
    del tokenizers
    gc.collect()
    print(
        f"PREPARED confirmation={len(slim)} construction_ok={sum(item['construction_status']=='ok' for item in slim)}",
        flush=True,
    )
    return slim


def _generate(model, tokenizer):
    import mlx.core as mx
    from mlx_lm.generate import stream_generate
    from mlx_lm.sample_utils import make_sampler

    def generate(prompt_ids: list[int]) -> dict:
        try:
            mx.reset_peak_memory()
        except Exception:
            mx.metal.reset_peak_memory()
        sampler = make_sampler(temp=0.0, top_p=0.0)
        started = time.perf_counter()
        chunks = []
        last = None
        ttft = None
        for response in stream_generate(model, tokenizer, prompt_ids, max_tokens=64, sampler=sampler):
            if ttft is None:
                ttft = time.perf_counter() - started
            chunks.append(response.text)
            last = response
        if last is None:
            raise RuntimeError("generation produced no tokens")
        return {
            "raw_output": "".join(chunks),
            "generation_tokens": last.generation_tokens,
            "capped": last.finish_reason == "length",
            "finish_reason": last.finish_reason,
            "ttft_s": ttft,
            "end_to_end_s": time.perf_counter() - started,
            "prompt_tps": last.prompt_tps,
            "generation_tps": last.generation_tps,
            "peak_metal_memory_gb": last.peak_memory,
        }

    return generate


def _run_models(items, development_keys, confirmation_keys) -> None:
    from mlx_lm import load

    for model_id in MODEL_ORDER:
        spec = MODELS[model_id]
        assert_weight_load_allowed(spec["repo"], spec["revision"])
        assert_free_disk(ROOT)
        print(f"LOAD model={model_id} phase=confirmation", flush=True)
        model, tokenizer = load(str(spec["path"]))
        execute_matrix(
            items,
            model_id=model_id,
            conditions=REQUESTED_CONFIRMATION,
            checkpoint_dir=PROTECTED / "checkpoints",
            generate_fn=_generate(model, tokenizer),
            development_keys=development_keys,
            confirmation_keys=confirmation_keys,
            progress_path=PROTECTED / "progress.json",
            error_path=PROTECTED / "errors.jsonl",
            started=time.perf_counter(),
            decode_prefix=tokenizer.decode,
            tokenizer=tokenizer,
            split_role="confirmation",
        )
        print(f"CONFIRMATION_DONE model={model_id}", flush=True)
        from cac.ehrnoteqa_stage_e1 import unload_model

        unload_model(model)
        del tokenizer
        gc.collect()


def _mean(rows: list[dict], field: str) -> float | None:
    values = [float(row[field]) for row in rows if isinstance(row.get(field), (int, float))]
    return None if not values else sum(values) / len(values)


def _operational(rows: list[dict]) -> dict:
    summary = {}
    for model_id in MODEL_ORDER:
        summary[model_id] = {}
        for condition in REQUESTED_CONFIRMATION:
            selected = [row for row in rows if row.get("model_id") == model_id and row.get("requested") == condition and not row.get("reused")]
            summary[model_id][condition] = {
                "calls": len(selected),
                "end_to_end_s_mean": _mean(selected, "end_to_end_s"),
                "prompt_tps_mean": _mean(selected, "prompt_tps"),
                "generation_tps_mean": _mean(selected, "generation_tps"),
                "peak_metal_memory_gb_mean": _mean(selected, "peak_metal_memory_gb"),
            }
    return {"source": "accuracy_calls_not_a_separate_timing_study", "models": summary}


def _e1_comparison(decision: dict) -> dict:
    e1 = json.loads(E1_AGGREGATE.read_text(encoding="utf-8"))
    e1_effects = {
        model_id: e1["accuracy"]["models"][model_id]["contrasts"]["full_minus_2048"]["difference"]
        for model_id in ("llama32_3b", "llama31_8b")
    }
    e2_effects = {model_id: decision["models"][model_id]["difference"] for model_id in ("llama32_3b", "llama31_8b")}
    same_direction = all(
        (e1_effects[model_id] > 0 and e2_effects[model_id] > 0) or (e1_effects[model_id] < 0 and e2_effects[model_id] < 0)
        for model_id in ("llama32_3b", "llama31_8b")
    )
    return {
        "compared_after_e2_lock": True,
        "e1_effects": e1_effects,
        "e2_effects": e2_effects,
        "e1_direction_replicated": same_direction and decision["decision"] == "common_long_context_benefit",
        "longhealth_3b_point_difference": 0.0,
        "cross_dataset_pattern": "not_replicated_because_longhealth_point_difference_was_zero",
        "future_cross_dataset_experiment_authorized": False,
    }


def _analyze() -> None:
    checkpoints = []
    for path in sorted((PROTECTED / "checkpoints").glob("*.json")):
        row = json.loads(path.read_text(encoding="utf-8"))
        row.pop("raw_output", None)
        checkpoints.append(row)
    decision = confirmation_decision(checkpoints)
    payload = {
        "status": E2_CLOSED,
        "stage": "E2",
        "confirmatory": True,
        "population": 770,
        "conditions": list(REQUESTED_CONFIRMATION),
        "requested_accuracy_labels": 770 * 2 * 3,
        "checkpoint_rows": len(checkpoints),
        "construction_failures": sum(1 for row in checkpoints if row.get("technical_status") == "construction_failure"),
        "technical_failures": sum(1 for row in checkpoints if row.get("technical_status") == "technical_failure"),
        "invalid": sum(1 for row in checkpoints if row.get("parser_status") != "valid"),
        "capped": sum(1 for row in checkpoints if row.get("capped")),
        "reused": sum(1 for row in checkpoints if row.get("reused")),
        "retried": sum(1 for row in checkpoints if int(row.get("attempts") or 1) > 1),
        "truncated": sum(1 for row in checkpoints if row.get("truncation")),
        "decision": decision,
        "subgroups": _subgroups(checkpoints),
        "operational_timing": _operational(checkpoints),
        "e1_comparison": _e1_comparison(decision),
    }
    text = json.dumps(payload, indent=2, sort_keys=True)
    if "/Users/" in text or "patient_id" in text or "raw_output" in text:
        raise AuthorizationError("sanitized aggregate contains a protected marker")
    atomic_json(ROOT / "docs" / "planning" / "ehrnoteqa_stage_e2_aggregates.json", payload)
    print(f"ANALYZED checkpoints={len(checkpoints)} decision={decision['decision']}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--analyze-only", action="store_true")
    parser.add_argument("--close-only", action="store_true")
    args = parser.parse_args()
    if args.close_only:
        close_authorization()
        print(E2_CLOSED, flush=True)
        return
    _ignore_ok()
    _verify_identities()
    if args.analyze_only:
        _analyze()
        return
    if not args.execute:
        print("EHRNOTEQA_STAGE_E2 closed", flush=True)
        return
    _open_authorization()
    assert_stage_e2_open(json.loads(AUTH.read_text(encoding="utf-8")))
    mapping = json.loads(MAPPING.read_text(encoding="utf-8"))
    if hashlib.sha256(MAPPING.read_bytes()).hexdigest() != MAPPING_SHA256:
        raise AuthorizationError("confirmation split identity does not match")
    _development, dev_keys, conf_keys = development_records(mapping)
    confirmation = [row for row in mapping["items"] if row.get("assignment") == "confirmation"]
    items = _prepare(confirmation, dev_keys, conf_keys)
    _run_models(items, dev_keys, conf_keys)
    _analyze()
    close_authorization()
    print(E2_CLOSED, flush=True)


if __name__ == "__main__":
    main()
