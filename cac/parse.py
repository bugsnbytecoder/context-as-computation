from __future__ import annotations

import re

THINK_RE = re.compile(r"<think>.*?</think>", re.IGNORECASE | re.DOTALL)
LETTER_RE = re.compile(r"the correct answer is\s*([A-E])\b", re.IGNORECASE)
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
        raise ValueError(f"{item.get('item_id')}: could not map correct_text to a unique A–E option: {matches}")
    return matches[0]


def strip_reasoning_tags(text: str | None) -> str:
    if not text:
        return ""
    return THINK_RE.sub("", text).strip()


def parse_letter(text: str | None) -> tuple[str | None, str]:
    if text is None:
        return None, "invalid"
    raw = strip_reasoning_tags(text).strip()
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
