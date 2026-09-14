from __future__ import annotations

import json
from pathlib import Path

import pytest

from cac.authorization import (
    AuthorizationError,
    ReservedExecutionContext,
    load_execution_config,
    unlock_reserved_execution,
)
from cac.checkpoints import CheckpointError, CheckpointStore, checkpoint_identity, context_checksum
from cac.cli import main
from cac.execute_reserved import DummyReservedReader, execute_reserved, reserved_readiness
from cac.protocol import ALLOWED_CONDITION_IDS, load_protocol_config
from cac.reserved_load import load_reserved_dataset
from cac.reserved_report import analyze_reserved, progress_event
from cac.timing_schedule import THREE_B_TIMED, balanced_3b_timing_order, timing_manifest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def ban_production_payloads(monkeypatch):
    def banned(path: Path) -> bool:
        s = str(path)
        return "inspection/LongHealth" in s and path.name in {"benchmark_v5.json", "answer_locations.csv"}

    real_read_bytes = Path.read_bytes
    real_read_text = Path.read_text
    real_open = Path.open

    def read_bytes(self, *a, **k):
        if banned(self):
            raise AssertionError(f"opened production payload {self}")
        return real_read_bytes(self, *a, **k)

    def read_text(self, *a, **k):
        if banned(self):
            raise AssertionError(f"opened production payload {self}")
        return real_read_text(self, *a, **k)

    def open_path(self, *a, **k):
        if banned(self):
            raise AssertionError(f"opened production payload {self}")
        return real_open(self, *a, **k)

    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    monkeypatch.setattr(Path, "read_text", read_text)
    monkeypatch.setattr(Path, "open", open_path)


def _question(no: int, correct: str, loc: str) -> dict:
    return {
        "No": no,
        "question": f"synthetic question {no}",
        "answer_a": "alpha",
        "answer_b": "beta",
        "answer_c": "gamma",
        "answer_d": "delta",
        "answer_e": "epsilon",
        "correct": correct,
        "answer_location": {loc: "synthetic-span"},
    }


def write_synthetic_world(tmp: Path) -> tuple[Path, Path, Path, Path]:
    data = {
        "synth_a": {
            "texts": {"text_0": "alpha beta gamma marker one"},
            "questions": [_question(0, "alpha", "text_0"), _question(1, "beta", "text_0")],
        },
        "synth_b": {
            "texts": {"text_0": "zeta eta theta marker two"},
            "questions": [_question(0, "gamma", "text_0"), _question(1, "delta", "text_0")],
        },
    }
    ds = tmp / "synthetic_reserved.json"
    csvp = tmp / "synthetic_spans.csv"
    splitp = tmp / "synthetic_split.json"
    ds.write_text(json.dumps(data))
    lines = ["patient_id,text_id,question_id,text_start,text_end,answer_start,answer_end"]
    for pid, rec in data.items():
        text = rec["texts"]["text_0"]
        needle = "alpha" if pid == "synth_a" else "zeta"
        i = text.find(needle)
        for q in rec["questions"]:
            lines.append(f"{pid},text_0,{q['No']},0,{len(text)},{i},{i + len(needle)}")
    csvp.write_text("\n".join(lines) + "\n")
    splitp.write_text(
        json.dumps(
            {
                "dev_patients": ["synth_dev"],
                "reserved_patients": ["synth_a", "synth_b"],
                "question_numbers": [0, 1],
            }
        )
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
    exep = tmp / "execution.json"
    exep.write_text(json.dumps(exe, indent=2))
    return exep, ds, csvp, splitp


def test_cannot_forge_capability():
    with pytest.raises(AuthorizationError):
        ReservedExecutionContext(
            _seal=object(),
            execution={},
            protocol={},
            document_sha256="x",
            configuration_sha256="y",
            fingerprint="z",
            git_commit=None,
            dataset_path=Path("."),
            csv_path=Path("."),
            split_path=Path("."),
            synthetic=True,
        )


def test_hash_mismatch_blocks(tmp_path):
    exep, *_ = write_synthetic_world(tmp_path)
    raw = json.loads(exep.read_text())
    raw["amended_protocol_document_sha256"] = "0" * 64
    exep.write_text(json.dumps(raw))
    with pytest.raises(AuthorizationError, match="hash"):
        unlock_reserved_execution(exep, require_power=False, min_free_bytes=0)


def test_missing_identity_blocks(tmp_path):
    exep, *_ = write_synthetic_world(tmp_path)
    raw = json.loads(exep.read_text())
    raw["authorized_by"] = None
    exep.write_text(json.dumps(raw))
    with pytest.raises(AuthorizationError, match="identity"):
        unlock_reserved_execution(exep, require_power=False, min_free_bytes=0)


def test_execute_inference_false_blocks(tmp_path):
    exep, *_ = write_synthetic_world(tmp_path)
    raw = json.loads(exep.read_text())
    raw["execute_inference"] = False
    exep.write_text(json.dumps(raw))
    with pytest.raises(AuthorizationError, match="execute_inference"):
        unlock_reserved_execution(exep, require_power=False, min_free_bytes=0)


def test_invalid_model_blocks(tmp_path):
    exep, *_ = write_synthetic_world(tmp_path)
    raw = json.loads(exep.read_text())
    raw["model_revisions"]["qwen25_3b"] = "deadbeef"
    exep.write_text(json.dumps(raw))
    with pytest.raises(AuthorizationError, match="model"):
        unlock_reserved_execution(exep, require_power=False, min_free_bytes=0)


def test_invalid_selector_matrix_blocks(tmp_path):
    exep, *_ = write_synthetic_world(tmp_path)
    raw = json.loads(exep.read_text())
    raw["condition_ids"] = ["not_a_condition"]
    exep.write_text(json.dumps(raw))
    with pytest.raises(AuthorizationError, match="condition"):
        unlock_reserved_execution(exep, require_power=False, min_free_bytes=0)


def test_synthetic_authorized_opens_only_fixture(tmp_path):
    exep, ds, csvp, _ = write_synthetic_world(tmp_path)
    opened: list[str] = []

    def opener(path: Path) -> bytes:
        opened.append(Path(path).name)
        return Path(path).read_bytes()

    ctx = unlock_reserved_execution(exep, require_power=False, min_free_bytes=0, power_probe=lambda: True)
    bundle, raw_csv = load_reserved_dataset(ctx, opener=opener)
    assert set(opened) == {ds.name, csvp.name}
    assert set(bundle.patients) == {"synth_a", "synth_b"}
    assert all(i["question_no"] in {0, 1} for i in bundle.items)
    assert "synth_dev" not in bundle.patients


def test_reserved_rejects_dev_and_task3(tmp_path):
    exep, ds, csvp, splitp = write_synthetic_world(tmp_path)
    data = json.loads(ds.read_text())
    data["synth_a"]["questions"].append(_question(10, "alpha", "text_0"))
    ds.write_text(json.dumps(data))
    ctx = unlock_reserved_execution(exep, require_power=False, min_free_bytes=0, power_probe=lambda: True)
    bundle, _ = load_reserved_dataset(ctx)
    assert all(i["question_no"] in {0, 1} for i in bundle.items)
    assert all(i["question_no"] != 10 for i in bundle.items)
    data["synth_a"]["questions"] = [q for q in data["synth_a"]["questions"] if int(q["No"]) != 0]
    ds.write_text(json.dumps(data))
    ctx = unlock_reserved_execution(exep, require_power=False, min_free_bytes=0, power_probe=lambda: True)
    with pytest.raises(AuthorizationError, match="missing frozen question"):
        load_reserved_dataset(ctx)


def test_checkpoints_atomic_and_conflict(tmp_path):
    store = CheckpointStore(tmp_path)
    ident = checkpoint_identity(
        protocol_version="1.1",
        document_sha256="a" * 64,
        configuration_sha256="b" * 64,
        execution_commit="c",
        dataset_revision="d",
        condition_id="qwen25_3b_bm25_2048",
        model_repository="repo",
        model_revision="rev",
        patient_id="synth_a",
        question_index=0,
        prompt_version="oracle_gate1_fixed_v1",
        selector_version="bm25_2048",
        context_checksum=context_checksum("ctx"),
        attempt_number=1,
    )
    rec = {"item_id": "synth_a_q00", "correct": True, "patient_id": "synth_a"}
    store.write_attempt(ident, rec)
    store.finalize_completed(ident, rec)
    store.finalize_completed(ident, rec)
    ident2 = dict(ident)
    ident2["context_checksum"] = context_checksum("other")
    ident2["attempt_number"] = 1
    with pytest.raises(CheckpointError):
        store.should_skip(ident2)
    ident3 = dict(ident)
    ident3["execution_commit"] = "later-operator-commit"
    assert store.should_skip(ident3) is True
    with pytest.raises(CheckpointError):
        store.finalize_completed(ident2, {"item_id": "synth_a_q00", "correct": False, "patient_id": "synth_a"})


def test_execute_reserved_synthetic_resume(tmp_path):
    exep, *_ = write_synthetic_world(tmp_path)
    dest = tmp_path / "run_synth"
    events: list[dict] = []
    result = execute_reserved(exep, run_dir=dest, reader=DummyReservedReader(), require_power=False, min_free_bytes=0, progress_sink=events.append)
    assert result["synthetic"] is True
    assert set(result["metrics"]["conditions"]) == ALLOWED_CONDITION_IDS
    assert all("accuracy" not in e for e in events)
    one = dest / "checkpoints" / "qwen25_3b_bm25_2048" / "synth_a_q00" / "completed.json"
    assert one.is_file()
    one.unlink()
    (dest / "status.json").write_text(json.dumps({"run_id": dest.name, "status": "running"}))
    result2 = execute_reserved(exep, run_dir=dest, reader=DummyReservedReader(), require_power=False, min_free_bytes=0)
    assert one.is_file()
    assert result2["metrics"]["fingerprint"] == result["metrics"]["fingerprint"]
    with pytest.raises(Exception, match="Completed"):
        execute_reserved(exep, run_dir=dest, reader=DummyReservedReader(), require_power=False, min_free_bytes=0)


def test_fingerprint_conflict(tmp_path):
    exep, *_ = write_synthetic_world(tmp_path)
    dest = tmp_path / "run_fp"
    execute_reserved(exep, run_dir=dest, reader=DummyReservedReader(), require_power=False, min_free_bytes=0)
    (dest / "status.json").write_text(json.dumps({"status": "running"}))
    (dest / "execution_fingerprint.txt").write_text("0" * 64 + "\n")
    with pytest.raises(Exception, match="fingerprint"):
        execute_reserved(exep, run_dir=dest, reader=DummyReservedReader(), require_power=False, min_free_bytes=0)


def test_analyze_reserved_and_timing():
    proto = load_protocol_config()
    rows = []
    for i, pid in enumerate(["p1", "p2", "p3", "p4"]):
        for q in range(2):
            rows.append(
                {
                    "item_id": f"{pid}_q{q:02d}",
                    "patient_id": pid,
                    "correct": bool((i + q) % 2),
                    "validity": "valid",
                    "gold_document_included": True,
                    "csv_exact": True,
                    "json_exact": True,
                    "csv_json_agree": True,
                    "document_tokens": 100,
                }
            )
    by = {c["id"]: list(rows) for c in proto["conditions"]}
    by["qwen25_3b_bm25_neighbor_1_2048"][0]["oom"] = True
    by["qwen25_3b_bm25_neighbor_1_2048"][0]["correct"] = False
    out = analyze_reserved(by, long_tokens_by_item={r["item_id"]: 800 for r in rows})
    assert out["primary"]["engineering_threshold_not_clinical"] is True
    assert out["secondary"]
    assert all("p_holm" in s for s in out["secondary"])
    sched = timing_manifest(["patient_01", "patient_03", "patient_05"], seed=20260912)
    assert sched["warmups_excluded"] == 3
    assert sched["measured_repeats"] == 5
    orders = balanced_3b_timing_order(["patient_01", "patient_03", "patient_05"])
    assert set(orders["patient_01"]) == set(THREE_B_TIMED)


def test_progress_forbids_accuracy():
    ev = progress_event(condition="c", completed=1, total=2, technical_errors=0, elapsed_s=1.0, remaining_s=1.0)
    assert "accuracy" not in ev


def test_readiness_unauthorized(tmp_path):
    exe = load_execution_config()
    exe["reserved_evaluation_authorized"] = False
    exe["execute_inference"] = False
    p = tmp_path / "unauth.json"
    p.write_text(json.dumps(exe))
    report = reserved_readiness(p)
    assert report["status"] == "ready_but_unauthorized"
    assert report["dataset_opened"] is False
    assert report["execution_blocked"] is True
    assert report["reserved_evaluation_authorized"] is False
    assert report["production_execution_complete"] is True
    assert report["real_reader_available"] is True
    assert report["canonical_span_oracle_available"] is True
    assert report["timing_execution_available"] is True
    assert report["dataset_open_state"] == "closed"


def test_cli_help_and_dry_run(tmp_path):
    with pytest.raises(SystemExit) as ei:
        main(["--help"])
    assert ei.value.code == 0
    exe = load_execution_config()
    exe["reserved_evaluation_authorized"] = False
    exe["execute_inference"] = False
    unauth = tmp_path / "unauth.json"
    unauth.write_text(json.dumps(exe))
    assert main(["reserved-readiness", "--execution-config", str(unauth)]) == 0
    assert main(["execute-reserved", "--dry-run", "--execution-config", str(unauth)]) == 0
    dest = tmp_path / "must_not_exist_reserved"
    assert main(["execute-reserved", "--execution-config", str(unauth), "--run-dir", str(dest)]) == 2
    assert not dest.exists()
    canonical = ROOT / "artifacts" / "runs" / "stage1_task1_reserved_evaluation_v1_1"
    if canonical.exists():
        status = json.loads((canonical / "status.json").read_text())
        assert status.get("run_id") == "stage1_task1_reserved_evaluation_v1_1"


def test_malformed_authorization_temp(tmp_path):
    exep, *_ = write_synthetic_world(tmp_path)
    raw = json.loads(exep.read_text())
    raw["reserved_evaluation_authorized"] = "true"
    exep.write_text(json.dumps(raw))
    with pytest.raises(AuthorizationError):
        unlock_reserved_execution(exep, require_power=False, min_free_bytes=0)


def test_frozen_reader_rejects_unsealed():
    from cac.reserved_reader import FrozenMLXReader

    with pytest.raises(Exception):
        FrozenMLXReader(object())  # type: ignore[arg-type]

