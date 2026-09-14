from __future__ import annotations

from cac.cli import main


def test_cli_validate_and_list(capsys):
    assert main(["validate-config", "--config", "configs/dummy_validate.json"]) == 0
    assert main(["list-runs"]) == 0
    assert "oracle_gate_1_qwen25_1p5b" in capsys.readouterr().out
    assert main(["verify-run", "--run-id", "context_baseline_pilot_1"]) == 0
    assert main(["reserved-readiness"]) == 0
