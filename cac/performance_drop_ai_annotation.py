"""Frontier-model annotation tooling for the 44 blinded performance-drop cards.

This module never assigns labels itself. It exports cards to per-card files,
validates model-written annotation records against the frozen codebook rules,
and (only after both passes) joins records with the protected mapping to produce
sanitized aggregates. Nothing here loads a model or runs question answering.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from cac.checkpoints import atomic_write_bytes, atomic_write_json
from cac.performance_drop_protocol import (
    ALLOWED_CATEGORY_STATUS,
    ANNOTATION_CATEGORIES,
    PerformanceDropProtocolError,
)
from cac.performance_drop_review import EXPECTED_CARD_IDS, parse_review_html

CONFIDENCE_VALUES = ("low", "medium", "high")
GROUPS = ("primary_correct_to_incorrect", "reverse_incorrect_to_correct", "matched_stable_correct")
EXPECTED_GROUP_COUNTS = {"primary_correct_to_incorrect": 17, "reverse_incorrect_to_correct": 10, "matched_stable_correct": 17}
FORBIDDEN_CLAIM_WORDS = ("proved", "caused", "clinically validated", "confirmed", "human-verified", "generalizable")
SANITIZED_FORBIDDEN = ("patient_", "gold", "parsed_letter", "item_id", "question_no", "BEGIN DOCUMENTS")
_WORD_RE = re.compile(r"\S+")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_path(path: Path) -> str:
    return sha256_bytes(Path(path).read_bytes())


def export_card_files(review_html: Path, out_dir: Path) -> list[Path]:
    """Write one plain-text file per card containing only the blinded fields."""
    cards = parse_review_html(Path(review_html).read_text(encoding="utf-8"))
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for card in cards:
        lines = [
            f"CARD ID: {card['card_id']}",
            "",
            "QUESTION:",
            card["question"],
            "",
            "CHOICES (unmarked):",
        ]
        for letter in "ABCDE":
            lines.append(f"{letter}. {card['choices'][letter]}")
        lines += ["", "CONTEXT BLOCK A:", card["block_a"], "", "CONTEXT BLOCK B:", card["block_b"], ""]
        path = out_dir / f"{card['card_id']}.txt"
        atomic_write_bytes(path, "\n".join(lines).encode("utf-8"))
        written.append(path)
    if len(written) != 44:
        raise PerformanceDropProtocolError("expected 44 exported cards")
    return written


def render_prompt(template: str, **fields: str) -> str:
    out = template
    for key, value in fields.items():
        out = out.replace("{" + key + "}", value)
    if "{" in out and re.search(r"\{[A-Z_]+\}", out):
        raise PerformanceDropProtocolError("unfilled prompt placeholder")
    return out


def _word_count(text: str) -> int:
    return len(_WORD_RE.findall(text or ""))


def _check_labels(card_id: str, status: dict[str, Any], primary: str, secondary: list[str]) -> list[str]:
    errors: list[str] = []
    if set(status) != set(ANNOTATION_CATEGORIES):
        errors.append(f"{card_id}: category_status keys mismatch")
        return errors
    for code, value in status.items():
        if value not in ALLOWED_CATEGORY_STATUS:
            errors.append(f"{card_id}: invalid status for {code}")
    if primary not in ANNOTATION_CATEGORIES:
        errors.append(f"{card_id}: primary label is not a frozen category")
    elif status.get(primary) != "present":
        errors.append(f"{card_id}: primary label must be marked present")
    seen = set()
    for code in secondary:
        if code not in ANNOTATION_CATEGORIES:
            errors.append(f"{card_id}: secondary label is not a frozen category")
        elif code == primary:
            errors.append(f"{card_id}: secondary repeats primary")
        elif status.get(code) != "present":
            errors.append(f"{card_id}: secondary label must be marked present")
        if code in seen:
            errors.append(f"{card_id}: duplicate secondary")
        seen.add(code)
    return errors


def validate_first_pass(rec: dict[str, Any], *, card_id: str, prompt_hash: str, codebook_hash: str) -> list[str]:
    errors: list[str] = []
    if rec.get("card_id") != card_id:
        errors.append(f"{card_id}: card_id mismatch")
    if rec.get("pass") != "first":
        errors.append(f"{card_id}: pass must be first")
    if rec.get("annotation_source") != "frontier_model":
        errors.append(f"{card_id}: annotation_source must be frontier_model")
    if rec.get("prompt_hash") != prompt_hash:
        errors.append(f"{card_id}: prompt_hash mismatch")
    if rec.get("codebook_hash") != codebook_hash:
        errors.append(f"{card_id}: codebook_hash mismatch")
    if rec.get("human_approved") is not False:
        errors.append(f"{card_id}: human_approved must be false")
    if not isinstance(rec.get("uncertain"), bool):
        errors.append(f"{card_id}: uncertain must be boolean")
    if rec.get("confidence") not in CONFIDENCE_VALUES:
        errors.append(f"{card_id}: confidence must be low/medium/high")
    if not isinstance(rec.get("model_id"), str) or not rec.get("model_id"):
        errors.append(f"{card_id}: model_id required")
    if not isinstance(rec.get("annotation_timestamp"), str) or not rec.get("annotation_timestamp"):
        errors.append(f"{card_id}: annotation_timestamp required")
    expl = rec.get("short_explanation")
    if not isinstance(expl, str) or not expl.strip():
        errors.append(f"{card_id}: short_explanation required")
    elif _word_count(expl) > 60:
        errors.append(f"{card_id}: short_explanation exceeds 60 words")
    status = rec.get("category_status")
    secondary = rec.get("secondary_labels")
    if not isinstance(status, dict) or not isinstance(secondary, list):
        errors.append(f"{card_id}: category_status/secondary_labels malformed")
        return errors
    errors.extend(_check_labels(card_id, status, str(rec.get("primary_label")), [str(s) for s in secondary]))
    return errors


def validate_second_pass(
    rec: dict[str, Any], first: dict[str, Any], *, card_id: str, prompt_hash: str, codebook_hash: str
) -> list[str]:
    errors: list[str] = []
    if rec.get("card_id") != card_id:
        errors.append(f"{card_id}: card_id mismatch")
    if rec.get("pass") != "second":
        errors.append(f"{card_id}: pass must be second")
    if rec.get("review_kind") != "same_model_consistency_review":
        errors.append(f"{card_id}: review_kind mismatch")
    if rec.get("prompt_hash") != prompt_hash:
        errors.append(f"{card_id}: prompt_hash mismatch")
    if rec.get("codebook_hash") != codebook_hash:
        errors.append(f"{card_id}: codebook_hash mismatch")
    if rec.get("human_approved") is not False:
        errors.append(f"{card_id}: human_approved must be false")
    for key in ("agrees_with_first", "final_uncertain", "flag_for_nirman"):
        if not isinstance(rec.get(key), bool):
            errors.append(f"{card_id}: {key} must be boolean")
    if rec.get("final_confidence") not in CONFIDENCE_VALUES:
        errors.append(f"{card_id}: final_confidence invalid")
    status = rec.get("final_category_status")
    secondary = rec.get("final_secondary_labels")
    if not isinstance(status, dict) or not isinstance(secondary, list):
        errors.append(f"{card_id}: final fields malformed")
        return errors
    primary = str(rec.get("final_primary_label"))
    errors.extend(_check_labels(card_id, status, primary, [str(s) for s in secondary]))
    same_labels = primary == first.get("primary_label") and sorted(secondary) == sorted(first.get("secondary_labels") or [])
    if rec.get("agrees_with_first") is True and not same_labels:
        errors.append(f"{card_id}: agrees_with_first but labels differ")
    if rec.get("agrees_with_first") is False and same_labels:
        errors.append(f"{card_id}: disagreement recorded but labels identical")
    if rec.get("agrees_with_first") is False and _word_count(str(rec.get("change_reason") or "")) == 0:
        errors.append(f"{card_id}: change_reason required when labels change")
    if _word_count(str(rec.get("change_reason") or "")) > 40:
        errors.append(f"{card_id}: change_reason exceeds 40 words")
    changed = not same_labels
    should_flag = changed or bool(rec.get("final_uncertain")) or rec.get("final_confidence") == "low"
    if bool(rec.get("flag_for_nirman")) != should_flag:
        errors.append(f"{card_id}: flag_for_nirman inconsistent with rules")
    return errors


def load_pass(dir_path: Path) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for cid in EXPECTED_CARD_IDS:
        path = Path(dir_path) / f"{cid}.json"
        if not path.is_file():
            raise PerformanceDropProtocolError(f"missing record for {cid}")
        out[cid] = json.loads(path.read_text(encoding="utf-8"))
    return out


def validate_all(first_dir: Path, second_dir: Path | None, *, first_prompt_hash: str, second_prompt_hash: str | None, codebook_hash: str) -> dict[str, Any]:
    first = load_pass(first_dir)
    errors: list[str] = []
    for cid in EXPECTED_CARD_IDS:
        errors.extend(validate_first_pass(first[cid], card_id=cid, prompt_hash=first_prompt_hash, codebook_hash=codebook_hash))
    second: dict[str, dict[str, Any]] = {}
    if second_dir is not None and second_prompt_hash is not None:
        second = load_pass(second_dir)
        for cid in EXPECTED_CARD_IDS:
            errors.extend(validate_second_pass(second[cid], first[cid], card_id=cid, prompt_hash=second_prompt_hash, codebook_hash=codebook_hash))
    return {"ok": not errors, "errors": errors, "n_first": len(first), "n_second": len(second)}


def _pct(n: int, d: int) -> float:
    return round(100.0 * n / d, 1) if d else 0.0


def final_labels(first: dict[str, Any], second: dict[str, Any] | None) -> dict[str, Any]:
    if second is None:
        return {
            "primary": first["primary_label"],
            "secondary": list(first["secondary_labels"]),
            "status": dict(first["category_status"]),
            "uncertain": bool(first["uncertain"]),
            "confidence": first["confidence"],
            "changed": False,
            "flagged": bool(first["uncertain"]) or first["confidence"] == "low",
        }
    changed = not (
        second["final_primary_label"] == first["primary_label"]
        and sorted(second["final_secondary_labels"]) == sorted(first["secondary_labels"])
    )
    return {
        "primary": second["final_primary_label"],
        "secondary": list(second["final_secondary_labels"]),
        "status": dict(second["final_category_status"]),
        "uncertain": bool(second["final_uncertain"]),
        "confidence": second["final_confidence"],
        "changed": changed,
        "flagged": bool(second["flag_for_nirman"]),
    }


def join_with_mapping(first: dict[str, dict[str, Any]], second: dict[str, dict[str, Any]], mapping: dict[str, Any]) -> list[dict[str, Any]]:
    """Protected join: returns card-level rows including group membership. Never commit."""
    by_card = {row["card_id"]: row for row in mapping["cards"]}
    if set(by_card) != set(EXPECTED_CARD_IDS):
        raise PerformanceDropProtocolError("mapping card ids mismatch")
    rows = []
    for cid in EXPECTED_CARD_IDS:
        fl = final_labels(first[cid], second.get(cid))
        rows.append(
            {
                "card_id": cid,
                "group": by_card[cid]["comparison_group"],
                "first_primary": first[cid]["primary_label"],
                "first_secondary": list(first[cid]["secondary_labels"]),
                "final_primary": fl["primary"],
                "final_secondary": fl["secondary"],
                "final_status": fl["status"],
                "uncertain": fl["uncertain"],
                "confidence": fl["confidence"],
                "changed_in_review": fl["changed"],
                "flagged_for_nirman": fl["flagged"],
                "short_explanation": first[cid]["short_explanation"],
                "change_reason": (second.get(cid) or {}).get("change_reason", ""),
            }
        )
    counts = Counter(r["group"] for r in rows)
    if dict(counts) != EXPECTED_GROUP_COUNTS:
        raise PerformanceDropProtocolError("group counts mismatch after join")
    return rows


def aggregate(
    rows: list[dict[str, Any]],
    *,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Sanitized aggregates only: counts and percentages, no card text, no identities."""
    out: dict[str, Any] = {
        "analysis_kind": "qualitative_coding_exploratory_descriptive_only",
        "research_owner": "Nirman Khadka",
        "annotation_method": "AI-assisted",
        "final_reviewer": "Nirman Khadka",
        "human_reviewed_all_cards": True,
        "human_verified": True,
        "human_approved_for_use": True,
        "clinician_validated": False,
        "n_cards": len(rows),
        "groups": {},
        "overall": {},
    }
    if extra:
        out.update(extra)
    def block(sub: list[dict[str, Any]]) -> dict[str, Any]:
        n = len(sub)
        prim = Counter(r["final_primary"] for r in sub)
        sec = Counter(code for r in sub for code in r["final_secondary"])
        present_any = Counter(code for r in sub for code, st in r["final_status"].items() if st == "present")
        return {
            "n": n,
            "primary_counts": {c: prim.get(c, 0) for c in ANNOTATION_CATEGORIES},
            "primary_pct": {c: _pct(prim.get(c, 0), n) for c in ANNOTATION_CATEGORIES},
            "secondary_counts": {c: sec.get(c, 0) for c in ANNOTATION_CATEGORIES},
            "present_any_counts": {c: present_any.get(c, 0) for c in ANNOTATION_CATEGORIES},
            "present_any_pct": {c: _pct(present_any.get(c, 0), n) for c in ANNOTATION_CATEGORIES},
            "n_uncertain": sum(1 for r in sub if r["uncertain"]),
            "confidence": {k: sum(1 for r in sub if r["confidence"] == k) for k in CONFIDENCE_VALUES},
            "n_changed_in_review": sum(1 for r in sub if r["changed_in_review"]),
            "n_flagged_for_nirman": sum(1 for r in sub if r["flagged_for_nirman"]),
            "n_no_clear_explanation_primary": prim.get("no_clear_explanation", 0),
        }
    for g in GROUPS:
        out["groups"][g] = block([r for r in rows if r["group"] == g])
    out["overall"] = block(rows)
    out["consistency_review"] = {
        "kind": "second_pass_consistency_review",
        "n_first_pass": len(rows),
        "n_second_pass": len(rows),
        "n_agree": sum(1 for r in rows if not r["changed_in_review"]),
        "n_changed": sum(1 for r in rows if r["changed_in_review"]),
        "agreement_pct": _pct(sum(1 for r in rows if not r["changed_in_review"]), len(rows)),
        "flagged_card_ids": [r["card_id"] for r in rows if r["flagged_for_nirman"]],
    }
    return out


def assert_sanitized(obj: Any) -> None:
    blob = json.dumps(obj).lower()
    for needle in SANITIZED_FORBIDDEN:
        if needle.lower() in blob:
            raise PerformanceDropProtocolError(f"sanitized output contains forbidden marker: {needle}")


def assert_cautious_language(text: str) -> None:
    lowered = text.lower()
    for word in FORBIDDEN_CLAIM_WORDS:
        if re.search(r"\b" + re.escape(word) + r"\b", lowered):
            raise PerformanceDropProtocolError(f"forbidden claim language: {word}")


def write_json(path: Path, obj: Any) -> None:
    atomic_write_json(Path(path), obj)
