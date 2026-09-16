from __future__ import annotations

import resource
import time
from typing import Any

from cac.prompts import PROMPT_ID, build_messages


def load_mlx(repo: str, revision: str):
    from cac.model_policy import assert_weight_load_allowed

    assert_weight_load_allowed(repo, revision)
    import mlx.core as mx
    from mlx_lm import load

    mx.random.seed(20260912)
    model, tokenizer = load(repo, revision=revision)
    return model, tokenizer


def generate_one(model, tokenizer, item: dict, *, documents: str, max_tokens: int = 64) -> dict[str, Any]:
    import mlx.core as mx
    from mlx_lm.generate import stream_generate
    from mlx_lm.sample_utils import make_sampler

    messages = build_messages(item, documents, PROMPT_ID)
    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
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
    ttft = None
    try:
        for resp in stream_generate(model, tokenizer, prompt, max_tokens=max_tokens, sampler=sampler):
            if ttft is None:
                ttft = time.perf_counter() - t0
            chunks.append(resp.text)
            last = resp
    except Exception as e:  # noqa: BLE001
        technical_error = f"{type(e).__name__}: {e}"
    elapsed = time.perf_counter() - t0
    gen_s = None if ttft is None else max(0.0, elapsed - ttft)
    return {
        "item_id": item["item_id"],
        "patient_id": item["patient_id"],
        "question_no": item["question_no"],
        "raw_output": "".join(chunks),
        "prompt_tokens": None if last is None else last.prompt_tokens,
        "generation_tokens": None if last is None else last.generation_tokens,
        "peak_metal_memory_gb": None if last is None else last.peak_memory,
        "time_to_first_token_s": ttft,
        "generation_time_s": gen_s,
        "end_to_end_latency_s": elapsed,
        "process_max_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "technical_error": technical_error,
        "context_label": item.get("context_label"),
    }
