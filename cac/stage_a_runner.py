from __future__ import annotations

import hashlib
import json
import resource
import time
from pathlib import Path
from typing import Any, Callable

from cac.checkpoints import CheckpointStore, checkpoint_identity, context_checksum
from cac.chunking import chunk_patients
from cac.context_budget_analysis import collapse_identical_effective_conditions, independent_accuracy_units
from cac.context_budget_protocol import (
    FROZEN_BUDGETS,
    PRIMARY_READER_REPO,
    PRIMARY_READER_REVISION,
    ContextBudgetAuthorizationError,
    assert_stage_a_synthetic_allowed,
    load_json,
    sha256_file,
    validate_context_budget_protocol,
)
from cac.model_policy import assert_weight_load_allowed
from cac.nested_bm25 import assert_exact_nesting, pack_nested_budgets
from cac.parse import parse_letter
from cac.paths import project_root
from cac.prompts import DOC_SEPARATOR, LLAMA_PROMPT_ID, build_messages
from cac.stage_a_fixtures import ITEMS, synthetic_patients

EXPECTED_ARTIFACT_REL = "artifacts/models/meta-llama-Llama-3.2-3B-Instruct-mlx-4bit"
FORBIDDEN_SUBSTR = (
    "benchmark_v5.json",
    "LongHealth/data",
    "answer_locations.csv",
    "patient_0",
    "Tasks/2",
    "Tasks/3",
)


def _as_ids(ids: Any) -> list[Any]:
    if hasattr(ids, "ids"):
        return list(ids.ids)
    return list(ids)


def assert_synthetic_payload(text: str) -> None:
    low = text.lower()
    for needle in FORBIDDEN_SUBSTR:
        if needle.lower() in low:
            raise ContextBudgetAuthorizationError(f"Stage A refused restricted content: {needle}")


def verify_protocol_hashes() -> dict[str, str]:
    from cac.context_budget_protocol import expected_hashes

    validate_context_budget_protocol()
    live = expected_hashes()
    pinned = load_json("configs/context_budget_sweep_hash_manifest.json")
    for key in ("protocol_document_sha256", "protocol_configuration_sha256", "prompt_sha256"):
        if live[key] != pinned[key]:
            raise RuntimeError(f"protocol hash mismatch for {key}")
    return live


def verify_local_artifacts(mlx_dir: Path | None = None) -> dict[str, str | None]:
    root = project_root()
    path = mlx_dir or (root / EXPECTED_ARTIFACT_REL)
    if not path.is_dir():
        raise RuntimeError(f"pinned MLX artifact directory missing: {path}")
    expected = load_json("configs/context_budget_sweep_protocol_v1.1.json")["reader"]["artifact_sha256"]
    names = {
        "tokenizer.json": "tokenizer.json",
        "tokenizer_config.json": "tokenizer_config.json",
        "chat_template.jinja": "chat_template.jinja",
        "config.json": "config.json",
        "generation_config.json": "generation_config.json",
        "model.safetensors.index.json": "model.safetensors.index.json",
    }
    out: dict[str, str | None] = {}
    for key, fname in names.items():
        fp = path / fname
        if not fp.is_file():
            if expected.get(key) is None:
                out[key] = None
                continue
            raise RuntimeError(f"required artifact missing: {fname}")
        digest = sha256_file(fp)
        want = expected.get(key)
        if want and digest != want:
            raise RuntimeError(f"artifact fingerprint mismatch: {fname}")
        out[key] = digest
    for absent in ("special_tokens_map.json", "added_tokens.json"):
        if (path / absent).is_file():
            raise RuntimeError(f"unexpected extra tokenizer file present: {absent}")
        out[absent] = None
    return out


def prompt_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def count_tokens(tokenizer, text: str) -> int:
    return len(_as_ids(tokenizer.encode(text or "", add_special_tokens=False)))


def generate_llama(
    model,
    tokenizer,
    item: dict[str, Any],
    documents: str,
    *,
    max_tokens: int = 64,
    enforce_synthetic: bool = True,
    require_exact_prompt_tokens: bool = False,
) -> dict[str, Any]:
    import mlx.core as mx
    from mlx_lm.generate import stream_generate
    from mlx_lm.sample_utils import make_sampler

    messages = build_messages(item, documents, LLAMA_PROMPT_ID)
    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    if enforce_synthetic:
        assert_synthetic_payload(prompt)
    n_prompt = count_tokens(tokenizer, prompt)
    n_doc = count_tokens(tokenizer, documents)
    sampler = make_sampler(temp=0.0, top_p=0.0)
    try:
        mx.reset_peak_memory()
    except Exception:
        try:
            mx.metal.reset_peak_memory()
        except Exception:
            pass
    t0 = time.perf_counter()
    chunks: list[str] = []
    last = None
    err = None
    ttft = None
    try:
        for resp in stream_generate(model, tokenizer, prompt, max_tokens=max_tokens, sampler=sampler):
            if ttft is None:
                ttft = time.perf_counter() - t0
            chunks.append(resp.text)
            last = resp
    except Exception as e:  # noqa: BLE001
        err = f"{type(e).__name__}: {e}"
    elapsed = time.perf_counter() - t0
    raw = "".join(chunks)
    letter, status = parse_letter(raw)
    reported = None if last is None else getattr(last, "prompt_tokens", None)
    silent = False
    exact = reported is not None and int(reported) == int(n_prompt)
    if reported is not None:
        silent = int(reported) + 8 < int(n_prompt)
    if require_exact_prompt_tokens and not exact:
        err = err or f"prompt_token_mismatch tokenizer={n_prompt} reported={reported}"
    gen_s = None if ttft is None else max(0.0, elapsed - ttft)
    gen_n = None if last is None else getattr(last, "generation_tokens", None)
    peak = None
    try:
        if hasattr(mx, "get_peak_memory"):
            peak = float(mx.get_peak_memory()) / (1024**3)
        elif hasattr(mx, "metal"):
            peak = float(mx.metal.get_peak_memory()) / (1024**3)
    except Exception:
        peak = None if last is None else getattr(last, "peak_memory", None)
    prompt_tps = None if not n_prompt or ttft in (None, 0) else n_prompt / ttft
    gen_tps = None if not gen_n or not gen_s else gen_n / gen_s
    return {
        "raw_output": raw,
        "parsed_letter": letter,
        "parse_status": status,
        "valid_ae": status == "valid",
        "prompt_tokens_tokenizer": n_prompt,
        "prompt_tokens_reported": reported,
        "document_tokens_tokenizer": n_doc,
        "prompt_overhead_tokens": max(0, n_prompt - n_doc),
        "generation_tokens": gen_n,
        "silent_truncation_suspected": silent,
        "no_silent_truncation_verified": exact,
        "time_to_first_token_s": ttft,
        "generation_time_s": gen_s,
        "end_to_end_s": elapsed,
        "prompt_tokens_per_s": prompt_tps,
        "generation_tokens_per_s": gen_tps,
        "peak_metal_gb": peak,
        "rss_bytes": int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
        "error": err,
        "formatted_prompt_sha256": prompt_sha256(prompt),
    }


def pack_item(item: dict[str, Any], chunks: list, tokenizer, budgets=FROZEN_BUDGETS):
    packs = pack_nested_budgets(item, chunks, tokenizer, list(budgets), separator=DOC_SEPARATOR)
    assert_exact_nesting(packs)
    return packs


def collapse_plan(packs) -> dict[str, Any]:
    groups = collapse_identical_effective_conditions(packs)
    unique = independent_accuracy_units(packs)
    execute_budget = {}
    for h, labels in groups.items():
        execute_budget[h] = min(labels)
    return {
        "groups": groups,
        "unique_hashes": unique,
        "execute_requested_budget_for_hash": execute_budget,
        "n_requested": len(packs),
        "n_unique_executions": len(unique),
    }


def sanitized_generation(gen: dict[str, Any]) -> dict[str, Any]:
    out = dict(gen)
    raw = out.get("raw_output") or ""
    out["raw_output"] = raw[:240]
    out.pop("formatted_prompt", None)
    return out


def load_pinned_mlx(mlx_dir: Path | None = None):
    assert_weight_load_allowed(PRIMARY_READER_REPO, PRIMARY_READER_REVISION)
    verify_local_artifacts(mlx_dir)
    from mlx_lm import load

    path = mlx_dir or (project_root() / EXPECTED_ARTIFACT_REL)
    model, tokenizer = load(str(path))
    return model, tokenizer, str(path)


def run_stage_a(
    *,
    generate_fn: Callable[..., dict[str, Any]],
    tokenizer,
    run_dir: Path,
    budgets=FROZEN_BUDGETS,
    do_timing: bool = False,
    timing_budgets: tuple[int, ...] = (0, 512),
    model=None,
    patients: dict | None = None,
    items: list | None = None,
    execution: dict | None = None,
) -> dict[str, Any]:
    assert_stage_a_synthetic_allowed(execution)
    run_dir.mkdir(parents=True, exist_ok=True)
    store = CheckpointStore(run_dir)
    patients = patients or synthetic_patients()
    items = items or ITEMS
    for pid, bundle in patients.items():
        for tid, text in bundle["texts"].items():
            assert_synthetic_payload(text)
    chunks_by = chunk_patients(tokenizer, patients, 256, 32)
    protocol = load_json("configs/context_budget_sweep_protocol_v1.1.json")
    accuracy: list[dict[str, Any]] = []
    for item in items:
        assert_synthetic_payload(item["question"])
        chunks = chunks_by[item["patient_id"]]
        packs = pack_item(item, chunks, tokenizer, budgets)
        plan = collapse_plan(packs)
        executed: dict[str, dict[str, Any]] = {}
        for stream_hash in plan["unique_hashes"]:
            req_b = plan["execute_requested_budget_for_hash"][stream_hash]
            pack = packs[req_b]
            ident = checkpoint_identity(
                protocol_version="1.1",
                document_sha256=load_json("configs/context_budget_sweep_hash_manifest.json")["protocol_document_sha256"],
                configuration_sha256=load_json("configs/context_budget_sweep_hash_manifest.json")[
                    "protocol_configuration_sha256"
                ],
                execution_commit=None,
                dataset_revision="stage_a_synthetic_v1",
                condition_id=f"llama32_3b_nested_bm25_{req_b}",
                model_repository=PRIMARY_READER_REPO,
                model_revision=PRIMARY_READER_REVISION,
                patient_id=item["patient_id"],
                question_index=item["question_no"],
                prompt_version=LLAMA_PROMPT_ID,
                selector_version="nested_bm25_v1",
                context_checksum=pack.effective_stream_sha256,
                attempt_number=store.next_attempt(
                    f"llama32_3b_nested_bm25_{req_b}", item["patient_id"], item["question_no"]
                ),
            )
            if store.should_skip(ident):
                completed = store.get_completed(
                    f"llama32_3b_nested_bm25_{req_b}", item["patient_id"], item["question_no"]
                )
                executed[stream_hash] = completed["record"]
                continue
            gen = generate_fn(model, tokenizer, item, pack.document_text, max_tokens=64)
            record = {
                "valid_ae": gen.get("valid_ae"),
                "parsed_letter": gen.get("parsed_letter"),
                "parse_status": gen.get("parse_status"),
                "prompt_tokens_tokenizer": gen.get("prompt_tokens_tokenizer"),
                "effective_document_tokens": pack.actual_document_tokens,
                "requested_budget": req_b,
                "effective_stream_sha256": pack.effective_stream_sha256,
                "formatted_prompt_sha256": gen.get("formatted_prompt_sha256"),
                "silent_truncation_suspected": gen.get("silent_truncation_suspected"),
                "error": gen.get("error"),
            }
            store.write_attempt(ident, record)
            store.finalize_completed(ident, record)
            executed[stream_hash] = {**record, **sanitized_generation(gen)}
        for budget, pack in packs.items():
            h = pack.effective_stream_sha256
            reused = executed[h]
            accuracy.append(
                {
                    "item_id": item["item_id"],
                    "purpose": item["purpose"],
                    "requested_budget": budget,
                    "effective_document_tokens": pack.actual_document_tokens,
                    "empty_document_context": pack.empty_document_context,
                    "effective_stream_sha256": pack.effective_stream_sha256,
                    "document_field_sha256": pack.document_field_sha256,
                    "ranking_sha256": pack.ranking_sha256,
                    "unique_execution": budget == plan["execute_requested_budget_for_hash"][h],
                    "prompt_overhead_tokens": reused.get("prompt_overhead_tokens")
                    or (
                        None
                        if reused.get("prompt_tokens_tokenizer") is None
                        else max(0, int(reused["prompt_tokens_tokenizer"]) - pack.actual_document_tokens)
                    ),
                    "total_prompt_tokens": reused.get("prompt_tokens_tokenizer"),
                    "generation_tokens": reused.get("generation_tokens"),
                    "parsed_letter": reused.get("parsed_letter"),
                    "parse_status": reused.get("parse_status"),
                    "valid_ae": reused.get("valid_ae"),
                    "silent_truncation_suspected": reused.get("silent_truncation_suspected"),
                    "formatted_prompt_sha256": reused.get("formatted_prompt_sha256"),
                    "raw_output_truncated": (reused.get("raw_output") or "")[:240],
                    "end_to_end_s": reused.get("end_to_end_s"),
                    "peak_metal_gb": reused.get("peak_metal_gb"),
                    "error": reused.get("error"),
                }
            )
    timing_rows: list[dict[str, Any]] = []
    if do_timing:
        item = ITEMS[1]
        chunks = chunks_by[item["patient_id"]]
        packs = pack_item(item, chunks, tokenizer, budgets)
        order = []
        for b in timing_budgets:
            for kind in ["warmup"] * 3 + ["measured"] * 5:
                order.append((b, kind))
        for idx, (b, kind) in enumerate(order):
            pack = packs[b]
            gen = generate_fn(model, tokenizer, item, pack.document_text, max_tokens=64)
            if kind == "measured":
                timing_rows.append(
                    {
                        "item_id": item["item_id"],
                        "requested_budget": b,
                        "repeat_kind": kind,
                        "order_index": idx,
                        "effective_document_tokens": pack.actual_document_tokens,
                        "time_to_first_token_s": gen.get("time_to_first_token_s"),
                        "generation_time_s": gen.get("generation_time_s"),
                        "end_to_end_s": gen.get("end_to_end_s"),
                        "prompt_tokens_per_s": gen.get("prompt_tokens_per_s"),
                        "generation_tokens_per_s": gen.get("generation_tokens_per_s"),
                        "peak_metal_gb": gen.get("peak_metal_gb"),
                        "kv_cache_reused": False,
                    }
                )
    p0_ok = all(
        row["effective_document_tokens"] == 0 and row["empty_document_context"]
        for row in accuracy
        if row["requested_budget"] == 0
    )
    trunc_ok = not any(row.get("silent_truncation_suspected") for row in accuracy)
    summary = {
        "stage_a_status": "validated" if p0_ok and trunc_ok else "failed",
        "n_accuracy_rows": len(accuracy),
        "n_unique_generate_calls": sum(1 for r in accuracy if r["unique_execution"]),
        "p0_zero_document_tokens": p0_ok,
        "silent_truncation_any": not trunc_ok,
        "valid_ae_unique": all(r.get("valid_ae") for r in accuracy if r["unique_execution"]),
        "model_repository": protocol["reader"]["official_model_repository"],
        "model_revision": protocol["reader"]["exact_revision"],
        "prompt_version": LLAMA_PROMPT_ID,
        "budgets": list(budgets),
        "scientific_result_tables": False,
        "research_conclusions": False,
    }
    payload = {"summary": summary, "accuracy": accuracy, "timing_measured": timing_rows}
    (run_dir / "stage_a_sanitized.json").write_text(json.dumps(payload, indent=2) + "\n")
    return payload
