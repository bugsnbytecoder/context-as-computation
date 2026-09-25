from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

from cac.checkpoints import atomic_write_bytes, atomic_write_json
from cac.performance_drop_analysis import classify_pair, load_pack_token_ids, load_stage, token_prefix_ok
from cac.performance_drop_cards import (
    N_CARDS,
    assign_neutral_card_ids,
    canonical_item_key,
    first_packet_membership,
    match_stable_correct,
)
from cac.performance_drop_protocol import (
    ANNOTATION_CATEGORIES,
    PerformanceDropAuthorizationError,
    PerformanceDropProtocolError,
    assert_performance_drop_card_generation_allowed,
    expected_hashes,
    validate_amendment,
    validate_hash_manifest,
    validate_parent_v1_1_immutable,
)
from cac.performance_drop_question_extract import extract_selected_question_fields
from cac.paths import project_root
from cac.stage_b_load import DEFAULT_DATASET_REL

LEAK_NEEDLES = (
    "patient_",
    "stage_b",
    "stage_c",
    "stage b",
    "stage c",
    "correct_to_incorrect",
    "incorrect_to_correct",
    "stable_correct",
    "stable_incorrect",
    "gold_letter",
    "parsed_letter",
    "requested_budget",
    "item_id",
    "question_no",
    "comparison_group",
    "n_supporting_documents",
    "artifacts/stage",
    "benchmark_v5",
    "Context Block A is 4096",
)


def _rows_for_matching(stage: str, loaded: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    acc = {}
    for row in loaded["accuracy"]:
        acc.setdefault(row["item_id"], {})[int(row["requested_budget"])] = row
    out = {"primary": [], "reverse": [], "stable_correct": [], "stable_incorrect": []}
    for item in loaded["item_index"]:
        iid = item["item_id"]
        classified = classify_pair(acc[iid][4096], acc[iid][8192])
        cx = loaded["complexity_by_item"][iid]
        rec = {
            "stage": stage,
            "item_id": iid,
            "patient_id": item["patient_id"],
            "question_no": int(item["question_no"]),
            "n_supporting_documents": cx["n_supporting_documents"],
            "relative_evidence_position_tertile": cx.get("relative_evidence_position_tertile"),
            "record_length_tertile": cx.get("record_length_tertile"),
            "evidence_mass_tertile": cx.get("evidence_mass_tertile"),
        }
        if classified["outcome"] == "correct_to_incorrect":
            out["primary"].append(rec)
        elif classified["outcome"] == "incorrect_to_correct":
            out["reverse"].append(rec)
        elif classified["outcome"] == "stable_correct":
            out["stable_correct"].append(rec)
        else:
            out["stable_incorrect"].append(rec)
    return out


def split_saved_context(text_k: str, text_m: str, ids_k: list, ids_m: list) -> tuple[str, str]:
    if not token_prefix_ok(ids_k, ids_m):
        raise PerformanceDropProtocolError("token prefix nesting failed")
    if not text_m.startswith(text_k):
        raise PerformanceDropProtocolError("saved 4096 document_text is not a string prefix of 8192")
    return text_k, text_m[len(text_k) :]


def _chrome_shell() -> list[str]:
    return [
        "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">",
        "<title>Review packet</title>",
        "<style>",
        "body{font-family:Georgia,serif;max-width:52rem;margin:1.5rem auto;padding:0 1rem;line-height:1.45}",
        "article{border-top:1px solid #444;padding:1.5rem 0}",
        "pre{white-space:pre-wrap;background:#f6f6f4;padding:0.8rem;border:1px solid #ddd}",
        "ol.opts{list-style:upper-alpha}",
        "nav a{margin-right:1rem}",
        "</style></head><body>",
        "<h1>Review packet</h1>",
        "<p>Mark categories present, absent, uncertain, or not applicable. Choose one primary category. Optional secondary categories are allowed. Do not use outside notes.</p>",
    ]


def render_review_html(cards: list[dict[str, Any]]) -> str:
    parts = _chrome_shell()
    chrome = list(parts)
    n = len(cards)
    cats = "".join(
        f"<li><label><input type=\"checkbox\" disabled> {html.escape(code)}</label></li>"
        for code in ANNOTATION_CATEGORIES
    )
    for i, card in enumerate(cards):
        cid = html.escape(card["card_id"])
        prev_id = cards[i - 1]["card_id"] if i else None
        next_id = cards[i + 1]["card_id"] if i + 1 < n else None
        nav = []
        if prev_id:
            nav.append(f"<a href=\"#{html.escape(prev_id)}\">Previous</a>")
        if next_id:
            nav.append(f"<a href=\"#{html.escape(next_id)}\">Next</a>")
        choices = "".join(
            f"<li>{html.escape(card['choices'][letter])}</li>"
            for letter in "ABCDE"
        )
        article_open = f"<article id=\"{cid}\"><h2>{cid}</h2><nav>{''.join(nav)}</nav>"
        footer = (
            "<h3>Categories</h3><ul>"
            + cats
            + "</ul>"
            "<p>Primary category: _____________</p>"
            "<p>Secondary categories: _____________</p>"
            "<p>Uncertain: [ ]</p>"
            "<p>Reviewer notes:</p><p>______________________________</p>"
            "</article>"
        )
        parts.append(article_open)
        parts.append(f"<h3>Question</h3><p>{html.escape(card['question'])}</p>")
        parts.append(f"<h3>Choices</h3><ol class=\"opts\">{choices}</ol>")
        parts.append("<h3>Context Block A</h3>")
        parts.append(f"<pre>{html.escape(card['block_a'])}</pre>")
        parts.append("<h3>Context Block B</h3>")
        parts.append(f"<pre>{html.escape(card['block_b'])}</pre>")
        parts.append(footer)
        chrome.append(article_open)
        chrome.append("<h3>Question</h3><p></p>")
        chrome.append("<h3>Choices</h3><ol class=\"opts\"></ol>")
        chrome.append("<h3>Context Block A</h3><pre></pre>")
        chrome.append("<h3>Context Block B</h3><pre></pre>")
        chrome.append(footer)
    parts.append("</body></html>")
    chrome.append("</body></html>")
    html_text = "".join(parts)
    audit_packet_chrome("".join(chrome))
    if "<!--" in html_text:
        raise PerformanceDropProtocolError("packet leak: html comment")
    if re.search(r"<(script|iframe|object)\b", html_text, re.I):
        raise PerformanceDropProtocolError("packet leak: executable html")
    return html_text


def write_annotation_form(path: Path, card_ids: list[str]) -> None:
    header = (
        ["card_id"]
        + [f"{c}_present_absent_uncertain_na" for c in ANNOTATION_CATEGORIES]
        + ["primary_category", "secondary_categories", "uncertain", "reviewer_notes"]
    )
    lines = [",".join(header)]
    for cid in card_ids:
        lines.append(",".join([cid] + [""] * (len(header) - 1)))
    atomic_write_bytes(path, ("\n".join(lines) + "\n").encode("utf-8"))


def audit_packet_text(text: str) -> None:
    lowered = text.lower()
    for needle in LEAK_NEEDLES:
        if needle in lowered:
            raise PerformanceDropProtocolError(f"packet leak: {needle}")


def audit_packet_chrome(html_text: str, cards: list[dict[str, Any]] | None = None) -> None:
    del cards
    audit_packet_text(html_text)


def generate_card_packet(*, execution: dict[str, Any] | None = None) -> dict[str, Any]:
    exe = assert_performance_drop_card_generation_allowed(execution)
    if exe.get("execute_inference") or exe.get("load_model") or exe.get("tasks_2_3_authorized"):
        raise PerformanceDropAuthorizationError("inference or Tasks 2/3 must stay closed")
    if exe.get("performance_drop_human_review_authorized"):
        raise PerformanceDropAuthorizationError("human review is not authorized")
    root = project_root()
    validate_parent_v1_1_immutable()
    validate_hash_manifest()
    validate_amendment()
    hashes = expected_hashes()
    if hashes["protocol_document_sha256"] != "6b49895e302feace547e03cc0d58d31d15a6befe858903bcb71090d45500c05b":
        raise PerformanceDropProtocolError("parent protocol hash mismatch")
    loaded_b = load_stage("B", root)
    loaded_c = load_stage("C", root)
    groups_b = _rows_for_matching("B", loaded_b)
    groups_c = _rows_for_matching("C", loaded_c)
    primaries = groups_b["primary"] + groups_c["primary"]
    reverses = groups_b["reverse"] + groups_c["reverse"]
    stables = groups_b["stable_correct"] + groups_c["stable_correct"]
    if len(primaries) != 17 or len(reverses) != 10:
        raise PerformanceDropProtocolError("frozen census counts do not match saved outcomes")
    matches = match_stable_correct(primaries, stables)
    selected = first_packet_membership(
        primaries=primaries, reverses=reverses, matches=matches, stable_correct=stables
    )
    ids = assign_neutral_card_ids(selected)
    by_key = {canonical_item_key(r): r for r in selected}
    wanted = {(r["patient_id"], int(r["question_no"])) for r in selected}
    if any(q < 0 or q > 9 for _, q in wanted):
        raise PerformanceDropProtocolError("selected question index outside 0–9")
    dataset = root / DEFAULT_DATASET_REL
    extracted = extract_selected_question_fields(
        dataset,
        wanted,
        extract_question_fields=True,
        open_longhealth=True,
        tasks_2_3_authorized=False,
    )
    cards = []
    for rec in ids:
        row = by_key[rec["item_key"]]
        qfields = extracted[(row["patient_id"], int(row["question_no"]))]
        run = loaded_b["run_dir"] if row["stage"] == "B" else loaded_c["run_dir"]
        ids_k, text_k = load_pack_token_ids(run, row["item_id"], 4096)
        ids_m, text_m = load_pack_token_ids(run, row["item_id"], 8192)
        block_a, block_b = split_saved_context(text_k, text_m, ids_k, ids_m)
        cards.append(
            {
                "card_id": rec["card_id"],
                "review_order": rec["review_order"],
                "question": qfields["question"],
                "choices": {
                    "A": qfields["answer_a"],
                    "B": qfields["answer_b"],
                    "C": qfields["answer_c"],
                    "D": qfields["answer_d"],
                    "E": qfields["answer_e"],
                },
                "block_a": block_a,
                "block_b": block_b,
            }
        )
    html_text = render_review_html(cards)
    packet_dir = root / "artifacts" / "performance_drop" / "review_packet_v1"
    map_dir = root / "artifacts" / "performance_drop" / "review_mapping_v1"
    packet_dir.mkdir(parents=True, exist_ok=True)
    map_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_bytes(packet_dir / "review.html", html_text.encode("utf-8"))
    write_annotation_form(packet_dir / "annotation_form.csv", [c["card_id"] for c in cards])
    instructions = (
        "Open review.html in a local browser (File > Open).\n"
        "Work one card at a time using Previous/Next.\n"
        "Record labels only in annotation_form.csv in this same folder.\n"
        "Do not copy context into email, git, or chat.\n"
        "Return the completed CSV only; keep this folder on disk.\n"
    )
    atomic_write_bytes(packet_dir / "HOW_TO_REVIEW.txt", instructions.encode("utf-8"))
    audit_packet_text(instructions)
    form_text = (packet_dir / "annotation_form.csv").read_text()
    mapping = {
        "n_cards": N_CARDS,
        "seed": 20260916,
        "cards": [
            {
                "card_id": rec["card_id"],
                "review_order": rec["review_order"],
                "item_key": rec["item_key"],
                "comparison_group": by_key[rec["item_key"]]["comparison_group"],
            }
            for rec in ids
        ],
        "matches": matches,
    }
    atomic_write_json(map_dir / "card_to_item.json", mapping)
    groups = [row["comparison_group"] for row in mapping["cards"]]
    if groups.count("primary_correct_to_incorrect") != 17:
        raise PerformanceDropProtocolError("mapping primary count mismatch")
    if groups.count("reverse_incorrect_to_correct") != 10:
        raise PerformanceDropProtocolError("mapping reverse count mismatch")
    if groups.count("matched_stable_correct") != 17:
        raise PerformanceDropProtocolError("mapping control count mismatch")
    if any(g == "stable_incorrect" or "unsuccessful" in g for g in groups):
        raise PerformanceDropProtocolError("stable-unsuccessful cards are not permitted")
    for rec in ids:
        if rec["item_key"] in html_text:
            raise PerformanceDropProtocolError("item identity leaked into review html")
        if rec["item_key"] in form_text:
            raise PerformanceDropProtocolError("item identity leaked into annotation form")
    n_fallback = sum(1 for m in matches if m["same_patient_fallback"])
    n_same = sum(1 for m in matches if m["same_patient"])
    audit_packet_text(form_text)
    if "gold" in form_text.lower() or "patient_" in form_text.lower():
        raise PerformanceDropProtocolError("annotation form leaked identity")
    atomic_write_json(
        packet_dir / "generation_counts.json",
        {
            "n_cards": 44,
            "n_primary": 17,
            "n_reverse": 10,
            "n_matched_stable_correct": 17,
            "n_stable_unsuccessful_cards": 0,
            "n_same_patient_matches": n_same,
            "n_same_patient_fallbacks": n_fallback,
            "seed": 20260916,
            "field_isolated_extraction": True,
            "labels_prefilled": False,
            "human_review_started": False,
        },
    )
    sanitized = {
        "n_cards": 44,
        "n_primary": 17,
        "n_reverse": 10,
        "n_matched_stable_correct": 17,
        "n_stable_unsuccessful_cards": 0,
        "n_same_patient_matches": n_same,
        "n_same_patient_fallbacks": n_fallback,
        "seed": 20260916,
        "field_isolated_extraction": True,
        "packet_format": "offline_html_plus_csv_form",
        "human_review_started": False,
        "labels_prefilled": False,
    }
    return sanitized
