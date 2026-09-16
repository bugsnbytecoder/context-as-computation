from __future__ import annotations

import hashlib
import json
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Sequence

from cac.data import assert_no_reserved
from cac.dense import l2_normalize


BGE_SMALL = "BAAI/bge-small-en-v1.5"
BGE_QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "


def query_text(question: str) -> str:
    """Official BGE short-query-to-passage instruction. Question text only."""
    return BGE_QUERY_INSTRUCTION + question


def assert_query_has_no_answers(query: str, item: dict[str, Any]) -> None:
    for key in ("answer_a", "answer_b", "answer_c", "answer_d", "answer_e", "correct_text"):
        val = item.get(key)
        if val and val in query and val not in item["question"]:
            raise RuntimeError(f"Answer leakage into dense query via {key}")
    if item.get("evidence_text_ids"):
        for tid in item["evidence_text_ids"]:
            if tid and tid in query:
                raise RuntimeError("Gold document id leaked into dense query")


class EmbeddingBackend(ABC):
    model_id: str
    revision: str | None

    @abstractmethod
    def embed(self, texts: list[str], *, is_query: bool) -> list[list[float]]:
        raise NotImplementedError


class HashEmbeddingBackend(EmbeddingBackend):
    """Deterministic synthetic embedder for tests. Not used in the scientific run."""

    model_id = "hash-dummy"
    revision = "test"

    def __init__(self, dim: int = 8):
        self.dim = dim

    def embed(self, texts: list[str], *, is_query: bool) -> list[list[float]]:
        out = []
        for text in texts:
            vec = [0.0] * self.dim
            for tok in text.lower().split():
                h = int(hashlib.sha256(tok.encode()).hexdigest(), 16)
                vec[h % self.dim] += 1.0 + (h % 7) / 10.0
            out.append(l2_normalize(vec))
        return out


class BGEBackend(EmbeddingBackend):
    model_id = BGE_SMALL

    def __init__(self, revision: str | None = None, device: str | None = None):
        self.revision = revision
        self.device = device
        self._model = None
        self.load_s: float | None = None

    def load(self) -> None:
        from cac.model_policy import assert_embedding_load_allowed

        assert_embedding_load_allowed(self.model_id, self.revision)
        t0 = time.perf_counter()
        from sentence_transformers import SentenceTransformer

        kwargs: dict[str, Any] = {}
        if self.revision:
            kwargs["revision"] = self.revision
        if self.device:
            kwargs["device"] = self.device
        self._model = SentenceTransformer(self.model_id, **kwargs)
        if self.revision is None:
            try:
                self.revision = getattr(self._model, "model_card_data", None) and None
            except Exception:
                pass
            repo = getattr(self._model, "_model_card_vars", {}) or {}
            self.revision = self.revision or _snapshot_revision(self.model_id)
        self.load_s = time.perf_counter() - t0

    def embed(self, texts: list[str], *, is_query: bool) -> list[list[float]]:
        if self._model is None:
            self.load()
        payload = [query_text(t) if is_query else t for t in texts]
        vecs = self._model.encode(
            payload,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return [list(map(float, v)) for v in vecs]


def _snapshot_revision(repo: str) -> str | None:
    try:
        from huggingface_hub import HfApi

        return HfApi().model_info(repo).sha
    except Exception:
        return None


def cache_key(model_id: str, revision: str | None, chunk_id: str, text: str) -> str:
    h = hashlib.sha256(text.encode()).hexdigest()
    return f"{model_id}|{revision or 'none'}|{chunk_id}|{h}"


class EmbeddingCache:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.data: dict[str, list[float]] = {}
        if self.path.exists():
            self.data = json.loads(self.path.read_text())

    def get(self, key: str) -> list[float] | None:
        return self.data.get(key)

    def put(self, key: str, vec: Sequence[float]) -> None:
        self.data[key] = list(vec)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data))


def index_chunks(
    backend: EmbeddingBackend,
    chunks: list[Any],
    *,
    reserved: list[str],
    cache: EmbeddingCache | None = None,
) -> tuple[list[list[float]], float]:
    pids = [c.patient_id for c in chunks]
    assert_no_reserved(pids, reserved, context="dense document indexing")
    vectors: list[list[float] | None] = [None] * len(chunks)
    missing_idx: list[int] = []
    missing_text: list[str] = []
    for i, ch in enumerate(chunks):
        key = cache_key(backend.model_id, backend.revision, ch.chunk_id, ch.text)
        if cache is not None:
            hit = cache.get(key)
            if hit is not None:
                vectors[i] = hit
                continue
        missing_idx.append(i)
        missing_text.append(ch.text)
    t0 = time.perf_counter()
    if missing_text:
        encoded = backend.embed(missing_text, is_query=False)
        for i, vec in zip(missing_idx, encoded):
            vectors[i] = vec
            if cache is not None:
                ch = chunks[i]
                cache.put(cache_key(backend.model_id, backend.revision, ch.chunk_id, ch.text), vec)
    elapsed = time.perf_counter() - t0
    if any(v is None for v in vectors):
        raise RuntimeError("dense index incomplete")
    return [v for v in vectors if v is not None], elapsed
