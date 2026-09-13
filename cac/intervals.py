from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CharInterval:
    text_id: str
    start: int
    end: int
    source: str = "canonical"

    def length(self) -> int:
        return max(0, self.end - self.start)

    def is_empty(self) -> bool:
        return self.end <= self.start

    def is_reversed(self) -> bool:
        return self.end < self.start


def overlap_length(a: CharInterval, b: CharInterval) -> int:
    if a.text_id != b.text_id:
        return 0
    return max(0, min(a.end, b.end) - max(a.start, b.start))


def merge_intervals(intervals: list[CharInterval]) -> list[CharInterval]:
    """Merge duplicates, overlaps, and contiguous intervals per document.

    Offsets use exclusive ends, so ``[0, 3)`` and ``[3, 5)`` become ``[0, 5)``.
    """
    grouped: dict[str, list[tuple[int, int, str]]] = {}
    for iv in intervals:
        grouped.setdefault(iv.text_id, []).append((iv.start, iv.end, iv.source))
    out: list[CharInterval] = []
    for text_id in sorted(grouped, key=_text_sort):
        xs = sorted(grouped[text_id], key=lambda t: (t[0], t[1]))
        cur_s, cur_e, src = xs[0]
        for s, e, s2 in xs[1:]:
            if s <= cur_e:
                cur_e = max(cur_e, e)
                if s2 != src:
                    src = "merged"
            else:
                out.append(CharInterval(text_id, cur_s, cur_e, src))
                cur_s, cur_e, src = s, e, s2
        out.append(CharInterval(text_id, cur_s, cur_e, src))
    return out


def _text_sort(text_id: str) -> tuple[int, str]:
    parts = text_id.split("_")
    if len(parts) == 2 and parts[1].isdigit():
        return (int(parts[1]), text_id)
    return (10**9, text_id)
