from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from cac.paths import project_root
from cac.protocol import (
    ALLOWED_CONDITION_IDS,
    ORIGINAL_V1_0_CONFIGURATION_SHA256,
    ORIGINAL_V1_0_DOCUMENT_SHA256,
    PROTOCOL_CONFIG_PATH,
    PROTOCOL_PATH,
    load_protocol_config,
    sha256_file,
    validate_stage1_protocol,
)

EXPECTED_V11_DOCUMENT_SHA256 = "4967e4ee366d683164198fa6ba19845ad8759c8f41d0018230b32349ee999fec"
EXPECTED_V11_CONFIGURATION_SHA256 = "1d9d57981674e616a6773075c7933c0fc21d1f54339f74e6314b67c7c436f6fb"
PRODUCTION_DATASET_REL = "inspection/LongHealth/data/benchmark_v5.json"
PRODUCTION_CSV_REL = "inspection/LongHealth/data/answer_locations.csv"
PROTECTED_PAYLOAD_NAMES = frozenset({"benchmark_v5.json", "answer_locations.csv"})
MIN_FREE_BYTES = 2 * 1024 * 1024 * 1024
RESERVED_RUN_ID = "stage1_task1_reserved_evaluation_v1_1"

_SEAL = object()


class AuthorizationError(RuntimeError):
    pass


def load_execution_config(path: Path | None = None) -> dict[str, Any]:
    p = Path(path) if path else (project_root() / "configs/stage1_task1_reserved_execution.json")
    return json.loads(p.read_text())


def scientific_fingerprint(protocol: dict[str, Any], execution: dict[str, Any]) -> str:
    payload = {
        "protocol_version": protocol.get("protocol_version"),
        "document_sha256": execution.get("amended_protocol_document_sha256") or execution.get("approved_document_hash"),
        "configuration_sha256": execution.get("amended_protocol_configuration_sha256")
        or execution.get("approved_configuration_hash"),
        "dataset_revision": protocol["dataset"]["revision"],
        "readers": protocol["readers"],
        "prompt_template_version": protocol["prompt_template_version"],
        "parser": protocol["parser"],
        "decoding": protocol["decoding"],
        "chunking": protocol["chunking"],
        "budgets": protocol["budgets"],
        "selectors": protocol["selectors"],
        "conditions": protocol["conditions"],
        "statistics": protocol["statistics"],
        "efficiency": protocol["efficiency"],
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()


def ac_power_connected() -> bool:
    try:
        out = subprocess.check_output(["pmset", "-g", "batt"], text=True)
    except (FileNotFoundError, subprocess.CalledProcessError):
        return False
    return "AC Power" in out and "Battery Power" not in out.split("drawing from", 1)[-1][:40]


def free_bytes(path: Path | None = None) -> int:
    usage = shutil.disk_usage(path or project_root())
    return int(usage.free)


def git_head(root: Path | None = None) -> str | None:
    cwd = root or project_root()
    try:
        return subprocess.check_output(["git", "-C", str(cwd), "rev-parse", "HEAD"], text=True).strip()
    except (FileNotFoundError, subprocess.CalledProcessError):
        try:
            return subprocess.check_output(
                ["git", "-C", str(cwd.parent), "rev-parse", "HEAD"], text=True
            ).strip()
        except (FileNotFoundError, subprocess.CalledProcessError):
            return None


@dataclass(frozen=True)
class ReservedExecutionContext:
    """Capability token. Only `unlock_reserved_execution` may produce a valid instance."""

    _seal: object
    execution: dict[str, Any]
    protocol: dict[str, Any]
    document_sha256: str
    configuration_sha256: str
    fingerprint: str
    git_commit: str | None
    dataset_path: Path
    csv_path: Path
    split_path: Path
    synthetic: bool

    def __post_init__(self) -> None:
        if self._seal is not _SEAL:
            raise AuthorizationError("ReservedExecutionContext cannot be constructed by callers")

    def assert_live(self) -> None:
        if self._seal is not _SEAL:
            raise AuthorizationError("Invalid reserved execution capability")
        if not self.execution.get("reserved_evaluation_authorized") or not self.execution.get("execute_inference"):
            raise AuthorizationError("Capability is not authorized")


def inspect_execution_config(path: Path | None = None) -> dict[str, Any]:
    """Read the execution file without unlocking or opening benchmark payloads."""
    return load_execution_config(path)


def _verify_scientific_lock(execution: dict[str, Any], protocol: dict[str, Any], root: Path) -> tuple[str, str]:
    if execution.get("protocol_id") != "stage1_task1_reserved_protocol":
        raise AuthorizationError("Execution config protocol_id mismatch")
    if execution.get("protocol_version") != "1.1" or protocol.get("protocol_version") != "1.1":
        raise AuthorizationError("Protocol version must be 1.1")
    validate_stage1_protocol(protocol)
    doc_h = sha256_file(root / PROTOCOL_PATH)
    cfg_h = sha256_file(root / PROTOCOL_CONFIG_PATH)
    if doc_h != EXPECTED_V11_DOCUMENT_SHA256 or cfg_h != EXPECTED_V11_CONFIGURATION_SHA256:
        raise AuthorizationError("On-disk protocol hash mismatch")
    pinned_doc = execution.get("amended_protocol_document_sha256") or execution.get("approved_document_hash")
    pinned_cfg = execution.get("amended_protocol_configuration_sha256") or execution.get("approved_configuration_hash")
    if pinned_doc != doc_h or pinned_cfg != cfg_h:
        raise AuthorizationError("Execution config hash pin mismatch")
    orig = protocol.get("original_v1_0_hashes") or {}
    if orig.get("document_sha256") != ORIGINAL_V1_0_DOCUMENT_SHA256:
        raise AuthorizationError("Original document hash mismatch")
    if orig.get("configuration_sha256") != ORIGINAL_V1_0_CONFIGURATION_SHA256:
        raise AuthorizationError("Original configuration hash mismatch")
    if protocol["dataset"]["revision"] != execution.get("dataset_revision"):
        raise AuthorizationError("Dataset revision mismatch")
    if execution.get("model_revisions", {}).get("qwen25_3b") != protocol["readers"]["primary"]["revision"]:
        raise AuthorizationError("Invalid model revision")
    if execution.get("model_revisions", {}).get("qwen25_1p5b") != protocol["readers"]["scale"]["revision"]:
        raise AuthorizationError("Invalid model revision")
    proto_ids = [c["id"] for c in protocol["conditions"]]
    exe_ids = list(execution.get("condition_ids") or [])
    if exe_ids != proto_ids or set(exe_ids) != ALLOWED_CONDITION_IDS or len(exe_ids) != 7:
        raise AuthorizationError("Invalid condition matrix")
    if protocol["prompt_template_version"] != "oracle_gate1_fixed_v1":
        raise AuthorizationError("Prompt mismatch")
    if protocol["parser"] != "fixed_a_e":
        raise AuthorizationError("Parser mismatch")
    if protocol["selectors"]["candidate"] != "bm25_neighbor_1_2048":
        raise AuthorizationError("Selector mismatch")
    if protocol["budgets"]["document_tokens_practical"] != 2048:
        raise AuthorizationError("Budget mismatch")
    if execution.get("groq_approved"):
        raise AuthorizationError("Groq is not approved")
    return doc_h, cfg_h


def _resolve_payload_paths(execution: dict[str, Any], protocol: dict[str, Any], root: Path) -> tuple[Path, Path, Path, bool]:
    synthetic = bool(execution.get("allow_synthetic_payload"))
    split_rel = execution.get("split_manifest") or protocol["dataset"]["split_manifest"]
    if synthetic:
        ds = execution.get("dataset_path")
        csvp = execution.get("annotation_csv")
        if not ds or not csvp:
            raise AuthorizationError("Synthetic payload paths missing")
        dataset = Path(ds)
        csv_path = Path(csvp)
        if not dataset.is_absolute():
            dataset = root / dataset
        if not csv_path.is_absolute():
            csv_path = root / csv_path
        if dataset.name in PROTECTED_PAYLOAD_NAMES or csv_path.name in PROTECTED_PAYLOAD_NAMES:
            raise AuthorizationError("Synthetic payload must not use production filenames")
        if "inspection/LongHealth" in str(dataset) or "inspection/LongHealth" in str(csv_path):
            raise AuthorizationError("Synthetic payload must not use production LongHealth paths")
    else:
        dataset = root / protocol["dataset"]["path"]
        csv_path = root / protocol["dataset"]["annotation_csv"]
        if dataset.name not in PROTECTED_PAYLOAD_NAMES or csv_path.name not in PROTECTED_PAYLOAD_NAMES:
            raise AuthorizationError("Production payload path mismatch")
    split = Path(split_rel)
    if not split.is_absolute():
        split = root / split
    return dataset, csv_path, split, synthetic


def unlock_reserved_execution(
    execution_path: Path | None = None,
    *,
    root: Path | None = None,
    power_probe: Callable[[], bool] | None = None,
    storage_probe: Callable[[], int] | None = None,
    git_probe: Callable[[], str | None] | None = None,
    require_power: bool = True,
    min_free_bytes: int = MIN_FREE_BYTES,
) -> ReservedExecutionContext:
    """Return a sealed capability only after every guard passes. Fail closed. Does not open payloads."""
    root = root or project_root()
    execution = load_execution_config(execution_path)
    protocol = load_protocol_config(root / PROTOCOL_CONFIG_PATH)
    doc_h, cfg_h = _verify_scientific_lock(execution, protocol, root)
    if execution.get("reserved_evaluation_authorized") is not True:
        raise AuthorizationError("reserved_evaluation_authorized is not true")
    if execution.get("execute_inference") is not True:
        raise AuthorizationError("execute_inference is not true")
    if not execution.get("authorized_by") or not execution.get("authorization_date"):
        raise AuthorizationError("Missing authorization identity")
    power_fn = power_probe or ac_power_connected
    storage_fn = storage_probe or (lambda: free_bytes(root))
    if require_power and not power_fn():
        raise AuthorizationError("AC power is required")
    if storage_fn() < min_free_bytes:
        raise AuthorizationError("Insufficient free storage")
    dataset, csv_path, split, synthetic = _resolve_payload_paths(execution, protocol, root)
    commit = (git_probe or git_head)()
    return ReservedExecutionContext(
        _seal=_SEAL,
        execution=dict(execution),
        protocol=dict(protocol),
        document_sha256=doc_h,
        configuration_sha256=cfg_h,
        fingerprint=scientific_fingerprint(protocol, execution),
        git_commit=commit,
        dataset_path=dataset,
        csv_path=csv_path,
        split_path=split,
        synthetic=synthetic,
    )


def open_reserved_payloads(
    ctx: ReservedExecutionContext,
    *,
    opener: Callable[[Path], bytes] | None = None,
) -> tuple[bytes, bytes]:
    ctx.assert_live()
    read = opener or (lambda p: Path(p).read_bytes())
    return read(ctx.dataset_path), read(ctx.csv_path)
