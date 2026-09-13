from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Protocol


class Tokenizer(Protocol):
    def encode(self, text: str, add_special_tokens: bool = False) -> Any: ...
    def decode(self, ids: Any) -> str: ...


@dataclass
class Chunk:
    chunk_id: str
    patient_id: str
    text_id: str
    repo_index: int
    chunk_index: int
    start_token: int
    end_token: int
    n_tokens: int
    text: str

    def meta(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("text")
        return d


def _as_id_list(ids: Any) -> list[Any]:
    if hasattr(ids, "ids"):
        return list(ids.ids)
    return list(ids)


def chunk_document(
    tokenizer: Tokenizer,
    patient_id: str,
    text_id: str,
    repo_index: int,
    text: str,
    size: int,
    overlap: int,
) -> list[Chunk]:
    ids = _as_id_list(tokenizer.encode(text, add_special_tokens=False))
    if not ids:
        return []
    stride = size - overlap
    if stride <= 0:
        raise ValueError("overlap must be smaller than chunk size")
    starts = list(range(0, len(ids), stride))
    chunks: list[Chunk] = []
    for i, start in enumerate(starts):
        piece = ids[start : start + size]
        if not piece:
            continue
        if i > 0 and len(piece) <= overlap:
            continue
        end = start + len(piece)
        chunks.append(
            Chunk(
                chunk_id=f"{patient_id}:{text_id}:{i}",
                patient_id=patient_id,
                text_id=text_id,
                repo_index=repo_index,
                chunk_index=i,
                start_token=start,
                end_token=end,
                n_tokens=len(piece),
                text=tokenizer.decode(piece),
            )
        )
    return chunks


def chunk_patients(
    tokenizer: Tokenizer,
    patients: dict[str, Any],
    size: int,
    overlap: int,
) -> dict[str, list[Chunk]]:
    out: dict[str, list[Chunk]] = {}
    for pid, bundle in patients.items():
        acc: list[Chunk] = []
        for repo_index, text_id in enumerate(bundle["text_ids"]):
            acc.extend(
                chunk_document(
                    tokenizer,
                    pid,
                    text_id,
                    repo_index,
                    bundle["texts"][text_id],
                    size,
                    overlap,
                )
            )
        out[pid] = acc
    return out
