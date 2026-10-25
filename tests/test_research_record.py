"""Validators for the paper-preparation index. No model and no protected data."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FINDING = (
    "The useful amount of clinical context depends on the task and the model. "
    "Full question-linked discharge context improved accuracy for the 3B and 8B models on EHRNoteQA, "
    "especially for complex Level 2 questions, while the 1B model and the retrieval-based LongHealth setting "
    "did not show the same benefit."
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_index_states_the_narrow_finding_and_closed_inference():
    text = (ROOT / "docs" / "RESEARCH_INDEX.md").read_text(encoding="utf-8")
    assert FINDING in text
    assert "All model inference is closed." in text
    assert "No new dataset experiment is authorized." in text
    status = (ROOT / "docs" / "results" / "RESEARCH_QUESTION_STATUS.md").read_text(encoding="utf-8")
    assert "not demonstrated" in status
    assert "partially answered" in status
    assert "partially supported" in status
    assert "not completed" in status
    assert "unsupported in its original form" in status


def test_result_manifest_paths_hashes_and_numbers():
    manifest = _load(ROOT / "docs" / "results" / "RESULTS_MANIFEST.json")
    assert manifest["inference_closed"] is True
    assert manifest["new_dataset_experiment_authorized"] is False
    assert manifest["protected_paths_included"] is False
    blob = json.dumps(manifest)
    for token in ("physionet-protected", "/Users/", "raw_output", "patient_id", "BEGIN DOCUMENTS", "HF_TOKEN"):
        assert token not in blob
    seen = set()
    for study in manifest["studies"]:
        assert study["id"] not in seen
        seen.add(study["id"])
        for key in ("aggregate_path", "report_path", "protocol_path"):
            path = ROOT / study[key]
            assert path.is_file(), study[key]
            if path.suffix == ".json":
                _load(path)
        if study.get("protocol_sha256"):
            assert _sha256(ROOT / study["protocol_path"]) == study["protocol_sha256"]
        if study.get("protocol_sha256_matches_file") is False:
            recorded = study["protocol_sha256_recorded_before_closeout_annotation"]
            assert recorded != study["protocol_sha256"]
            assert study["hash_note"]
    assert "ehrnoteqa_stage_e2" in seen
    e2 = _load(ROOT / "docs/planning/ehrnoteqa_stage_e2_aggregates.json")
    numbers = _load(ROOT / "docs/results/NUMBER_SOURCES.json")
    by_id = {row["id"]: row for row in numbers["numbers"]}
    assert by_id["e2_3b_effect"]["value"] == e2["decision"]["models"]["llama32_3b"]["difference"]
    assert by_id["e2_8b_effect"]["holm_low"] == e2["decision"]["models"]["llama31_8b"]["holm_corrected_interval"]["low"]
    assert by_id["e2_1b_effect"]["ci_low"] < 0 < by_id["e2_1b_effect"]["ci_high"]
    stage_c = _load(ROOT / "docs/planning/stage_c_sanitized_aggregates.json")
    budgets = stage_c["analysis"]["accuracy_by_requested_budget"]
    assert by_id["stage_c_2048"]["value"] == budgets["2048"]["accuracy"] == 0.70625
    assert by_id["stage_c_8192"]["value"] == 0.675
    assert by_id["stage_c_maximum"]["value"] == budgets["16384"]["accuracy"]
    synthesis = _load(ROOT / "docs/planning/cross_dataset_synthesis_v1.json")
    assert by_id["policy_3b_correct"]["value"] == 589
    assert by_id["policy_8b_correct"]["value"] == 627
    assert synthesis["adaptive_policy"]["models"]["llama32_3b"]["level_policy"]["correct"] == 589
    protocol = _sha256(ROOT / "docs/protocols/EHRNOTEQA_CONTEXT_AMOUNT_PROTOCOL_v1.md")
    assert protocol.startswith("afddefb8")


def test_index_links_resolve():
    text = (ROOT / "docs" / "RESEARCH_INDEX.md").read_text(encoding="utf-8")
    paths = set(re.findall(r"`((?:docs|scripts)/[^`]+)`", text))
    assert paths
    for relative in paths:
        assert (ROOT / relative).exists(), relative


def test_preparation_package_exists():
    folder = ROOT / "docs" / "manuscript" / "preparation"
    for name in (
        "README.md",
        "EVIDENCE_TABLE.md",
        "FIGURE_DATA_MANIFEST.md",
        "TABLE_DATA_MANIFEST.md",
        "CITATION_GAPS.md",
        "UNRESOLVED_DECISIONS.md",
        "READINESS.md",
    ):
        assert (folder / name).is_file()
    claims = _load(ROOT / "docs/manuscript/claim_register.json")["claims"]
    assert {row["id"] for row in claims} >= {f"C{i:02d}" for i in range(1, 16)}
    assert all(row.get("paper_section") for row in claims)
