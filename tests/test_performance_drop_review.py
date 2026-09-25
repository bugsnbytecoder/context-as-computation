from __future__ import annotations

import json
import threading
from pathlib import Path
from urllib.request import Request, urlopen

import pytest

from cac.performance_drop_packet import render_review_html, write_annotation_form
from cac.performance_drop_protocol import (
    ANNOTATION_CATEGORIES,
    HUMAN_REVIEW_COMPLETE_STATUS,
    INTERFACE_VERSION,
    PerformanceDropAuthorizationError,
    PerformanceDropProtocolError,
    assert_inference_blocked,
    assert_longhealth_and_tasks_blocked,
    assert_model_load_blocked,
    assert_performance_drop_human_review_allowed,
)
from cac.performance_drop_review import (
    EXPECTED_CARD_IDS,
    ReviewSession,
    card_validation_errors,
    expected_csv_headers,
    load_codebook_category_help,
    open_review_session,
)
from cac.performance_drop_review_server import local_url, serve_review

ROOT = Path(__file__).resolve().parents[1]


def live_exe() -> dict:
    return {
        "protocol_id": "performance_drop_analysis_protocol",
        "protocol_version": "1.0",
        "performance_drop_protocol_status": "performance_drop_human_annotation_authorized_pending_nirman",
        "status": "performance_drop_human_annotation_authorized_pending_nirman",
        "performance_drop_analysis_authorized": False,
        "performance_drop_card_generation_authorized": False,
        "performance_drop_human_review_authorized": True,
        "human_reviewer": "Nirman Khadka",
        "human_review_scope": "blinded_44_card_packet_only",
        "open_protected_review_packet_by_human": True,
        "annotation_ingestion_authorized": False,
        "open_card_to_item_mapping": False,
        "open_protected_stage_b_c_artifacts": False,
        "open_longhealth": False,
        "extract_question_fields": False,
        "execute_inference": False,
        "execute_longhealth_inference": False,
        "load_model": False,
        "stage_c_authorized": False,
        "tasks_2_3_authorized": False,
        "authorized_by": "Nirman Khadka",
        "authorization_scope": "blinded_44_card_packet_only",
    }


def synthetic_cards() -> list[dict]:
    cards = []
    for i, cid in enumerate(EXPECTED_CARD_IDS, start=1):
        cards.append(
            {
                "card_id": cid,
                "question": f"Synthetic question {i}?",
                "choices": {letter: f"choice-{letter.lower()}-{i}" for letter in "ABCDE"},
                "block_a": f"prefix block {i}",
                "block_b": f"added block {i}",
            }
        )
    return cards


def make_packet(tmp: Path) -> Path:
    packet = tmp / "packet"
    packet.mkdir()
    html = render_review_html(synthetic_cards())
    (packet / "review.html").write_text(html, encoding="utf-8")
    write_annotation_form(packet / "annotation_form.csv", list(EXPECTED_CARD_IDS))
    return packet


def complete_payload(primary: str = "irrelevant", secondary: list[str] | None = None) -> dict:
    cats = {code: "absent" for code in ANNOTATION_CATEGORIES}
    cats[primary] = "present"
    for code in secondary or []:
        cats[code] = "present"
    return {
        "categories": cats,
        "primary_category": primary,
        "secondary_categories": list(secondary or []),
        "uncertain": "false",
        "reviewer_notes": "",
    }


def test_codebook_help_matches_frozen_categories():
    help_text = load_codebook_category_help()
    assert tuple(help_text) == ANNOTATION_CATEGORIES
    assert help_text["irrelevant"] == "Mostly irrelevant information"


def test_human_review_requires_authorization():
    closed = dict(live_exe())
    closed["performance_drop_human_review_authorized"] = False
    with pytest.raises(PerformanceDropAuthorizationError):
        assert_performance_drop_human_review_allowed(closed)


def test_human_review_keeps_inference_and_longhealth_closed():
    exe = live_exe()
    allowed = assert_performance_drop_human_review_allowed(exe)
    assert allowed["open_longhealth"] is False
    assert allowed["load_model"] is False
    exe["load_model"] = True
    with pytest.raises(PerformanceDropProtocolError):
        assert_performance_drop_human_review_allowed(exe)
    with pytest.raises(PerformanceDropAuthorizationError):
        assert_model_load_blocked()
    with pytest.raises(PerformanceDropAuthorizationError):
        assert_inference_blocked()
    with pytest.raises(PerformanceDropAuthorizationError):
        assert_longhealth_and_tasks_blocked()


def test_synthetic_packet_has_44_cards_and_matching_csv(tmp_path: Path):
    packet = make_packet(tmp_path)
    session = open_review_session(packet, execution=live_exe(), execution_path=tmp_path / "exe.json")
    assert [c["card_id"] for c in session.cards] == list(EXPECTED_CARD_IDS)
    assert [r["card_id"] for r in session.rows] == list(EXPECTED_CARD_IDS)
    assert expected_csv_headers()[0] == "card_id"
    assert session.progress()["n_complete"] == 0


def test_autosave_backup_and_resume(tmp_path: Path):
    packet = make_packet(tmp_path)
    exe_path = tmp_path / "exe.json"
    session = ReviewSession(packet, execution=live_exe(), execution_path=exe_path)
    first = session.save_card("CARD-002", complete_payload("redundant"))
    assert first["ok"] is True
    backups = list((packet / "backups").glob("annotation_form.*.csv"))
    assert len(backups) == 1
    original = backups[0].read_text(encoding="utf-8")
    assert "CARD-001" in original
    session.save_ui_state({"last_card_id": "CARD-002"})
    resumed = ReviewSession(packet, execution=live_exe(), execution_path=exe_path)
    assert resumed.load_ui_state()["last_card_id"] == "CARD-002"
    assert resumed.rows[1]["primary_category"] == "redundant"
    assert resumed.progress()["n_complete"] == 1


def test_no_silent_partial_overwrite(tmp_path: Path):
    packet = make_packet(tmp_path)
    session = ReviewSession(packet, execution=live_exe(), execution_path=tmp_path / "exe.json")
    session.save_card("CARD-001", complete_payload())
    with pytest.raises(PerformanceDropProtocolError):
        session.save_card("CARD-099", complete_payload())
    assert session.rows[0]["primary_category"] == "irrelevant"


def test_primary_and_secondary_rules():
    row = {
        "card_id": "CARD-001",
        "primary_category": "irrelevant",
        "secondary_categories": "redundant",
        "uncertain": "false",
        "reviewer_notes": "",
    }
    for code in ANNOTATION_CATEGORIES:
        row[f"{code}_present_absent_uncertain_na"] = "absent"
    row["irrelevant_present_absent_uncertain_na"] = "uncertain"
    errors = card_validation_errors(row)
    assert any("primary category must be marked present" in e for e in errors)
    row["irrelevant_present_absent_uncertain_na"] = "present"
    row["redundant_present_absent_uncertain_na"] = "absent"
    errors = card_validation_errors(row)
    assert any("secondary category must be marked present" in e for e in errors)
    row["redundant_present_absent_uncertain_na"] = "present"
    assert card_validation_errors(row) == []


def test_allowed_status_and_progress(tmp_path: Path):
    packet = make_packet(tmp_path)
    session = ReviewSession(packet, execution=live_exe(), execution_path=tmp_path / "exe.json")
    with pytest.raises(PerformanceDropProtocolError):
        session.save_card("CARD-001", {**complete_payload(), "categories": {**complete_payload()["categories"], "irrelevant": "maybe"}})
    session.save_card("CARD-001", complete_payload("many_notes", ["distant_spread"]))
    assert session.progress()["n_complete"] == 1
    assert session.progress()["completed_ids"] == ["CARD-001"]


def test_validate_and_finish_confirmation(tmp_path: Path):
    packet = make_packet(tmp_path)
    exe_path = tmp_path / "exe.json"
    exe_path.write_text(json.dumps(live_exe()), encoding="utf-8")
    session = ReviewSession(packet, execution=live_exe(), execution_path=exe_path)
    report = session.validate_review()
    assert report["ok"] is False
    assert any(e.startswith("CARD-001:") for e in report["errors"])
    with pytest.raises(PerformanceDropProtocolError):
        session.finish(personal_review_confirmed=True, no_mapping_or_external_ai_confirmed=False)
    for cid in EXPECTED_CARD_IDS:
        session.save_card(cid, complete_payload("no_clear_explanation"))
    assert session.progress()["n_complete"] == 44
    with pytest.raises(PerformanceDropProtocolError):
        session.finish(personal_review_confirmed=True, no_mapping_or_external_ai_confirmed=False)
    out = session.finish(personal_review_confirmed=True, no_mapping_or_external_ai_confirmed=True)
    assert out["ok"] is True
    assert out["receipt"]["n_cards"] == 44
    assert out["receipt"]["interface_version"] == INTERFACE_VERSION
    assert out["receipt"]["ingestion_authorized"] is False
    assert "comparison_group" not in json.dumps(out["receipt"])
    closed = json.loads(exe_path.read_text(encoding="utf-8"))
    assert closed["performance_drop_protocol_status"] == HUMAN_REVIEW_COMPLETE_STATUS
    assert closed["performance_drop_human_review_authorized"] is False
    assert closed["annotation_ingestion_authorized"] is False


def test_server_binds_localhost_only(tmp_path: Path):
    packet = make_packet(tmp_path)
    session = ReviewSession(packet, execution=live_exe(), execution_path=tmp_path / "exe.json")
    with pytest.raises(PerformanceDropAuthorizationError):
        serve_review(session, host="0.0.0.0", port=0)
    httpd = serve_review(session, host="127.0.0.1", port=0)
    host, _port = httpd.server_address
    assert host == "127.0.0.1"
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        url = local_url(httpd)
        assert url.startswith("http://127.0.0.1:")
        boot = json.loads(urlopen(url + "api/bootstrap").read().decode())
        assert boot["card_ids"] == list(EXPECTED_CARD_IDS)
        assert "patient_" not in json.dumps(boot)
        card = json.loads(urlopen(url + "api/card/CARD-001").read().decode())
        assert card["card_id"] == "CARD-001"
        assert set(card["choices"]) == set("ABCDE")
        req = Request(url + "api/save", data=json.dumps({"card_id": "CARD-001", **complete_payload()}).encode(), headers={"Content-Type": "application/json"})
        saved = json.loads(urlopen(req).read().decode())
        assert saved["ok"] is True
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_session_never_opens_hidden_identity_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    packet = make_packet(tmp_path)
    forbidden = []

    real_open = Path.read_text

    def wrapped(self, *args, **kwargs):
        text = str(self)
        if "card_to_item" in text or "review_mapping" in text:
            forbidden.append(text)
            raise AssertionError("hidden identity file opened")
        return real_open(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", wrapped)
    session = ReviewSession(packet, execution=live_exe(), execution_path=tmp_path / "exe.json")
    session.save_card("CARD-001", complete_payload())
    session.validate_review()
    assert forbidden == []


def test_logs_and_errors_have_no_protected_fields(tmp_path: Path):
    packet = make_packet(tmp_path)
    session = ReviewSession(packet, execution=live_exe(), execution_path=tmp_path / "exe.json")
    report = session.validate_review()
    blob = " ".join(report["errors"])
    assert "gold" not in blob.lower()
    assert "patient_" not in blob
    assert "comparison_group" not in blob
    from cac.performance_drop_review_server import UI_HTML

    chrome = UI_HTML.lower()
    assert "patient_" not in chrome
    assert "comparison_group" not in chrome
    assert "gold_letter" not in chrome
    assert "googleapis" not in chrome
    assert "cdn.jsdelivr" not in chrome


def test_committed_interface_source_is_safe():
    files = [
        ROOT / "cac/performance_drop_review.py",
        ROOT / "cac/performance_drop_review_server.py",
        ROOT / "scripts/run_performance_drop_review.py",
        ROOT / "docs/planning/PERFORMANCE_DROP_HUMAN_REVIEW_INSTRUCTIONS.md",
    ]
    for path in files:
        raw = path.read_text(encoding="utf-8")
        assert "BEGIN DOCUMENTS" not in raw
        assert "The correct answer is" not in raw
        assert "card_to_item.json" not in raw
        assert "review_mapping_v1" not in raw
        assert "cdn." not in raw.lower()
        assert "googleapis" not in raw.lower()
