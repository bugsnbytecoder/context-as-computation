"""Tests for the frozen EHRNoteQA context-amount protocol. No model and no notes."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from cac.ehrnoteqa_context_protocol import (
    STATUS,
    AuthorizationError,
    ProtocolError,
    assign_split,
    chronological_order,
    collapse_equivalent,
    document_stream,
    interpret_pair,
    prefix_ids,
    primary_eligible,
    prompt_identity,
    public_split_summary,
    render_prompt,
    requested_streams,
    select_timing_subset,
    assert_inference_closed,
)
from cac.prompts import DOC_SEPARATOR

ROOT = Path(__file__).resolve().parents[1]
AUTH = ROOT / "configs" / "ehrnoteqa_context_amount_authorization_v1.json"
PUBLIC_SPLIT = ROOT / "docs" / "planning" / "ehrnoteqa_context_amount_split_v1.json"


def _population() -> list[dict]:
    plan = {"level1": {1: 264, 2: 265}, "level2": {1: 145, 2: 144, 3: 144}}
    rows = []
    number = 0
    for level, counts in plan.items():
        for note_count, count in counts.items():
            for _ in range(count):
                rows.append({"patient_id": f"yard-{number}", "category": level, "num_notes": note_count})
                number += 1
    return rows


def test_split_is_exact_balanced_and_label_blind():
    rows = _population()
    first = assign_split(rows)
    second = assign_split(rows)
    assert len(first["development"]) == 192
    assert len(first["confirmation"]) == 770
    assert first["overlap_patients"] == 0
    assert first["labels_used"] is False
    assert public_split_summary(first, mapping_sha256="abc")["development_membership_sha256"] == public_split_summary(
        second, mapping_sha256="abc"
    )["development_membership_sha256"]
    assert first["strata"]["level1|1"]["development"] == 52
    assert first["strata"]["level1|2"]["development"] == 53
    assert first["strata"]["level2|1"]["development"] == 29
    assert first["strata"]["level2|2"]["development"] == 29
    assert first["strata"]["level2|3"]["development"] == 29
    poisoned = [dict(row, answer="A") for row in rows]
    with pytest.raises(ProtocolError):
        assign_split(poisoned)


def test_real_split_aggregate_has_no_identifiers():
    if not PUBLIC_SPLIT.is_file():
        pytest.skip("real split aggregate is written by the local split script")
    summary = json.loads(PUBLIC_SPLIT.read_text(encoding="utf-8"))
    assert summary["n_development"] == 192
    assert summary["n_confirmation"] == 770
    assert summary["overlap_patients"] == 0
    assert summary["labels_used"] is False
    assert summary["text_used"] is False
    blob = json.dumps(summary)
    assert "patient_id" not in blob
    assert "internal_key" not in blob
    assert len(summary["mapping_sha256"]) == 64


def test_chronological_order_follows_note_sequence():
    ordered = chronological_order(
        [
            {"note_seq": 2, "charttime": "2180-02-01", "text": "later"},
            {"note_seq": 1, "charttime": "2180-01-01", "text": "earlier"},
        ]
    )
    assert [row["note_seq"] for row in ordered] == [1, 2]
    with pytest.raises(ProtocolError):
        chronological_order(
            [
                {"note_seq": 1, "charttime": "2180-03-01"},
                {"note_seq": 2, "charttime": "2180-01-01"},
            ]
        )


def test_prefixes_nest_and_equivalent_conditions_collapse():
    full = list(range(1500))
    streams = requested_streams(full, ("P_512", "P_1024", "P_2048", "P_4096", "P_full"))
    assert streams["P_512"] == full[:512]
    assert streams["P_full"] == full
    assert streams["P_2048"] == full
    collapsed = collapse_equivalent(streams)
    assert any(set(names) >= {"P_2048", "P_4096", "P_full"} for names in collapsed.values())
    assert prefix_ids(full, "P_512") != prefix_ids(full, "P_1024")
    joined = document_stream(["alpha", "beta"])
    assert DOC_SEPARATOR in joined
    assert primary_eligible(2048) is False
    assert primary_eligible(2049) is True


def test_prompt_identity_and_template_exclude_labels():
    choices = {letter: letter.lower() for letter in "ABCDE"}
    prompt = render_prompt(documents="yard note", question="Which yard color is listed?", choices=choices)
    assert "yard note" in prompt
    assert "gold" not in prompt.lower()
    first = prompt_identity(model_id="llama32_3b", requested="P_full", document_ids=[1, 2], question_sha256="abc")
    second = prompt_identity(model_id="llama32_3b", requested="P_full", document_ids=[1, 2], question_sha256="abc")
    assert first == second


def test_interpretation_rules_and_timing_fallback():
    assert interpret_pair(-0.06, -0.09, -0.03, -0.07, -0.10, -0.04) == "common_long_context_harm"
    assert interpret_pair(0.06, 0.02, 0.10, 0.08, 0.03, 0.12) == "common_long_context_benefit"
    assert interpret_pair(-0.08, -0.12, -0.04, 0.08, 0.03, 0.12) == "mixed_model_response"
    assert interpret_pair(-0.01, -0.04, 0.02, -0.02, -0.05, 0.01) == "neutral_or_inconclusive"
    rows = []
    strata = ("level1|1", "level1|2", "level2|1", "level2|2", "level2|3")
    for name in strata:
        for index in range(6):
            rows.append(
                {
                    "assignment": "development",
                    "stratum": name,
                    "internal_key": f"{name}-{index}",
                    "full_document_tokens": 600 + index * 400,
                }
            )
    chosen = select_timing_subset(rows)
    assert len(chosen) == 18
    assert len({row["stratum"] for row in chosen}) == 5


def test_protocol_manifest_matches_frozen_files():
    import hashlib

    manifest = json.loads((ROOT / "docs/planning/ehrnoteqa_context_amount_protocol_manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "ehrnoteqa_stage_e2_complete_execution_closed"
    for name, digest in manifest["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest


def test_authorization_file_refuses_execution():
    config = json.loads(AUTH.read_text(encoding="utf-8"))
    assert config["status"] in {
        STATUS,
        "ehrnoteqa_stage_e1_complete_execution_closed",
        "ehrnoteqa_stage_e2_complete_execution_closed",
    }
    assert config["stage_e1_authorized"] is False
    assert config["stage_e2_authorized"] is False
    assert_inference_closed(config)
    opened = dict(config)
    opened["model_inference_authorized"] = True
    with pytest.raises(AuthorizationError):
        assert_inference_closed(opened)
    import subprocess

    result = subprocess.run(
        [sys.executable, "scripts/ehrnoteqa_context_amount.py", "--execute"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "not authorized" in (result.stderr + result.stdout)
