from __future__ import annotations

import pytest

from cac.reserved_reader import FROZEN_READERS, FrozenMLXReader


def mlx_available() -> bool:
    try:
        import mlx.core  # noqa: F401
        from mlx_lm import load  # noqa: F401
    except Exception:
        return False
    return True


SKY = {
    "item_id": "smoke_sky_q00",
    "patient_id": "smoke",
    "question_no": 0,
    "question": "On a clear day, what color is the sky typically described as?",
    "answer_a": "blue",
    "answer_b": "green",
    "answer_c": "purple",
    "answer_d": "orange",
    "answer_e": "black",
    "correct_text": "blue",
    "evidence_text_ids": [],
}


@pytest.mark.skipif(not mlx_available(), reason="MLX not installed in this interpreter")
def test_frozen_revisions_and_sky_smoke():
    from cac.mlx_infer import generate_one, load_mlx

    docs = "The sky is blue."
    for name, spec in FROZEN_READERS.items():
        model, tok = load_mlx(spec["repository"], spec["revision"])
        raw = generate_one(model, tok, SKY, documents=docs, max_tokens=64)
        assert raw.get("technical_error") is None
        assert raw.get("raw_output")
        assert "end_to_end_latency_s" in raw
        del model
    assert FrozenMLXReader.backend_id == "mlx_local"
    assert FROZEN_READERS["qwen25_3b"]["revision"] == "4f83f8f146fdf28b512a06562b671d7af4fab457"
    assert FROZEN_READERS["qwen25_1p5b"]["revision"] == "8b403126fc14f14cfc99bb4cfa72ecbc129ea677"
