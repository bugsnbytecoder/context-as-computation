from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from cac.schemas import ALLOWED_BACKENDS, ALLOWED_CONTEXT_METHODS, ExperimentConfig, config_from_dict


class ConfigError(ValueError):
    pass


def validate_config(cfg: ExperimentConfig) -> None:
    if not cfg.experiment_id.strip():
        raise ConfigError("experiment_id is required")
    if cfg.dataset_adapter != "longhealth":
        raise ConfigError(f"Unsupported dataset adapter: {cfg.dataset_adapter}")
    if cfg.model_backend not in ALLOWED_BACKENDS:
        raise ConfigError(f"Unsupported model backend: {cfg.model_backend}")
    if cfg.context_method not in ALLOWED_CONTEXT_METHODS:
        raise ConfigError(f"Unsupported context method: {cfg.context_method}")
    if cfg.chunk_overlap_tokens >= cfg.chunk_size_tokens:
        raise ConfigError("chunk_overlap_tokens must be smaller than chunk_size_tokens")
    if cfg.context_budget_tokens <= 0:
        raise ConfigError("context_budget_tokens must be positive")
    if cfg.temperature != 0.0 and not cfg.sampling:
        raise ConfigError("temperature must be 0.0 when sampling is false")
    if cfg.model_backend == "groq" and not cfg.groq_approved:
        raise ConfigError("Groq backend requires groq_approved=true and a separate scientific approval")
    if cfg.execute_inference and cfg.model_backend == "groq":
        raise ConfigError("Groq inference is not permitted in the current architecture revision")
    if cfg.reserved_patients_allowed:
        raise ConfigError("reserved_patients_allowed must remain false unless Nirman explicitly approves a reserved-set run")


def load_config(path: Path) -> ExperimentConfig:
    raw = json.loads(Path(path).read_text())
    cfg = config_from_dict(raw)
    validate_config(cfg)
    return cfg


def config_hash(cfg: ExperimentConfig) -> str:
    payload = json.dumps(cfg.to_dict(), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def dump_config_yaml(cfg: ExperimentConfig) -> str:
    return json.dumps(cfg.to_dict(), indent=2, sort_keys=True) + "\n"


def load_json(path: Path) -> Any:
    return json.loads(Path(path).read_text())
