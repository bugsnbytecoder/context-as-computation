from __future__ import annotations

import json
from pathlib import Path

from cac.quality_aware_run import expected_hashes
from cac.quality_rerank import LAMBDAS

ROOT = Path(__file__).resolve().parents[1]


def test_protocol_rules_and_hashes_match():
    cfg = json.loads((ROOT / "configs/quality_aware_bm25_protocol_v1.json").read_text())
    assert cfg["protocol_version"] == "1.0"
    assert cfg["lambda_grid"] == [0.1, 0.2, 0.3, 0.4, 0.5]
    assert tuple(LAMBDAS) == (0.10, 0.20, 0.30, 0.40, 0.50)
    assert cfg["reader"]["revision"] == "0cb88a4f764b7a12671c53f0838cd831a0843b95"
    assert cfg["statistics"]["bootstrap_seed"] == 20260922
    assert cfg["tasks_2_3_authorized"] is False
    assert cfg["population"]["heldout_question_indices"] == list(range(10, 20))
    exe = json.loads((ROOT / "configs/quality_aware_bm25_execution.json").read_text())
    assert exe["tasks_2_3_authorized"] is False
    assert exe["open_task2"] is False and exe["open_task3"] is False
    pinned = json.loads((ROOT / "configs/quality_aware_bm25_hash_manifest.json").read_text())
    assert pinned == expected_hashes()
