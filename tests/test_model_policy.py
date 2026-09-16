from __future__ import annotations

import json
from pathlib import Path

import pytest

from cac.config import load_config
from cac.embeddings import BGEBackend
from cac.model_policy import (
    ModelPolicyError,
    assert_embedding_load_allowed,
    assert_new_mlx_execution_allowed,
    assert_provenance_complete,
    assert_weight_load_allowed,
    classify_identifier,
)
from cac.models import GroqNotApprovedError, MLXBackend
from cac.reserved_reader import FROZEN_READERS
from cac.run import prepare_run
from cac.schemas import config_from_dict

ROOT = Path(__file__).resolve().parents[1]


def test_historical_qwen_configs_still_load():
    cfg = load_config(ROOT / "configs/experiments/qwen25_3b_reader_comparison_pilot_1.json")
    assert cfg.model_repo.startswith("mlx-community/Qwen")
    assert cfg.execute_inference is True


def test_qwen_weight_load_blocked():
    with pytest.raises(ModelPolicyError):
        assert_weight_load_allowed("mlx-community/Qwen2.5-3B-Instruct-4bit")
    with pytest.raises(ModelPolicyError):
        assert_weight_load_allowed(FROZEN_READERS["qwen25_1p5b"]["repository"])


def test_baai_bge_blocked():
    with pytest.raises(ModelPolicyError):
        assert_embedding_load_allowed("BAAI/bge-small-en-v1.5", "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a")
    with pytest.raises(ModelPolicyError):
        BGEBackend().load()


def test_deepseek_and_dir_names_blocked():
    for ident in ("deepseek-ai/DeepSeek-R1", "Alibaba-Qwen", "moonshotai/Kimi", "THUDM/chatglm3"):
        assert classify_identifier(ident)["disallowed"]
        with pytest.raises(ModelPolicyError):
            assert_weight_load_allowed(ident)


def test_unknown_provenance_blocked():
    with pytest.raises(ModelPolicyError):
        assert_weight_load_allowed("unspecified")
    with pytest.raises(ModelPolicyError):
        assert_provenance_complete(None)


def test_llama_not_auto_approved():
    info = classify_identifier("meta-llama/Llama-3.2-3B-Instruct", "Meta Platforms", "United States")
    assert not info["disallowed"]
    with pytest.raises(ModelPolicyError, match="approval_status"):
        assert_provenance_complete(
            {
                "model_developer": "Meta",
                "parent_organization": "Meta Platforms, Inc.",
                "country_or_jurisdiction": "United States",
                "official_model_repository": "meta-llama/Llama-3.2-3B-Instruct",
                "exact_revision": "pending",
                "license": "Llama 3.2 Community License",
                "weight_source": "https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct",
                "quantization_source": "local conversion from official BF16 after approval",
                "approval_status": "pending_nirman_approval",
                "approval_evidence": "candidate only",
                "policy_review_date": "2026-09-14",
            }
        )


def test_community_quant_rejected_in_provenance():
    with pytest.raises(ModelPolicyError, match="Quantization"):
        assert_provenance_complete(
            {
                "model_developer": "Meta",
                "parent_organization": "Meta Platforms, Inc.",
                "country_or_jurisdiction": "United States",
                "official_model_repository": "meta-llama/Llama-3.2-3B-Instruct",
                "exact_revision": "pending",
                "license": "Llama 3.2 Community License",
                "weight_source": "https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct",
                "quantization_source": "mlx-community unverified 4bit",
                "approval_status": "approved",
                "approval_evidence": "should still fail quant",
                "policy_review_date": "2026-09-14",
            }
        )


def test_mlx_backend_still_disabled_before_policy_on_unapproved_flag():
    with pytest.raises(RuntimeError, match="disabled"):
        MLXBackend("mlx-community/Qwen2.5-1.5B-Instruct-4bit", "rev", "4bit").load()
    with pytest.raises(GroqNotApprovedError):
        from cac.models import GroqBackend

        GroqBackend("unspecified").load()


def test_new_run_with_qwen_inference_blocked(tmp_path):
    raw = json.loads((ROOT / "configs/dummy_validate.json").read_text())
    raw["model_backend"] = "mlx_local"
    raw["model_repo"] = "mlx-community/Qwen2.5-3B-Instruct-4bit"
    raw["execute_inference"] = True
    raw["output_dir"] = str(tmp_path)
    cfg = config_from_dict(raw)
    with pytest.raises(ModelPolicyError):
        prepare_run(cfg, dry_run=False, run_id="should_not_create_qwen_run")
    with pytest.raises(ModelPolicyError):
        assert_new_mlx_execution_allowed(cfg)
    assert not (ROOT / "artifacts/runs/should_not_create_qwen_run").exists()
