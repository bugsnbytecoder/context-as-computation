from __future__ import annotations

import pytest

from cac.model_policy import ModelPolicyError
from cac.reserved_reader import FROZEN_READERS, FrozenMLXReader


def mlx_available() -> bool:
    try:
        import mlx.core  # noqa: F401
        from mlx_lm import load  # noqa: F401
    except Exception:
        return False
    return True


def test_historical_frozen_revisions_are_recorded():
    assert FrozenMLXReader.backend_id == "mlx_local"
    assert FROZEN_READERS["qwen25_3b"]["revision"] == "4f83f8f146fdf28b512a06562b671d7af4fab457"
    assert FROZEN_READERS["qwen25_1p5b"]["revision"] == "8b403126fc14f14cfc99bb4cfa72ecbc129ea677"
    assert FROZEN_READERS["qwen25_3b"]["repository"] == "mlx-community/Qwen2.5-3B-Instruct-4bit"


@pytest.mark.skipif(not mlx_available(), reason="MLX not installed in this interpreter")
def test_qwen_mlx_load_is_policy_blocked():
    from cac.mlx_infer import load_mlx

    with pytest.raises(ModelPolicyError):
        load_mlx(FROZEN_READERS["qwen25_3b"]["repository"], FROZEN_READERS["qwen25_3b"]["revision"])
