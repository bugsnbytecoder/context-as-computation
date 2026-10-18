"""Locks the generalization audit to the closed synthetic results and the HALO counts."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLANNING = ROOT / "docs" / "planning"
AUDIT = PLANNING / "generalization_audit_v1.json"
RESULTS = PLANNING / "synthetic_mechanism_results.json"

FORBIDDEN = (
    "BEGIN DOCUMENTS",
    "HF_TOKEN",
    "benchmark_v5",
    "discharge summary text",
    "correct_text",
)


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_halo_counts_keep_subjects_inside_one_dataset():
    audit = _load(AUDIT)
    halo = audit["halo"]
    assert halo["direct_model_count"] == 3
    assert halo["independent_dataset_count"] == 1
    assert halo["subject_group_count"] == 21
    assert halo["subjects_are_independent_datasets"] is False
    assert halo["halo_split_matches_official_medmcqa_split"] is False
    assert halo["scored_item_count_stated"] is False
    text = (PLANNING / "HALO_EVALUATION_RECONSTRUCTION.md").read_text(encoding="utf-8")
    assert "21 datasets" not in text.lower()
    assert "not as models HALO itself wrapped" in text or "reported baselines" in text


def test_synthetic_wording_matches_frozen_results():
    audit = _load(AUDIT)["synthetic_wording"]
    results = _load(RESULTS)
    contradiction = results["contrasts"]["composition"]["contradiction_vs_neutral"]
    staleness = results["contrasts"]["task_specific"]["staleness_vs_neutral"]
    assert results["signals"]["contradiction_vs_neutral"] == "supported"
    assert results["signals"]["staleness_vs_neutral"] == "supported"
    assert contradiction["llama32_3b"]["difference"] == audit["contradiction_vs_neutral"]["llama32_3b"]["difference"]
    assert contradiction["llama31_8b"]["interval"] == audit["contradiction_vs_neutral"]["llama31_8b"]["interval"]
    assert staleness["llama31_8b"]["interval"] == audit["staleness_vs_neutral"]["llama31_8b"]["interval"]
    holm = {
        row["comparison"]: row["p_holm"]
        for row in results["holm"]
        if row["comparison"] == "llama31_8b:staleness_vs_neutral"
    }
    assert holm["llama31_8b:staleness_vs_neutral"] == 0.0625
    assert round(0.015625 * audit["holm_multiplier_for_8b_staleness"], 6) == 0.0625
    assert audit["one_b_lack_of_harm_is_robustness"] is False
    assert audit["rule_preserved"] == "supported"


def test_no_selector_and_longhealth_is_used():
    audit = _load(AUDIT)
    assert audit["selector_status"]["effective_proposed_selector"] is False
    assert audit["longhealth_untouched_population_remains"] is False
    assert audit["inference_run"] is False
    assert audit["recommendation"]["primary"] == "EHRNoteQA"
    assert audit["recommendation"]["secondary"] == "PubMedQA"
    assert audit["recommendation"]["contradiction_labeled_in_any_reviewed_dataset"] is False
    matrix = (PLANNING / "DATASET_COMPATIBILITY_MATRIX.md").read_text(encoding="utf-8")
    for name in ("EHRNoteQA", "MedMCQA", "PubMedQA", "MedQA", "MedAlign", "emrQA", "RadQA"):
        assert name in matrix


def test_audit_files_exclude_protected_content():
    paths = [
        AUDIT,
        PLANNING / "HALO_EVALUATION_RECONSTRUCTION.md",
        PLANNING / "CURRENT_EVIDENCE_MATRIX.md",
        PLANNING / "SYNTHETIC_STATISTICS_WORDING_AUDIT.md",
        PLANNING / "PROPOSED_METHOD_STATUS.md",
        PLANNING / "DATASET_COMPATIBILITY_MATRIX.md",
        PLANNING / "GENERALIZATION_ROADMAP.md",
        PLANNING / "ACCESS_LICENSING_CHECKLIST.md",
        PLANNING / "zotero_generalization_audit_note.md",
    ]
    for path in paths:
        text = path.read_text(encoding="utf-8")
        for token in FORBIDDEN:
            assert token not in text
        assert "patient_id" not in text
