from __future__ import annotations

import gc
import resource
import time
from typing import Any, Protocol

from cac.authorization import AuthorizationError, ReservedExecutionContext
from cac.offsets import HuggingFaceOffsetTokenizer, WhitespaceOffsetTokenizer
from cac.parse import gold_letter
from cac.span_oracle import count_prompt_tokens

FROZEN_READERS = {
    "qwen25_3b": {
        "repository": "mlx-community/Qwen2.5-3B-Instruct-4bit",
        "revision": "4f83f8f146fdf28b512a06562b671d7af4fab457",
    },
    "qwen25_1p5b": {
        "repository": "mlx-community/Qwen2.5-1.5B-Instruct-4bit",
        "revision": "8b403126fc14f14cfc99bb4cfa72ecbc129ea677",
    },
}


class ReservedReader(Protocol):
    backend_id: str
    tokenizer: Any
    last_load_s: float
    generate_calls: int

    def load(self, condition_id: str) -> None: ...
    def unload(self) -> None: ...
    def generate(self, item: dict[str, Any], documents: str) -> dict[str, Any]: ...


def reader_name_for_condition(condition_id: str) -> str:
    if condition_id.startswith("qwen25_3b_"):
        return "qwen25_3b"
    if condition_id.startswith("qwen25_1p5b_"):
        return "qwen25_1p5b"
    raise AuthorizationError(f"Unmapped condition reader: {condition_id}")


class DummyReservedReader:
    """Deterministic fake reader for tests. Injected only; never a production fallback."""

    backend_id = "dummy"

    def __init__(self):
        self.generate_calls = 0
        self.load_calls: list[str] = []
        self.load_time_s: dict[str, float] = {}
        self.loaded: str | None = None
        self.tokenizer = WhitespaceOffsetTokenizer()
        self.last_load_s = 0.0

    def load(self, condition_id: str) -> None:
        name = reader_name_for_condition(condition_id)
        self.load_calls.append(name)
        if self.loaded != name:
            self.last_load_s = 0.0
            self.load_time_s[name] = 0.0
            self.loaded = name

    def unload(self) -> None:
        self.loaded = None

    def generate(self, item: dict[str, Any], documents: str) -> dict[str, Any]:
        self.generate_calls += 1
        letter = gold_letter(item)
        opt = item[f"answer_{letter.lower()}"]
        doc_ids = self.tokenizer.encode(documents, add_special_tokens=False)
        prompt_n = count_prompt_tokens(self.tokenizer, item, documents)
        return {
            "text": f"The correct answer is {letter}: {opt}",
            "technical_error": None,
            "oom": False,
            "time_to_first_token_s": None,
            "generation_time_s": 0.001,
            "end_to_end_time_s": 0.001,
            "peak_metal_memory_gb": None,
            "process_max_rss_bytes": int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
            "document_tokens": len(list(doc_ids)),
            "prompt_tokens": prompt_n,
        }


class FrozenMLXReader:
    """Pinned local MLX readers only. Requires a live ReservedExecutionContext."""

    backend_id = "mlx_local"

    def __init__(self, ctx: ReservedExecutionContext):
        if not isinstance(ctx, ReservedExecutionContext):
            raise AuthorizationError("FrozenMLXReader requires a sealed ReservedExecutionContext")
        ctx.assert_live()
        proto = ctx.protocol["readers"]
        if proto["primary"]["repository"] != FROZEN_READERS["qwen25_3b"]["repository"]:
            raise AuthorizationError("Primary reader repository mismatch")
        if proto["primary"]["revision"] != FROZEN_READERS["qwen25_3b"]["revision"]:
            raise AuthorizationError("Primary reader revision mismatch")
        if proto["scale"]["repository"] != FROZEN_READERS["qwen25_1p5b"]["repository"]:
            raise AuthorizationError("Scale reader repository mismatch")
        if proto["scale"]["revision"] != FROZEN_READERS["qwen25_1p5b"]["revision"]:
            raise AuthorizationError("Scale reader revision mismatch")
        if proto["primary"]["backend"] != "mlx_local" or proto["scale"]["backend"] != "mlx_local":
            raise AuthorizationError("Remote backends are not permitted")
        self.ctx = ctx
        self.model = None
        self.mlx_tokenizer = None
        self.tokenizer = None
        self.loaded: str | None = None
        self.load_time_s: dict[str, float] = {}
        self.last_load_s = 0.0
        self.generate_calls = 0

    def load(self, condition_id: str) -> None:
        from cac.model_policy import assert_weight_load_allowed

        self.ctx.assert_live()
        name = reader_name_for_condition(condition_id)
        spec = FROZEN_READERS[name]
        assert_weight_load_allowed(spec["repository"], spec["revision"], name)
        if self.loaded == name and self.model is not None:
            return
        self.unload()
        from cac.mlx_infer import load_mlx

        t0 = time.perf_counter()
        try:
            self.model, self.mlx_tokenizer = load_mlx(spec["repository"], spec["revision"])
        except Exception as exc:  # noqa: BLE001
            text = f"{type(exc).__name__}: {exc}"
            oom = "out of memory" in text.lower() or "oom" in text.lower()
            self.model = None
            self.mlx_tokenizer = None
            raise RuntimeError(("OOM: " if oom else "Model load failed: ") + text) from exc
        self.tokenizer = HuggingFaceOffsetTokenizer(self.mlx_tokenizer)
        self.last_load_s = time.perf_counter() - t0
        self.load_time_s[name] = self.last_load_s
        self.loaded = name

    def unload(self) -> None:
        self.model = None
        gc.collect()
        self.loaded = None

    def generate(self, item: dict[str, Any], documents: str) -> dict[str, Any]:
        self.ctx.assert_live()
        if self.model is None or self.mlx_tokenizer is None:
            raise RuntimeError("MLX reader is not loaded")
        from cac.mlx_infer import generate_one

        self.generate_calls += 1
        t0 = time.perf_counter()
        try:
            raw = generate_one(self.model, self.mlx_tokenizer, item, documents=documents, max_tokens=64)
        except Exception as exc:  # noqa: BLE001
            text = f"{type(exc).__name__}: {exc}"
            oom = "out of memory" in text.lower() or "oom" in text.lower()
            return {
                "text": None,
                "technical_error": ("OOM: " if oom else "") + text,
                "oom": oom,
                "time_to_first_token_s": None,
                "generation_time_s": time.perf_counter() - t0,
                "end_to_end_time_s": time.perf_counter() - t0,
                "peak_metal_memory_gb": None,
                "process_max_rss_bytes": int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
                "document_tokens": None,
                "prompt_tokens": None,
            }
        err = raw.get("technical_error")
        oom = bool(err and ("oom" in str(err).lower() or "out of memory" in str(err).lower()))
        ids = self.mlx_tokenizer.encode(documents, add_special_tokens=False)
        if hasattr(ids, "ids"):
            ids = list(ids.ids)
        return {
            "text": raw.get("raw_output"),
            "technical_error": err,
            "oom": oom,
            "time_to_first_token_s": raw.get("time_to_first_token_s"),
            "generation_time_s": raw.get("generation_time_s"),
            "end_to_end_time_s": raw.get("end_to_end_latency_s"),
            "peak_metal_memory_gb": raw.get("peak_metal_memory_gb"),
            "process_max_rss_bytes": raw.get("process_max_rss_bytes"),
            "document_tokens": len(list(ids)),
            "prompt_tokens": raw.get("prompt_tokens"),
        }


def make_reserved_reader(ctx: ReservedExecutionContext, injected: ReservedReader | None = None) -> ReservedReader:
    ctx.assert_live()
    if injected is not None:
        return injected
    from cac.model_policy import assert_weight_load_allowed

    for spec in FROZEN_READERS.values():
        assert_weight_load_allowed(spec["repository"], spec["revision"])
    return FrozenMLXReader(ctx)


def production_reader_module_ready() -> bool:
    from cac.protocol import load_protocol_config

    proto = load_protocol_config()
    return (
        proto["readers"]["primary"]["repository"] == FROZEN_READERS["qwen25_3b"]["repository"]
        and proto["readers"]["primary"]["revision"] == FROZEN_READERS["qwen25_3b"]["revision"]
        and proto["readers"]["scale"]["repository"] == FROZEN_READERS["qwen25_1p5b"]["repository"]
        and proto["readers"]["scale"]["revision"] == FROZEN_READERS["qwen25_1p5b"]["revision"]
        and proto["readers"]["primary"]["backend"] == "mlx_local"
        and proto["readers"]["scale"]["backend"] == "mlx_local"
        and proto["decoding"]["temperature"] == 0
        and proto["decoding"]["max_tokens"] == 64
    )
