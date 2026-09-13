"""Strict A–E parser. Invalid or ambiguous output is not corrected."""
from __future__ import annotations

import re

LETTER_RE = re.compile(
    r"the correct answer is\s*([A-E])\b",
    re.IGNORECASE,
)
BARE_LETTER_RE = re.compile(r"^\s*([A-E])(?:\s*[:.)-])", re.IGNORECASE)
ANY_LETTER_RE = re.compile(r"\b([A-E])\b")


def gold_letter(item: dict) -> str:
    correct = item["correct_text"].strip()
    matches = []
    for lab in "abcde":
        opt = item[f"answer_{lab}"].strip()
        if opt == correct or opt.lower() == correct.lower():
            matches.append(lab.upper())
    if len(matches) != 1:
        raise ValueError(
            f"{item['item_id']}: could not map correct_text to a unique A–E option: {matches}"
        )
    return matches[0]


def parse_letter(text: str) -> tuple[str | None, str]:
    """Return (letter or None, validity). validity is valid|invalid."""
    if text is None:
        return None, "invalid"
    raw = text.strip()
    if not raw:
        return None, "invalid"

    hits = LETTER_RE.findall(raw)
    if hits:
        letters = {h.upper() for h in hits}
        if len(letters) == 1:
            return next(iter(letters)), "valid"
        return None, "invalid"

    m = BARE_LETTER_RE.match(raw)
    if m:
        return m.group(1).upper(), "valid"

    found = {h.upper() for h in ANY_LETTER_RE.findall(raw)}
    if len(found) == 1:
        return next(iter(found)), "valid"
    return None, "invalid"
