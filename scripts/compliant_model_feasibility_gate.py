#!/usr/bin/env python3
"""Nonclinical compliant-model feasibility gate. Never opens LongHealth."""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import resource
import time
from pathlib import Path

from cac.model_policy import assert_weight_load_allowed
from cac.parse import parse_letter

FORBIDDEN_SUBSTR = (
    "benchmark_v5.json",
    "answer_locations.csv",
    "LongHealth/data",
    "patient_0",
)

SKY = {
    "question": "On a clear day, what color is the sky typically described as?",
    "answer_a": "blue",
    "answer_b": "green",
    "answer_c": "purple",
    "answer_d": "orange",
    "answer_e": "black",
}


def _assert_synthetic_only(text: str) -> None:
    low = text.lower()
    for bad in FORBIDDEN_SUBSTR:
        if bad.lower() in low:
            raise RuntimeError(f"Feasibility gate refused restricted path/content: {bad}")


def tokenizer_fingerprint(tokenizer) -> str:
    vocab = getattr(tokenizer, "vocab_size", None) or len(tokenizer.get_vocab())
    name = getattr(tokenizer, "name_or_path", "") or ""
    blob = f"{name}|{vocab}".encode()
    return hashlib.sha256(blob).hexdigest()[:16]


def fill_document(tokenizer, target_tokens: int) -> str:
    """Build synthetic filler aiming at target document tokens. No clinical text."""
    line = "Synthetic filler sentence number {i:05d} about weather, colors, and counting.\n"
    parts = ["BEGIN SYNTHETIC DOCUMENT.\n"]
    i = 0
    text = "".join(parts)
    ids = tokenizer.encode(text, add_special_tokens=False)
    n = len(ids) if not hasattr(ids, "ids") else len(ids.ids)
    while n < target_tokens:
        i += 1
        chunk = "".join(line.format(i=j) for j in range(i, i + 40))
        i += 39
        text += chunk
        ids = tokenizer.encode(text, add_special_tokens=False)
        n = len(ids) if not hasattr(ids, "ids") else len(ids.ids)
        if i > 200000:
            break
    # trim by lines
    while n > target_tokens + 8 and "\n" in text:
        text = text.rsplit("\n", 1)[0]
        ids = tokenizer.encode(text, add_special_tokens=False)
        n = len(ids) if not hasattr(ids, "ids") else len(ids.ids)
    return text


def build_messages(documents: str) -> list[dict[str, str]]:
    user = (
        f"Context:\n{documents}\n\n"
        f"Question: {SKY['question']}\n"
        f"A: {SKY['answer_a']}\n"
        f"B: {SKY['answer_b']}\n"
        f"C: {SKY['answer_c']}\n"
        f"D: {SKY['answer_d']}\n"
        f"E: {SKY['answer_e']}\n\n"
        "Reply with the letter of the correct option in the form: The correct answer is X:"
    )
    _assert_synthetic_only(user)
    return [
        {"role": "system", "content": "You answer multiple-choice questions using only the provided context."},
        {"role": "user", "content": user},
    ]


def peak_metal_gb() -> float | None:
    try:
        import mlx.core as mx

        if hasattr(mx, "get_peak_memory"):
            return float(mx.get_peak_memory()) / (1024**3)
        if hasattr(mx, "metal") and hasattr(mx.metal, "get_peak_memory"):
            return float(mx.metal.get_peak_memory()) / (1024**3)
    except Exception:
        return None
    return None


def reset_peak() -> None:
    try:
        import mlx.core as mx

        if hasattr(mx, "reset_peak_memory"):
            mx.reset_peak_memory()
        elif hasattr(mx, "metal") and hasattr(mx.metal, "reset_peak_memory"):
            mx.metal.reset_peak_memory()
    except Exception:
        pass


def run_one(model, tokenizer, documents: str, max_tokens: int = 32) -> dict:
    import mlx.core as mx
    from mlx_lm.generate import stream_generate
    from mlx_lm.sample_utils import make_sampler

    messages = build_messages(documents)
    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    prompt_ids = tokenizer.encode(prompt, add_special_tokens=False)
    n_prompt = len(prompt_ids) if not hasattr(prompt_ids, "ids") else len(prompt_ids.ids)
    doc_ids = tokenizer.encode(documents, add_special_tokens=False)
    n_doc = len(doc_ids) if not hasattr(doc_ids, "ids") else len(doc_ids.ids)
    sampler = make_sampler(temp=0.0, top_p=0.0)
    reset_peak()
    t0 = time.perf_counter()
    chunks = []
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
    truncated = False
    if reported is not None and n_prompt is not None:
        truncated = int(reported) + 8 < int(n_prompt)  # allow small accounting slack
    return {
        "document_tokens": n_doc,
        "prompt_tokens_tokenizer": n_prompt,
        "prompt_tokens_reported": reported,
        "silent_truncation_suspected": truncated,
        "raw_output": raw[:500],
        "parsed_letter": letter,
        "parse_status": status,
        "valid_ae": status == "valid",
        "correct_sky_blue": letter == "A",
        "time_to_first_token_s": ttft,
        "end_to_end_s": elapsed,
        "peak_metal_gb": peak_metal_gb(),
        "rss_bytes": int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
        "error": err,
    }


def unload(model) -> None:
    import mlx.core as mx

    del model
    gc.collect()
    try:
        mx.synchronize()
    except Exception:
        pass
    try:
        if hasattr(mx, "metal") and hasattr(mx.metal, "clear_cache"):
            mx.metal.clear_cache()
    except Exception:
        pass


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mlx-path", required=True)
    parser.add_argument("--official-repo", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    from cac.secrets import load_project_env

    load_project_env()
    assert_weight_load_allowed(args.official_repo, args.revision, args.mlx_path)
    _assert_synthetic_only(args.mlx_path)
    from mlx_lm import load

    t_load = time.perf_counter()
    model, tokenizer = load(args.mlx_path)
    load_s = time.perf_counter() - t_load
    cfg = getattr(model, "args", None) or getattr(model, "config", None)
    max_pos = None
    if cfg is not None:
        max_pos = getattr(cfg, "max_position_embeddings", None) or getattr(cfg, "max_seq_len", None)
    fp = tokenizer_fingerprint(tokenizer)
    results = {
        "official_repo": args.official_repo,
        "revision": args.revision,
        "mlx_path": args.mlx_path,
        "load_s": load_s,
        "tokenizer_fingerprint": fp,
        "max_position_embeddings": max_pos,
        "vocab_size": getattr(tokenizer, "vocab_size", None),
        "budgets": {},
    }
    for target in (512, 2048, 8192, 16384):
        docs = fill_document(tokenizer, target)
        _assert_synthetic_only(docs)
        rec = run_one(model, tokenizer, docs)
        results["budgets"][str(target)] = rec
    unload(model)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps({k: results[k] for k in results if k != "budgets"}, indent=2))
    for k, v in results["budgets"].items():
        slim = {kk: v[kk] for kk in v if kk != "raw_output"}
        slim["raw_preview"] = (v.get("raw_output") or "")[:80]
        print(k, json.dumps(slim))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
