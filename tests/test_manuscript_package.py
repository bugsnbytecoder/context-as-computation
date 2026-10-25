"""Checks for the internal manuscript package. No model and no dataset access."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANUSCRIPT = ROOT / "docs" / "manuscript"
PLANNING = ROOT / "docs" / "planning"

PROHIBITED = (
    "more context is always harmful",
    "universally optimal",
    "the selector improves",
    "small models match larger",
    "cause clinical failure",
    "generalize across datasets",
    "clinical validation was completed",
    "pubmedqa inference was performed",
    "ehrnoteqa was opened",
    "credentialed dataset has been opened",
)


def _text() -> str:
    parts = []
    for name in ("MANUSCRIPT.md", "manuscript.tex", "TABLES.md", "REPRODUCIBILITY.md"):
        parts.append((MANUSCRIPT / name).read_text(encoding="utf-8"))
    return "\n".join(parts).lower()


def test_numbers_match_sanitized_sources():
    stage_c = json.loads((PLANNING / "stage_c_sanitized_aggregates.json").read_text())
    quality = json.loads((PLANNING / "quality_aware_bm25_sanitized_aggregates.json").read_text())
    synthetic = json.loads((PLANNING / "synthetic_mechanism_results.json").read_text())
    pubmed = json.loads((PLANNING / "pubmedqa_closeout.json").read_text())
    drops = json.loads((PLANNING / "performance_drop_sanitized_aggregates.json").read_text())
    manifest = json.loads((MANUSCRIPT / "number_manifest.json").read_text())
    acc = stage_c["analysis"]["accuracy_by_requested_budget"]
    assert acc["0"]["accuracy"] == 0.05
    assert acc["4096"]["accuracy"] == 0.70625
    assert acc["8192"]["accuracy"] == 0.675
    assert acc["16384"]["mean_effective_document_tokens"] == 11346.5875
    assert manifest["stage_c_mean_effective_at_16384"] == 11346.5875
    assert manifest["stage_c_accuracy"]["4096"] == acc["4096"]["accuracy"]
    assert quality["primary_combined_minus_bm25_8192"]["estimate"] == -0.005
    assert manifest["quality_primary_estimate"] == -0.005
    flips = drops["secondary_nonzero_transitions"]["4096_8192"]["pooled_exploratory_descriptive"]["groups"]["outcome_counts"]
    assert flips["correct_to_incorrect"] == 17
    assert flips["incorrect_to_correct"] == 10
    assert synthetic["contrasts"]["composition"]["contradiction_vs_neutral"]["llama32_3b"]["difference"] == -0.2
    assert synthetic["contrasts"]["composition"]["contradiction_vs_neutral"]["llama31_8b"]["difference"] == -0.4833
    assert synthetic["contrasts"]["task_specific"]["staleness_vs_neutral"]["llama32_3b"]["difference"] == -0.8
    assert synthetic["contrasts"]["task_specific"]["staleness_vs_neutral"]["llama31_8b"]["difference"] == -0.35
    assert pubmed["tier_a_count"] == 66
    assert pubmed["tier_a_minimum"] == 250
    assert pubmed["inference_performed"] is False
    body = (MANUSCRIPT / "MANUSCRIPT.md").read_text(encoding="utf-8")
    for snippet in ("63.125%", "70.625%", "67.5%", "11,346.6", "−0.5", "48.3", "66 reliable"):
        assert snippet in body
    assert "11,346.5875" not in body
    tex = (MANUSCRIPT / "manuscript.tex").read_text(encoding="utf-8")
    assert "70.625" in tex
    assert "66 Tier A" in tex


def test_prohibited_claims_and_scope_labels():
    body = _text()
    for phrase in PROHIBITED:
        start = 0
        while True:
            index = body.find(phrase, start)
            if index < 0:
                break
            prefix = body[max(0, index - 48):index]
            assert any(token in prefix for token in ("not ", "no ", "never ")), phrase
            start = index + len(phrase)
    assert "fictional" in body
    assert "exploratory" in body
    assert "feasibility" in body
    assert "not been opened" in body or "not opened" in body
    assert "no model inference was performed" in body or "no pubmedqa inference was performed" in body


def test_latex_structure_without_a_compiler():
    tex = (MANUSCRIPT / "manuscript.tex").read_text(encoding="utf-8")
    labels = set(re.findall(r"\\label\{([^}]+)\}", tex))
    refs = set(re.findall(r"\\ref\{([^}]+)\}", tex))
    assert refs <= labels or refs == set()
    for match in re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", tex):
        assert (MANUSCRIPT / match).is_file()
    assert r"\bibliography{references}" in tex
    assert (MANUSCRIPT / "references.bib").is_file()
    bibliography = (MANUSCRIPT / "references.bib").read_text(encoding="utf-8")
    assert "Citation incomplete" not in bibliography
    for key in (
        "liu2024lost",
        "adams2025longhealth",
        "jin2019pubmedqa",
        "kweon2024ehrnoteqa",
        "llama2024herd",
        "robertson2009bm25",
    ):
        assert key in bibliography


def test_package_does_not_load_models_or_name_protected_files():
    script = (ROOT / "scripts" / "build_manuscript_figures.py").read_text(encoding="utf-8")
    assert "mlx_lm" not in script
    assert "safetensors" not in script
    assert "ori_pqal" not in script
    assert "test_ground_truth" not in script
    blob = _text()
    for token in ("HF_TOKEN", "BEGIN DOCUMENTS", "benchmark_v5"):
        assert token not in blob
