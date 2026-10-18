"""Validators for the requirements audit and dataset-feasibility matrices."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLANNING = ROOT / "docs" / "planning"
REQUIREMENTS = PLANNING / "requirements_evidence_matrix.json"
CANDIDATES = PLANNING / "dataset_candidate_matrix.json"

ALLOWED = {
    "completed",
    "partially_completed",
    "not_completed",
    "blocked",
    "not_applicable_with_reason",
    "contradicted_by_results",
}
CANDIDATE_LABELS = {"viable", "conditionally_viable", "not_viable"}
REQUIRED_FIELDS = {
    "id",
    "requirement",
    "authoritative_source",
    "repository_evidence",
    "status",
    "limitation",
    "recommended_action",
}
CANDIDATE_FIELDS = {
    "id",
    "dataset",
    "task",
    "peer_review_status",
    "title",
    "authors",
    "year",
    "venue",
    "identifier",
    "official_url",
    "license",
    "access",
    "recommendation",
}
FORBIDDEN = (
    "BEGIN DOCUMENTS",
    "HF_TOKEN",
    "answer_a",
    "correct_text",
    "benchmark_v5",
)


def _load(path: Path) -> dict:
    return json.loads(path.read_text())


def test_requirements_matrix_is_complete():
    payload = _load(REQUIREMENTS)
    rows = payload["requirements"]
    assert payload["central_hypothesis_status"] == "not_supported"
    assert payload["new_inference_authorized"] is False
    assert [row["id"] for row in rows] == [f"R{i:02d}" for i in range(1, 36)]
    assert set(payload["allowed_status_labels"]) == ALLOWED
    for row in rows:
        assert REQUIRED_FIELDS <= set(row)
        assert row["status"] in ALLOWED
        assert row["requirement"].strip()
        assert row["repository_evidence"].strip()
    assert payload["research_questions"]["RQ2"] == "contradicted_by_results"
    assert payload["research_questions"]["RQ4"] == "not_completed"
    assert payload["decision_gates"]["gate_5_proposed_selector"] == "contradicted_by_results"
    assert payload["decision_gates"]["gate_8_submission_readiness"] == "not_completed"


def test_dataset_matrix_has_required_fields_and_labels():
    payload = _load(CANDIDATES)
    assert payload["patient_records_downloaded"] is False
    assert payload["dua_accepted"] is False
    assert payload["recommended_candidate_id"] == "ehrnoteqa"
    rows = payload["candidates"]
    assert 3 <= len(rows) <= 8
    labels = {row["recommendation"] for row in rows}
    assert labels <= CANDIDATE_LABELS
    assert "conditionally_viable" in labels
    for row in rows:
        assert CANDIDATE_FIELDS <= set(row)
        assert row["official_url"].startswith("https://")
        assert row["peer_review_status"] in {"peer_reviewed", "preprint"}


def test_audit_documents_do_not_carry_protected_markers():
    paths = [
        REQUIREMENTS,
        CANDIDATES,
        PLANNING / "PROJECT_REQUIREMENTS_AND_EVIDENCE_AUDIT.md",
        PLANNING / "EXTERNAL_VALIDATION_DATASET_FEASIBILITY.md",
        PLANNING / "DATASET_DECISION_LOG.md",
        PLANNING / "OPEN_QUESTIONS.md",
        PLANNING / "zotero_requirements_evidence_audit_note.md",
        PLANNING / "zotero_external_dataset_feasibility_note.md",
    ]
    for path in paths:
        text = path.read_text()
        for marker in FORBIDDEN:
            assert marker not in text, path.name
