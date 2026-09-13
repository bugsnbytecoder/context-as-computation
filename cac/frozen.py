from __future__ import annotations

import hashlib
from typing import Any

from cac.chunking import Chunk
from cac.context import join_chunks
from cac.prompts import DOC_SEPARATOR
from cac.span_oracle import construct_padded_context


def reconstruct_documents(chunks: list[Chunk], chunk_ids: list[str], separator: str = DOC_SEPARATOR) -> str:
    by_id = {c.chunk_id: c for c in chunks}
    missing = [cid for cid in chunk_ids if cid not in by_id]
    if missing:
        raise RuntimeError(f"Frozen chunk ids not in reconstructed pool: {missing[:5]}")
    ordered = [by_id[cid] for cid in chunk_ids]
    return join_chunks(ordered, separator)


def documents_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def chunk_ids_sha256(chunk_ids: list[str]) -> str:
    return hashlib.sha256("\n".join(chunk_ids).encode("utf-8")).hexdigest()


def verify_chunk_ids(parent_ids: list[str], reused_ids: list[str]) -> bool:
    return list(parent_ids) == list(reused_ids)


def reconstruct_span_oracle(item: dict[str, Any], texts: dict[str, str], text_ids: list[str], merged, offset_maps, pad_tokens: int = 64) -> tuple[str, str]:
    docs, _rec = construct_padded_context(
        item=item,
        texts=texts,
        text_ids_ordered=text_ids,
        merged=merged,
        offset_maps=offset_maps,
        pad_tokens=pad_tokens,
    )
    return docs, documents_sha256(docs)
