from __future__ import annotations

import resource
import time
from typing import Any

import mlx.core as mx
from mlx_lm import load
from mlx_lm.generate import stream_generate
from mlx_lm.sample_utils import make_sampler

from prompt import PROMPT_ID, build_messages


def load_model(repo: str, revision: str):
    from cac.model_policy import assert_weight_load_allowed

    assert_weight_load_allowed(repo, revision)
    mx.random.seed(20260912)
    model, tokenizer = load(repo, revision=revision)
    return model, tokenizer


def generate_one(model, tokenizer, item: dict, max_tokens: int = 64) -> dict[str, Any]:
    messages = build_messages(item)
    prompt = tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )
    sampler = make_sampler(temp=0.0, top_p=0.0)
    try:
        mx.reset_peak_memory()
    except Exception:
        try:
            mx.metal.reset_peak_memory()
        except Exception:
            pass
    t0 = time.perf_counter()
    chunks = []
    last = None
    technical_error = None
    try:
        for resp in stream_generate(
            model,
            tokenizer,
            prompt,
            max_tokens=max_tokens,
            sampler=sampler,
        ):
            chunks.append(resp.text)
            last = resp
    except Exception as e:  # noqa: BLE001 — record and continue
        technical_error = f"{type(e).__name__}: {e}"
    elapsed = time.perf_counter() - t0
    text = "".join(chunks)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {
        "item_id": item["item_id"],
        "patient_id": item["patient_id"],
        "question_no": item["question_no"],
        "prompt_id": PROMPT_ID,
        "raw_output": text,
        "prompt_tokens": None if last is None else last.prompt_tokens,
        "generation_tokens": None if last is None else last.generation_tokens,
        "prompt_tps": None if last is None else last.prompt_tps,
        "generation_tps": None if last is None else last.generation_tps,
        "peak_metal_memory_gb": None if last is None else last.peak_memory,
        "end_to_end_latency_s": elapsed,
        "process_max_rss_bytes": rss,
        "technical_error": technical_error,
        "evidence_text_ids": item["evidence_text_ids"],
        "n_evidence_documents": len(item["best_available_documents"]),
        "context_label": item["context_label"],
    }
