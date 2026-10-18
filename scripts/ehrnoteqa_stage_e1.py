#!/usr/bin/env python3
"""Run frozen EHRNoteQA Stage E1 development inference locally.

Confirmation patients are rejected. This script does not authorize Stage E2.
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

from cac.ehrnoteqa_stage_e1 import (  # noqa: E402
    CLOSED_STATUS,
    CONFIG_SHA256,
    CONTEXT_LIMIT,
    MAPPING_SHA256,
    MODEL_ORDER,
    PROTOCOL_SHA256,
    SCOPE,
    AuthorizationError,
    assert_free_disk,
    assert_stage_e1_open,
    build_items,
    development_records,
    execute_matrix,
    execute_timing,
    freeze_timing_subset,
    load_development_notes,
    load_development_questions,
    sha256_file,
    summarize_accuracy,
    summarize_timing,
    unload_model,
)
from cac.ehrnoteqa_context_protocol import REQUESTED_DEVELOPMENT  # noqa: E402
from cac.model_policy import assert_weight_load_allowed  # noqa: E402
from cac.synthetic_explanation import atomic_json  # noqa: E402

AUTH = ROOT / "configs" / "ehrnoteqa_context_amount_authorization_v1.json"
PROTOCOL = ROOT / "docs" / "protocols" / "EHRNOTEQA_CONTEXT_AMOUNT_PROTOCOL_v1.md"
CONFIG = ROOT / "configs" / "ehrnoteqa_context_amount_protocol_v1.json"
MAPPING = ROOT / "physionet-protected" / "ehrnoteqa-context-amount-v1" / "patient_split_v1.json"
PROTECTED = ROOT / "physionet-protected" / "ehrnoteqa-context-amount-v1" / "stage_e1"
QUESTIONS = ROOT / "physionet-protected" / "ehrnoteqa-v1.0.1"
DISCHARGE = ROOT / "physionet-protected" / "mimic-iv-note-v2.2"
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
        "Context_as_Computation/physionet-protected/ehrnoteqa-context-amount-v1/stage_e1/checkpoints",
        "Context_as_Computation/physionet-protected/ehrnoteqa-context-amount-v1/stage_e1/prompts",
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
        raise AuthorizationError("development split identity does not match")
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
    history = list(current.get("history") or [])
    history.append(
        {
            "authorized_by": "Nirman Khadka",
            "authorized_scope": SCOPE,
            "starting_commit": "ea95d9d51700b89600239feb86352ce35dd458c1",
            "protocol_sha256": PROTOCOL_SHA256,
            "config_sha256": CONFIG_SHA256,
            "mapping_sha256": MAPPING_SHA256,
            "opened_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
    )
    payload = {
        "protocol_id": "ehrnoteqa_context_amount_v1",
        "status": "ehrnoteqa_stage_e1_development_running",
        "authorized_by": "Nirman Khadka",
        "authorized_scope": SCOPE,
        "stage_e1_authorized": True,
        "stage_e2_authorized": False,
        "model_loading_authorized": True,
        "model_inference_authorized": True,
        "accuracy_calculation_authorized": True,
        "timing_inference_authorized": True,
        "retrieval_authorized": False,
        "real_prompt_execution_authorized": True,
        "confirmation_access_authorized": False,
        "confirmation_access": False,
        "external_network_authorized": False,
        "external_inference": False,
        "scientific_execution_authorized": True,
        "open_unrelated_mimic_data": False,
        "weights_loaded": False,
        "inference_performed": False,
        "history": history,
        "models": {key: {"revision": value["revision"], "weight_sha256": value["weight_sha256"]} for key, value in MODELS.items()},
    }
    atomic_json(AUTH, payload)


def close_authorization() -> None:
    current = json.loads(AUTH.read_text(encoding="utf-8"))
    history = list(current.get("history") or [])
    history.append({"closed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "status": CLOSED_STATUS})
    payload = {
        "protocol_id": "ehrnoteqa_context_amount_v1",
        "status": CLOSED_STATUS,
        "stage_e1_authorized": False,
        "stage_e1_status": "completed_pending_human_review",
        "stage_e2_authorized": False,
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
        "inference_performed": False,
        "history": history,
    }
    atomic_json(AUTH, payload)


def _prepare(development, dev_keys, conf_keys):
    prepared_path = PROTECTED / "prepared_development.json"
    if prepared_path.exists():
        items = json.loads(prepared_path.read_text(encoding="utf-8"))
        if len(items) != 192:
            raise AuthorizationError("prepared development count is not 192")
        assert_stage_e1_open(json.loads(AUTH.read_text(encoding="utf-8")))
        from cac.ehrnoteqa_stage_e1 import assert_development_keys

        assert_development_keys([row["internal_key"] for row in items], dev_keys, conf_keys)
        return items
    from mlx_lm.tokenizer_utils import load

    tokenizers = {name: load(spec["path"]) for name, spec in MODELS.items()}
    questions = load_development_questions(_question_file(), dev_keys, conf_keys)
    notes = load_development_notes(_discharge_file(), questions)
    items = build_items(development, questions, notes, tokenizers)
    timing = freeze_timing_subset([row for row in items if row["construction_status"] == "ok"])
    atomic_json(PROTECTED / "timing_keys.json", {"item_sha256": [row["internal_key"] for row in timing]})
    slim = []
    for item in items:
        saved = dict(item)
        saved.pop("document_text", None)
        slim.append(saved)
    atomic_json(prepared_path, slim)
    del tokenizers
    gc.collect()
    print(f"PREPARED development={len(slim)} construction_ok={sum(item['construction_status']=='ok' for item in slim)}", flush=True)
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


def _run_models(items, development_keys, confirmation_keys, timing_only: bool) -> None:
    from mlx_lm import load

    timing_keys = {row for row in json.loads((PROTECTED / "timing_keys.json").read_text(encoding="utf-8"))["item_sha256"]}
    # The frozen selector stores internal keys. Match either key form.
    selected = [item for item in items if item["internal_key"] in timing_keys or item["item_sha256"] in timing_keys]
    if len(selected) != 18:
        raise AuthorizationError("timing subset is not the frozen size")
    passes = ("accuracy",) if not timing_only else ("timing",)
    if not timing_only:
        passes = ("accuracy", "timing")
    for phase in passes:
        for model_id in MODEL_ORDER:
            spec = MODELS[model_id]
            assert_weight_load_allowed(spec["repo"], spec["revision"])
            assert_free_disk(ROOT)
            print(f"LOAD model={model_id} phase={phase}", flush=True)
            model, tokenizer = load(str(spec["path"]))
            started = time.perf_counter()
            if phase == "accuracy":
                execute_matrix(
                    items,
                    model_id=model_id,
                    conditions=REQUESTED_DEVELOPMENT,
                    checkpoint_dir=PROTECTED / "checkpoints",
                    generate_fn=_generate(model, tokenizer),
                    development_keys=development_keys,
                    confirmation_keys=confirmation_keys,
                    progress_path=PROTECTED / "progress.json",
                    error_path=PROTECTED / "errors.jsonl",
                    started=started,
                    decode_prefix=tokenizer.decode,
                    tokenizer=tokenizer,
                )
                print(f"ACCURACY_DONE model={model_id}", flush=True)
            else:
                execute_timing(
                    selected,
                    model_id=model_id,
                    checkpoint_dir=PROTECTED / "timing",
                    generate_fn=_generate(model, tokenizer),
                    development_keys=development_keys,
                    confirmation_keys=confirmation_keys,
                    progress_path=PROTECTED / "progress.json",
                    error_path=PROTECTED / "errors.jsonl",
                    started=started,
                    decode_prefix=tokenizer.decode,
                    tokenizer=tokenizer,
                )
                print(f"TIMING_DONE model={model_id}", flush=True)
            unload_model(model)
            del tokenizer
            gc.collect()


def _analyze() -> None:
    checkpoints = []
    for path in sorted((PROTECTED / "checkpoints").glob("*.json")):
        row = json.loads(path.read_text(encoding="utf-8"))
        row.pop("raw_output", None)
        checkpoints.append(row)
    timing = [json.loads(path.read_text(encoding="utf-8")) for path in sorted((PROTECTED / "timing").glob("*.json"))]
    summary = summarize_accuracy(checkpoints)
    timing_summary = summarize_timing(timing)
    payload = {
        "status": CLOSED_STATUS,
        "stage": "E1",
        "confirmatory": False,
        "accuracy": summary,
        "timing": timing_summary,
        "requested_accuracy_labels": 192 * 3 * 5,
        "checkpoint_rows": len(checkpoints),
        "timing_rows": len(timing),
    }
    destination = ROOT / "docs" / "planning" / "ehrnoteqa_stage_e1_aggregates.json"
    text = json.dumps(payload, indent=2, sort_keys=True)
    if "/Users/" in text or "patient_id" in text:
        raise AuthorizationError("sanitized aggregate contains a protected marker")
    atomic_json(destination, payload)
    print(f"ANALYZED checkpoints={len(checkpoints)} timing={len(timing)}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--analyze-only", action="store_true")
    parser.add_argument("--close-only", action="store_true")
    args = parser.parse_args()
    if args.close_only:
        close_authorization()
        print(CLOSED_STATUS, flush=True)
        return
    _ignore_ok()
    _verify_identities()
    if args.analyze_only:
        _analyze()
        return
    if not args.execute:
        print("EHRNOTEQA_STAGE_E1 closed", flush=True)
        return
    if AUTH.exists() and json.loads(AUTH.read_text(encoding="utf-8")).get("status") == CLOSED_STATUS:
        raise AuthorizationError("stage E1 is not authorized")
    _open_authorization()
    assert_stage_e1_open(json.loads(AUTH.read_text(encoding="utf-8")))
    mapping = json.loads(MAPPING.read_text(encoding="utf-8"))
    if hashlib.sha256(MAPPING.read_bytes()).hexdigest() != MAPPING_SHA256:
        raise AuthorizationError("development split identity does not match")
    development, dev_keys, conf_keys = development_records(mapping)
    items = _prepare(development, dev_keys, conf_keys)
    _run_models(items, dev_keys, conf_keys, timing_only=False)
    _analyze()
    close_authorization()
    print(CLOSED_STATUS, flush=True)


if __name__ == "__main__":
    main()
