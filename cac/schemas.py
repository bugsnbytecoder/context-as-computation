from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


ALLOWED_CONTEXT_METHODS = frozenset(
    {
        "gold_documents",
        "long_context",
        "truncation",
        "random_context",
        "bm25",
        "span_oracle_padded",
        "dense",
        "bm25_neighbor",
        "frozen_reader_comparison",
        "bm25_anchor_preserving_neighbor",
        "bm25_capped_neighbor",
    }
)
ALLOWED_BACKENDS = frozenset({"mlx_local", "groq", "dummy"})


@dataclass
class ExperimentConfig:
    experiment_id: str
    description: str
    dataset_adapter: str
    dataset_path: str
    dataset_revision: str
    split_manifest: str
    model_backend: str
    model_repo: str
    model_revision: str
    quantization: str
    prompt_template_version: str
    context_method: str
    chunk_size_tokens: int
    chunk_overlap_tokens: int
    context_budget_tokens: int
    random_seeds: list[int]
    temperature: float
    sampling: bool
    max_tokens: int
    metrics: list[str]
    hardware_measurement: bool
    output_dir: str
    gate_or_decision_rule: str
    groq_approved: bool = False
    execute_inference: bool = False
    reserved_patients_allowed: bool = False
    parent_run_ids: list[str] = field(default_factory=list)
    annotation_csv: str = "inspection/LongHealth/data/answer_locations.csv"
    span_pad_tokens: int = 64
    context_limit_tokens: int = 32768
    fixed_run_id: str | None = None
    model_provenance: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        if d.get("model_provenance") is None:
            d.pop("model_provenance", None)
        return d


def config_from_dict(raw: dict[str, Any]) -> ExperimentConfig:
    required = [
        "experiment_id",
        "description",
        "dataset_adapter",
        "dataset_path",
        "dataset_revision",
        "split_manifest",
        "model_backend",
        "model_repo",
        "model_revision",
        "quantization",
        "prompt_template_version",
        "context_method",
        "chunk_size_tokens",
        "chunk_overlap_tokens",
        "context_budget_tokens",
        "random_seeds",
        "temperature",
        "sampling",
        "max_tokens",
        "metrics",
        "hardware_measurement",
        "output_dir",
        "gate_or_decision_rule",
    ]
    missing = [k for k in required if k not in raw]
    if missing:
        raise ValueError(f"Missing configuration fields: {missing}")
    return ExperimentConfig(
        experiment_id=str(raw["experiment_id"]),
        description=str(raw["description"]),
        dataset_adapter=str(raw["dataset_adapter"]),
        dataset_path=str(raw["dataset_path"]),
        dataset_revision=str(raw["dataset_revision"]),
        split_manifest=str(raw["split_manifest"]),
        model_backend=str(raw["model_backend"]),
        model_repo=str(raw["model_repo"]),
        model_revision=str(raw["model_revision"]),
        quantization=str(raw["quantization"]),
        prompt_template_version=str(raw["prompt_template_version"]),
        context_method=str(raw["context_method"]),
        chunk_size_tokens=int(raw["chunk_size_tokens"]),
        chunk_overlap_tokens=int(raw["chunk_overlap_tokens"]),
        context_budget_tokens=int(raw["context_budget_tokens"]),
        random_seeds=list(raw["random_seeds"]),
        temperature=float(raw["temperature"]),
        sampling=bool(raw["sampling"]),
        max_tokens=int(raw["max_tokens"]),
        metrics=list(raw["metrics"]),
        hardware_measurement=bool(raw["hardware_measurement"]),
        output_dir=str(raw["output_dir"]),
        gate_or_decision_rule=str(raw["gate_or_decision_rule"]),
        groq_approved=bool(raw.get("groq_approved", False)),
        execute_inference=bool(raw.get("execute_inference", False)),
        reserved_patients_allowed=bool(raw.get("reserved_patients_allowed", False)),
        parent_run_ids=list(raw.get("parent_run_ids") or []),
        annotation_csv=str(raw.get("annotation_csv", "inspection/LongHealth/data/answer_locations.csv")),
        span_pad_tokens=int(raw.get("span_pad_tokens", 64)),
        context_limit_tokens=int(raw.get("context_limit_tokens", 32768)),
        fixed_run_id=raw.get("fixed_run_id"),
        model_provenance=raw.get("model_provenance"),
    )
