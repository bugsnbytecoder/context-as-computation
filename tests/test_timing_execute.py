from __future__ import annotations

from cac.authorization import unlock_reserved_execution
from cac.checkpoints import CheckpointStore
from cac.chunking import chunk_patients
from cac.execute_reserved import select_reserved_context
from cac.offsets import WhitespaceOffsetTokenizer
from cac.reserved_load import load_reserved_dataset
from cac.reserved_reader import DummyReservedReader
from cac.timing_execute import MEASURED_REPEATS, WARMUPS, run_timing_conditions
from cac.timing_schedule import THREE_B_TIMED
from tests.test_reserved_runner import write_synthetic_world


class FakeClock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        self.t += 0.05
        return self.t


def test_timing_executor_makes_actual_calls(tmp_path):
    exep, *_ = write_synthetic_world(tmp_path)
    ctx = unlock_reserved_execution(exep, require_power=False, min_free_bytes=0, power_probe=lambda: True)
    bundle, raw = load_reserved_dataset(ctx)
    tok = WhitespaceOffsetTokenizer()
    chunks = chunk_patients(tok, bundle.patients, 256, 32)
    reader = DummyReservedReader()
    dest = tmp_path / "timing_run"
    dest.mkdir()
    store = CheckpointStore(dest)

    def select_fn(ctx_, cond, item, chs, tokenizer_):
        item = dict(item)
        item["_patient_texts"] = bundle.patients[item["patient_id"]]["texts"]
        item["_text_ids"] = bundle.patients[item["patient_id"]]["text_ids"]
        docs, ids, n, _ = select_reserved_context(ctx_, cond, item, chs, tokenizer_, [])
        return docs, ids, n

    clock = FakeClock()
    out = run_timing_conditions(
        ctx,
        dest=dest,
        store=store,
        bundle=bundle,
        chunks=chunks,
        reader=reader,
        tokenizer=tok,
        select_context=select_fn,
        clock=clock,
    )
    n_patients = len(bundle.patients)
    expected = WARMUPS * 2 + n_patients * 4 * MEASURED_REPEATS
    assert reader.generate_calls == expected
    assert out["schedule_only"] is False
    assert out["n_measured_records"] == n_patients * 4 * MEASURED_REPEATS
    assert out["energy_claimed"] is False
    assert set(out["balanced_3b_order_by_patient"]["synth_a"]) == set(THREE_B_TIMED)
    checksums = {(m["condition_id"], m["patient_id"]): m["context_checksum"] for m in out["measured"]}
    for m in out["measured"]:
        assert m["context_checksum"] == checksums[(m["condition_id"], m["patient_id"])]
        assert m["repeat_k"] >= 1
    # resume must not silently overwrite; skip completed
    before = reader.generate_calls
    out2 = run_timing_conditions(
        ctx,
        dest=dest,
        store=store,
        bundle=bundle,
        chunks=chunks,
        reader=reader,
        tokenizer=tok,
        select_context=select_fn,
        clock=clock,
    )
    assert reader.generate_calls == before
    path = dest / "timing_checkpoints" / THREE_B_TIMED[0] / "synth_a_r01" / "completed.json"
    path.unlink()
    run_timing_conditions(
        ctx,
        dest=dest,
        store=store,
        bundle=bundle,
        chunks=chunks,
        reader=reader,
        tokenizer=tok,
        select_context=select_fn,
        clock=clock,
    )
    assert reader.generate_calls == before + 1
    assert path.is_file()
    assert out2["question_index"] == 0
