from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from cac.config import config_hash, dump_config_yaml
from cac.measure import hardware_snapshot
from cac.paths import project_root
from cac.prompts import SYSTEM_PROMPT, USER_TEMPLATE
from cac.schemas import ExperimentConfig
from cac.secrets import env_availability, redact


class ImmutableRunError(RuntimeError):
    pass


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_status() -> dict[str, Any]:
    root = project_root()
    try:
        commit = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    except subprocess.CalledProcessError:
        return {"git": False, "commit": None, "dirty": None}
    dirty = subprocess.check_output(["git", "-C", str(root), "status", "--porcelain"], text=True).strip() != ""
    return {"git": True, "commit": commit, "dirty": dirty}


def environment_record() -> dict[str, Any]:
    return redact(
        {
            "python": sys.version.split()[0],
            "cwd": str(Path.cwd()),
            "secret_availability": env_availability(("GROQ_API_KEY",)),
        }
    )


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_run_id(experiment_id: str) -> str:
    return f"{experiment_id}-{utc_now().replace(':', '').replace('.', '-')}-{uuid4().hex[:8]}"


def run_dir(run_id: str) -> Path:
    return project_root() / "artifacts" / "runs" / run_id


def prepare_run(cfg: ExperimentConfig, *, dry_run: bool = True, run_id: str | None = None) -> Path:
    if cfg.execute_inference and cfg.model_backend == "groq":
        raise RuntimeError("Groq inference is not permitted")
    if cfg.reserved_patients_allowed:
        raise RuntimeError("Reserved-patient runs are not permitted")
    if not dry_run and cfg.execute_inference and cfg.model_backend == "mlx_local":
        from cac.model_policy import assert_new_mlx_execution_allowed

        assert_new_mlx_execution_allowed(cfg)
    rid = run_id or cfg.fixed_run_id or (cfg.experiment_id if not dry_run else new_run_id(cfg.experiment_id))
    dest = run_dir(rid)
    if dest.exists():
        raise ImmutableRunError(f"Run directory already exists: {dest}")
    dest.mkdir(parents=True)
    (dest / "logs").mkdir()
    (dest / "config.yaml").write_text(dump_config_yaml(cfg))
    (dest / "config_hash.txt").write_text(config_hash(cfg) + "\n")
    provenance = {
        "run_id": rid,
        "created_utc": utc_now(),
        "dry_run": dry_run,
        "git": git_status(),
        "dataset_revision": cfg.dataset_revision,
        "model_revision": cfg.model_revision,
        "prompt_template_version": cfg.prompt_template_version,
        "config_hash": config_hash(cfg),
        "parent_run_id": (cfg.parent_run_ids[0] if cfg.parent_run_ids else None),
        "parent_run_ids": list(cfg.parent_run_ids),
    }
    (dest / "provenance.json").write_text(json.dumps(redact(provenance), indent=2) + "\n")
    (dest / "environment.json").write_text(json.dumps(environment_record(), indent=2) + "\n")
    (dest / "hardware.json").write_text(json.dumps(hardware_snapshot(), indent=2) + "\n")
    (dest / "prompt_template.txt").write_text(SYSTEM_PROMPT + "\n\n" + USER_TEMPLATE)
    status = {
        "run_id": rid,
        "status": "dry_run_prepared" if dry_run else "failed",
        "inference_performed": bool(cfg.execute_inference and not dry_run and cfg.model_backend == "mlx_local"),
        "groq_called": False,
    }
    (dest / "status.json").write_text(json.dumps(status, indent=2) + "\n")
    write_checksums(dest)
    return dest


def write_checksums(dest: Path) -> None:
    lines = []
    for path in sorted(p for p in dest.rglob("*") if p.is_file() and p.name != "checksums.sha256"):
        lines.append(f"{sha256_bytes(path.read_bytes())}  {path.relative_to(dest)}")
    (dest / "checksums.sha256").write_text("\n".join(lines) + "\n")


def assert_run_immutable(dest: Path) -> None:
    if dest.exists():
        raise ImmutableRunError(f"Refusing to overwrite existing run: {dest}")
