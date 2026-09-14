from __future__ import annotations

import json
from pathlib import Path

import pytest

from cac.authorization import AuthorizationError, load_execution_config
from cac.execute_reserved import DummyReservedReader, execute_reserved
from cac.protocol import ALLOWED_CONDITION_IDS
from cac.registry import list_runs
from cac.timing_schedule import ONE_P5B_TIMED, THREE_B_TIMED

ROOT = Path(__file__).resolve().parents[1]
LETTERS = "ABCDE"
OPTIONS = ["alpha", "beta", "gamma", "delta", "epsilon"]


def _q(no: int, text_id: str, doc_len: int, start: int, end: int) -> dict:
    correct = OPTIONS[no % 5]
    loc = {text_id: {"start": [start / doc_len], "end": [end / doc_len]}}
    return {
        "No": no,
        "question": f"SYNTHETIC nonclinical question {no} about a fake note.",
        "answer_a": "alpha",
        "answer_b": "beta",
        "answer_c": "gamma",
        "answer_d": "delta",
        "answer_e": "epsilon",
        "correct": correct,
        "answer_location": loc,
    }


def write_e2e_world(tmp: Path) -> Path:
    body = (
        "SYNTHETIC CLINICAL-LIKE NOTE. This is not a real patient. "
        "alpha marker appears in this fake paragraph. "
        + " ".join(f"token{i:03d}" for i in range(40))
    )
    start = body.find("alpha")
    end = start + len("alpha")
    data = {
        "synth_dev": {
            "texts": {"text_0": "SYNTHETIC development patient unused in reserved load."},
            "questions": [_q(0, "text_0", 10, 0, 1)],
        },
        "synth_r1": {
            "texts": {"text_0": body},
            "questions": [_q(n, "text_0", len(body), start, end) for n in range(10)],
        },
        "synth_r2": {
            "texts": {"text_0": body.replace("alpha", "alpha", 1) + " second fake patient."},
            "questions": [_q(n, "text_0", len(body) + len(" second fake patient."), start, end) for n in range(10)],
        },
    }
    ds = tmp / "e2e_benchmark.json"
    csvp = tmp / "e2e_spans.csv"
    splitp = tmp / "e2e_split.json"
    ds.write_text(json.dumps(data))
    lines = ["patient_id,text_id,question_id,text_start,text_end,answer_start,answer_end"]
    for pid in ("synth_r1", "synth_r2"):
        text = data[pid]["texts"]["text_0"]
        s = text.find("alpha")
        e = s + len("alpha")
        for n in range(10):
            lines.append(f"{pid},text_0,{n},0,{len(text)},{s},{e}")
    csvp.write_text("\n".join(lines) + "\n")
    splitp.write_text(
        json.dumps({"dev_patients": ["synth_dev"], "reserved_patients": ["synth_r1", "synth_r2"], "question_numbers": list(range(10))})
    )
    exe = load_execution_config()
    exe.update(
        {
            "reserved_evaluation_authorized": True,
            "execute_inference": True,
            "authorized_by": "pytest",
            "authorization_date": "2026-09-13T00:00:00",
            "allow_synthetic_payload": True,
            "dataset_path": str(ds),
            "annotation_csv": str(csvp),
            "split_manifest": str(splitp),
        }
    )
    exep = tmp / "e2e_execution.json"
    exep.write_text(json.dumps(exe, indent=2))
    return exep


def test_production_orchestration_synthetic_e2e(tmp_path):
    exep = write_e2e_world(tmp_path)
    dest = tmp_path / "e2e_run"
    events: list[dict] = []
    reader = DummyReservedReader()
    result = execute_reserved(
        exep, run_dir=dest, reader=reader, require_power=False, min_free_bytes=0, progress_sink=events.append
    )
    assert result["synthetic"] is True
    assert result["metrics"]["scientific_registry"] is False
    assert set(result["metrics"]["conditions"]) == ALLOWED_CONDITION_IDS
    assert len(result["metrics"]["conditions"]) == 7
    timing = result["metrics"]["timing"]
    assert timing["schedule_only"] is False
    assert timing["n_measured_records"] == 2 * 4 * 5
    assert {m["condition_id"] for m in timing["measured"]} == set(THREE_B_TIMED + (ONE_P5B_TIMED,))
    assert timing["energy_claimed"] is False
    assert (dest / "metrics.json").is_file()
    assert (dest / "checkpoints" / "qwen25_3b_bm25_2048" / "synth_r1_q00" / "completed.json").is_file()
    assert (dest / "timing_checkpoints" / THREE_B_TIMED[0] / "synth_r1_r01" / "completed.json").is_file()
    assert all("accuracy" not in e for e in events)
    assert result["metrics"]["agreement_subset_filters_predictions_not_contexts"] is True
    n_items = 20
    assert reader.generate_calls >= n_items * 7 + 2 * 4 * 5 + 6
    before_registry = {r["run_id"] for r in list_runs()}
    assert dest.name not in before_registry
    assert "stage1_task1_reserved_evaluation_v1_1" not in str(dest)

    completed = dest / "checkpoints" / "qwen25_1p5b_bm25_2048" / "synth_r2_q03" / "completed.json"
    completed.unlink()
    (dest / "status.json").write_text(json.dumps({"run_id": dest.name, "status": "running"}))
    blocked = json.loads(exep.read_text())
    blocked["execute_inference"] = False
    exep.write_text(json.dumps(blocked))
    with pytest.raises(AuthorizationError):
        execute_reserved(exep, run_dir=dest, reader=DummyReservedReader(), require_power=False, min_free_bytes=0)
    blocked["execute_inference"] = True
    exep.write_text(json.dumps(blocked))
    reader2 = DummyReservedReader()
    result2 = execute_reserved(exep, run_dir=dest, reader=reader2, require_power=False, min_free_bytes=0)
    assert completed.is_file()
    assert result2["metrics"]["fingerprint"] == result["metrics"]["fingerprint"]
    assert reader2.generate_calls == 1

    with pytest.raises(Exception, match="Completed"):
        execute_reserved(exep, run_dir=dest, reader=DummyReservedReader(), require_power=False, min_free_bytes=0)
