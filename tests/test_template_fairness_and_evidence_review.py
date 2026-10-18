import json
import threading
from http.client import HTTPConnection
from pathlib import Path

import pytest

from cac.evidence_sufficiency import (
    annotation_complete,
    assign_strata,
    build_cards,
    empty_annotation,
    expand_to_sentence,
    loopback_only,
    select_review_items,
    validate_span,
)
from cac.evidence_sufficiency_server import ReviewStore, UI_HTML, make_handler
from cac.template_fairness import FROZEN_DATE_STRING, canonical_hash, canonical_message, decide, render_native
from http.server import ThreadingHTTPServer


def _rows():
    rows = []
    for patient in range(20):
        for question in range(4):
            rows.append(
                {
                    "patient_id": f"p{patient:02d}",
                    "question_no": question,
                    "record_length_chars": 1000 + patient * 50,
                    "n_supporting_documents": 1 if question % 2 == 0 else 3,
                    "evidence_mass_chars": 20 + question * 15 + patient,
                    "relative_evidence_position": (question + 1) / 5,
                }
            )
    return rows


def test_sampling_is_deterministic_and_balanced():
    first = select_review_items(_rows())
    second = select_review_items(_rows())
    assert [(item["patient_id"], item["question_no"]) for item in first["selected"]] == [
        (item["patient_id"], item["question_no"]) for item in second["selected"]
    ]
    assert len(first["selected"]) == 50
    assert len({(item["patient_id"], item["question_no"]) for item in first["selected"]}) == 50
    patients = {item["patient_id"] for item in first["selected"]}
    assert len(patients) == 20
    counts = {}
    for item in first["selected"]:
        counts[item["patient_id"]] = counts.get(item["patient_id"], 0) + 1
    assert min(counts.values()) >= 2
    assert [card["card_id"] for card in first["cards"]] == [f"C{i:02d}" for i in range(1, 51)]


def test_outcome_fields_are_rejected():
    rows = _rows()
    rows[0]["accuracy"] = 1
    with pytest.raises(ValueError):
        assign_strata(rows)


def test_span_padding_marks_the_exact_sentence():
    text = "Alpha ends. Beta target words. Gamma ends."
    start = text.index("Beta")
    end = start + len("Beta target words")
    padded = expand_to_sentence(text, start, end)
    assert padded["exact"] == "Beta target words"
    assert padded["prefix"] == ""
    assert "Gamma" in padded["suffix"] or padded["suffix"].startswith(".")
    assert validate_span(-1, 3, 10) == ["negative_offset"]
    assert validate_span(0, 0, 10) == ["empty_span"]


def test_mapping_stays_out_of_the_card():
    dataset = {
        "p1": {
            "texts": {"n1": "The library clock is blue. Extra ending."},
            "questions": [
                {
                    "No": 0,
                    "question": "What color is the clock?",
                    "answer_a": "blue",
                    "answer_b": "red",
                    "answer_c": "green",
                    "answer_d": "yellow",
                    "answer_e": "white",
                    "correct": "blue",
                    "answer_location": {"n1": {"start": [0], "end": [1]}},
                }
            ],
        }
    }
    csv_rows = [
        {
            "patient_id": "p1",
            "question_id": "0",
            "text_id": "n1",
            "answer_start": "0",
            "answer_end": "26",
            "text_start": "0",
            "text_end": "40",
        }
    ]
    selection = {"cards": [{"card_id": "C01", "patient_id": "p1", "question_no": 0}]}
    cards, mapping = build_cards(dataset, csv_rows, selection)
    assert "patient_id" not in cards[0]
    assert mapping[0]["patient_id"] == "p1"
    assert cards[0]["blocks"][0]["exact"] == "The library clock is blue."


def test_review_server_saves_resumes_and_exports(tmp_path):
    cards = [
        {
            "card_id": "C01",
            "question": "How many books?",
            "choices": {"A": "one", "B": "two", "C": "three", "D": "four", "E": "five"},
            "gold_letter": "A",
            "gold_text": "one",
            "source_document_count": 1,
            "blocks": [{"structurally_incomplete": False, "issues": [], "prefix": "", "exact": "one book", "suffix": "", "added_characters": 0}],
            "structurally_incomplete": False,
            "issues": [],
        },
        {
            "card_id": "C02",
            "question": "Which tool?",
            "choices": {"A": "hammer", "B": "saw", "C": "file", "D": "plane", "E": "awl"},
            "gold_letter": "A",
            "gold_text": "hammer",
            "source_document_count": 1,
            "blocks": [{"structurally_incomplete": False, "issues": [], "prefix": "", "exact": "a hammer", "suffix": "", "added_characters": 0}],
            "structurally_incomplete": False,
            "issues": [],
        },
    ]
    (tmp_path / "cards.json").write_text(json.dumps(cards), encoding="utf-8")
    store = ReviewStore(tmp_path)
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(store))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]
    connection = HTTPConnection("127.0.0.1", port)
    connection.request("GET", "/")
    page = connection.getresponse().read().decode("utf-8")
    assert "Evidence review" in page
    assert "http://" not in UI_HTML and "cdn" not in UI_HTML
    connection = HTTPConnection("127.0.0.1", port)
    connection.request("GET", "/api/boot")
    boot = json.loads(connection.getresponse().read().decode("utf-8"))
    assert boot["resume_index"] == 0
    row = empty_annotation("C01")
    row.update(
        {
            "candidate_evidence_sufficient": "yes",
            "gold_answer_supported": "yes",
            "evidence_complete": "yes",
            "requires_outside_clinical_knowledge": "no",
            "requires_temporal_ordering": "no",
            "contains_competing_or_conflicting_information": "no",
            "span_boundary_quality": "exact",
            "supporting_evidence_concentrated_or_distributed": "concentrated",
            "review_confidence": "high",
        }
    )
    connection = HTTPConnection("127.0.0.1", port)
    raw = json.dumps(row).encode("utf-8")
    connection.request("POST", "/api/save", body=raw, headers={"Content-Length": str(len(raw))})
    saved = json.loads(connection.getresponse().read().decode("utf-8"))
    assert saved["complete"] is True
    assert annotation_complete(json.loads((tmp_path / "annotations.json").read_text())["C01"])
    reloaded = ReviewStore(tmp_path)
    assert reloaded.resume_index() == 1
    connection = HTTPConnection("127.0.0.1", port)
    connection.request("POST", "/api/export", body=b"{}", headers={"Content-Length": "2"})
    assert json.loads(connection.getresponse().read().decode("utf-8"))["exported"] is True
    assert (tmp_path / "annotations_export.csv").is_file()
    server.shutdown()


def test_ai_annotation_schema_and_public_aggregate():
    from cac.evidence_sufficiency import assert_public_safe, compare_passes, validate_ai_labels

    def sample(card_id, value="yes"):
        return {
            "card_id": card_id,
            "candidate_evidence_sufficient": value,
            "gold_answer_supported": "yes",
            "evidence_complete": "complete",
            "requires_outside_clinical_knowledge": "no",
            "requires_temporal_ordering": "no",
            "contains_competing_or_conflicting_information": "no",
            "span_boundary_quality": "good",
            "evidence_structure": "concentrated",
            "confidence": "high",
        }

    first = {f"C{i:02d}": sample(f"C{i:02d}") for i in range(1, 51)}
    second = {key: dict(value) for key, value in first.items()}
    second["C01"]["candidate_evidence_sufficient"] = "uncertain"
    validate_ai_labels(first)
    report = compare_passes(first, second)
    assert report["disagreed_fields"] == 1
    bad = dict(first["C01"])
    bad["span_boundary_quality"] = "exact"
    with pytest.raises(ValueError):
        validate_ai_labels({"C01": bad, **{key: value for key, value in first.items() if key != "C01"}})
    payload = json.loads(Path("docs/planning/evidence_sufficiency_ai_annotation_aggregates.json").read_text(encoding="utf-8"))
    assert_public_safe(payload)
    assert payload["n_cards"] == 50
    assert payload["oracle_decision"] == "FAIL"
    assert payload["sufficiency"]["sufficient"] == 25


def test_public_selection_record_has_no_protected_fields():
    from cac.evidence_sufficiency import assert_public_safe

    payload = json.loads(Path("docs/planning/evidence_sufficiency_selection_public.json").read_text(encoding="utf-8"))
    assert_public_safe(payload)
    assert payload["coverage"]["n_items"] == 50
    assert payload["coverage"]["n_patients"] == 20
    ignored = Path("artifacts/oracle_evidence_review/cards.json")
    assert ignored.exists()
    import subprocess

    assert subprocess.call(["git", "check-ignore", "-q", str(ignored)]) == 0


def test_loopback_guard():
    with pytest.raises(ValueError):
        loopback_only("0.0.0.0")


def test_native_template_freeze_on_local_models():
    transformers = pytest.importorskip("transformers")
    root = Path("artifacts/models")
    paths = {
        "llama32_1b": root / "meta-llama-Llama-3.2-1B-Instruct-mlx-4bit",
        "llama32_3b": root / "meta-llama-Llama-3.2-3B-Instruct-mlx-4bit",
        "llama31_8b": root / "meta-llama-Llama-3.1-8B-Instruct-mlx-4bit",
    }
    if not all(path.exists() for path in paths.values()):
        pytest.skip("local models are absent")
    message = canonical_message(
        document="The town garden keeps red marbles beside the library books.",
        question="In the town garden, what color are the marbles kept beside the library books?",
        choices={"A": "red", "B": "green", "C": "blue", "D": "yellow", "E": "white"},
    )
    from cac.template_fairness import audit_local_models

    report = audit_local_models(paths, message)
    assert report["decision"] == "native_template_fairness_frozen"
    assert report["frozen_date_string"] == FROZEN_DATE_STRING
    assert report["document_token_ids_equal"] is True
    overheads = {name: row["overhead_tokens"] for name, row in report["models"].items()}
    assert len(overheads) == 3
    renders = {row["rendered_prompt_sha256"] for row in report["models"].values()}
    assert len(renders) == 1
    assert canonical_hash(message) == report["canonical_sha256"]
    tokenizers = [transformers.AutoTokenizer.from_pretrained(paths["llama32_1b"], local_files_only=True)]
    raw = tokenizers[0].apply_chat_template(
        [{"role": "system", "content": message["system_instruction"]}, {"role": "user", "content": "x"}],
        tokenize=False,
        add_generation_prompt=True,
    )
    frozen = render_native(tokenizers[0], message)
    assert "28 Sep 2026" not in frozen
    assert "Today Date: 26 Jul 2024" in frozen
    assert "ipython" not in frozen
    audits = {"only": {"tool_text_injected": True, "environment_injected": False, "changing_date_injected": False, "model_name_injected": False, "dataset_name_injected": False, "document_once": True, "question_once": True, "choices_once": True, "generation_marker_present": True, "document_token_ids_unchanged": True, "frozen_today_date_count": 1, "cutting_knowledge_date_count": 1, "template_sha256": "a", "rendered_prompt_sha256": "b"}}
    assert decide(audits, {"only": [1]}) == "native_template_fairness_failed"
    assert "Cutting Knowledge" in raw or "Today Date" in raw
