from __future__ import annotations

import re
from typing import Any, Mapping

PROVENANCE_REQUIRED_FIELDS = (
    "model_developer",
    "parent_organization",
    "country_or_jurisdiction",
    "official_model_repository",
    "exact_revision",
    "license",
    "weight_source",
    "quantization_source",
    "approval_status",
    "approval_evidence",
    "policy_review_date",
)

# DIR software/developer names as published 2026-09-14 on
# https://dir.texas.gov/information-security/covered-applications-and-prohibited-technologies
# plus THECB HB 127 list. Matching is fail-closed on identifiers, not a legal determination.
DIR_LISTED_DEVELOPER_NEEDLES = (
    "alibaba",
    "alipay",
    "baichuan",
    "baidu",
    "beijing academy of artificial intelligence",
    "baai",
    "bytedance",
    "deepseek",
    "iflytek",
    "megvii",
    "minimax",
    "moonshot",
    "tencent",
    "zhipu",
    "z.ai",
    "stepfun",
    "sensetime",
    "yitu",
    "cloudwalk",
)

# Professor (Dr. Yunhe Feng) project instruction, 2026-09-14: do not use open-source
# models released by Chinese companies. Broader than the DIR device/network list.
PROFESSOR_CHINA_ORIGIN_NEEDLES = DIR_LISTED_DEVELOPER_NEEDLES + (
    "qwen",
    "tongyi",
    "dashscope",
    "qwen2",
    "qwen2.5",
    "qwen3",
    "chatglm",
    "glm-4",
    "thudm",
    "internlm",
    "01-ai",
    "01.ai",
    "yi-1.5",
    "hunyuan",
    "ernie-bot",
    "ernie_",
    "doubao",
    "kimi",
    "moonshotai",
    "bge-",
    "bge_small",
    "bge-small",
    "bge-large",
    "bge-m3",
)

COMMUNITY_QUANT_WARNING = (
    "Community MLX/GGUF quantizations are not automatically trusted. "
    "Prefer official weights, official checksums/revisions, local conversion from official weights, "
    "or a quantization with documented provenance."
)


class ModelPolicyError(RuntimeError):
    pass


def _haystack(*parts: Any) -> str:
    return " ".join(str(p or "") for p in parts).lower()


def classify_identifier(*parts: Any) -> dict[str, Any]:
    text = _haystack(*parts)
    dir_hits = sorted({n for n in DIR_LISTED_DEVELOPER_NEEDLES if n in text})
    prof_hits = sorted({n for n in PROFESSOR_CHINA_ORIGIN_NEEDLES if n in text})
    stripped = text.strip()
    benign = stripped in {"dummy", "none"}
    unknown = (not stripped) or stripped in {"unspecified", "unknown"}
    return {
        "dir_listed_hits": dir_hits,
        "professor_policy_hits": prof_hits,
        "unknown_or_unverified": unknown and not dir_hits and not prof_hits and not benign,
        "disallowed": (not benign) and bool(dir_hits or prof_hits or unknown),
    }


def assert_weight_load_allowed(repository: str, *extra: Any) -> None:
    info = classify_identifier(repository, *extra)
    if info["dir_listed_hits"] or info["professor_policy_hits"]:
        raise ModelPolicyError(
            "Weight load blocked by project model-provenance policy "
            f"(hits={info['professor_policy_hits'] or info['dir_listed_hits']}). "
            "Historical Qwen/BAAI artifacts remain on disk for reproducibility and are policy-excluded."
        )
    if info["unknown_or_unverified"]:
        raise ModelPolicyError("Weight load blocked: unknown or unverified model provenance.")


def assert_embedding_load_allowed(model_id: str, revision: str | None = None) -> None:
    assert_weight_load_allowed(model_id, revision or "")


def assert_provenance_complete(prov: Mapping[str, Any] | None) -> None:
    if not isinstance(prov, Mapping):
        raise ModelPolicyError("Future execution requires a complete model_provenance block.")
    missing = [k for k in PROVENANCE_REQUIRED_FIELDS if not str(prov.get(k) or "").strip()]
    if missing:
        raise ModelPolicyError(f"Incomplete model_provenance fields: {missing}")
    status = str(prov.get("approval_status") or "").strip().lower()
    if status != "approved":
        raise ModelPolicyError(
            f"approval_status must be 'approved' for new execution; got {status!r}. "
            "Candidates remain pending Nirman approval."
        )
    quant = str(prov.get("quantization_source") or "")
    if re.search(r"mlx-community|community gguf|unverified", quant, re.I):
        raise ModelPolicyError(
            "Quantization source is not accepted as automatically trustworthy. " + COMMUNITY_QUANT_WARNING
        )
    assert_weight_load_allowed(
        str(prov.get("official_model_repository")),
        str(prov.get("model_developer")),
        str(prov.get("parent_organization")),
        str(prov.get("weight_source")),
        str(prov.get("quantization_source")),
    )


def assert_new_mlx_execution_allowed(cfg: Any) -> None:
    """Called only when starting new MLX inference, not when loading historical configs."""
    if getattr(cfg, "model_backend", None) != "mlx_local":
        return
    assert_weight_load_allowed(cfg.model_repo, cfg.model_revision, cfg.quantization)
    assert_provenance_complete(getattr(cfg, "model_provenance", None))
