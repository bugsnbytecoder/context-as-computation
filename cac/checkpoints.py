from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class CheckpointError(RuntimeError):
    pass


def atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    with open(tmp, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def atomic_write_json(path: Path, obj: Any) -> None:
    payload = json.dumps(obj, sort_keys=True, indent=2) + "\n"
    atomic_write_bytes(path, payload.encode("utf-8"))


def checkpoint_identity(
    *,
    protocol_version: str,
    document_sha256: str,
    configuration_sha256: str,
    execution_commit: str | None,
    dataset_revision: str,
    condition_id: str,
    model_repository: str,
    model_revision: str,
    patient_id: str,
    question_index: int,
    prompt_version: str,
    selector_version: str,
    context_checksum: str,
    attempt_number: int,
) -> dict[str, Any]:
    ident = {
        "protocol_version": protocol_version,
        "document_sha256": document_sha256,
        "configuration_sha256": configuration_sha256,
        "execution_commit": execution_commit,
        "dataset_revision": dataset_revision,
        "condition_id": condition_id,
        "model_repository": model_repository,
        "model_revision": model_revision,
        "patient_id": patient_id,
        "question_index": int(question_index),
        "prompt_version": prompt_version,
        "selector_version": selector_version,
        "context_checksum": context_checksum,
        "attempt_number": int(attempt_number),
    }
    blob = json.dumps(ident, sort_keys=True, separators=(",", ":")).encode()
    ident["identity_sha256"] = hashlib.sha256(blob).hexdigest()
    return ident


def context_checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass
class CheckpointStore:
    root: Path

    def _item_dir(self, condition_id: str, patient_id: str, question_index: int) -> Path:
        return self.root / "checkpoints" / condition_id / f"{patient_id}_q{int(question_index):02d}"

    def completed_path(self, condition_id: str, patient_id: str, question_index: int) -> Path:
        return self._item_dir(condition_id, patient_id, question_index) / "completed.json"

    def attempt_path(self, condition_id: str, patient_id: str, question_index: int, attempt: int) -> Path:
        return self._item_dir(condition_id, patient_id, question_index) / f"attempt_{int(attempt):03d}.json"

    def failures_path(self) -> Path:
        return self.root / "logs" / "technical_failures.jsonl"

    def next_attempt(self, condition_id: str, patient_id: str, question_index: int) -> int:
        folder = self._item_dir(condition_id, patient_id, question_index)
        if not folder.is_dir():
            return 1
        nums = []
        for p in folder.glob("attempt_*.json"):
            try:
                nums.append(int(p.stem.split("_")[1]))
            except (IndexError, ValueError):
                continue
        return (max(nums) + 1) if nums else 1

    def get_completed(self, condition_id: str, patient_id: str, question_index: int) -> dict[str, Any] | None:
        path = self.completed_path(condition_id, patient_id, question_index)
        if not path.is_file():
            return None
        return json.loads(path.read_text())

    def write_attempt(self, identity: dict[str, Any], record: dict[str, Any]) -> Path:
        if "selected_text" in record or "documents" in record or "question" in record:
            raise CheckpointError("Restricted text must not be stored in checkpoint metadata")
        attempt = int(identity["attempt_number"])
        path = self.attempt_path(
            identity["condition_id"], identity["patient_id"], identity["question_index"], attempt
        )
        if path.exists():
            raise CheckpointError("Attempt record already exists")
        payload = {"identity": identity, "record": record}
        atomic_write_json(path, payload)
        return path

    def append_failure(self, identity: dict[str, Any], error: str) -> None:
        line = json.dumps({"identity": identity, "error": error}, sort_keys=True) + "\n"
        path = self.failures_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(line)
            fh.flush()
            os.fsync(fh.fileno())

    def finalize_completed(self, identity: dict[str, Any], record: dict[str, Any]) -> None:
        path = self.completed_path(identity["condition_id"], identity["patient_id"], identity["question_index"])
        existing = self.get_completed(identity["condition_id"], identity["patient_id"], identity["question_index"])
        payload = {"identity": identity, "record": record, "status": "completed"}
        if existing is None:
            atomic_write_json(path, payload)
            return
        if existing.get("status") == "completed":
            if existing.get("identity") == identity and existing.get("record") == record:
                return
            if (
                existing.get("identity", {}).get("identity_sha256") == identity.get("identity_sha256")
                and existing.get("record") == record
            ):
                return
            raise CheckpointError("Refusing to overwrite a completed item-condition pair")
        raise CheckpointError("Unexpected completed checkpoint state")

    def should_skip(self, identity: dict[str, Any]) -> bool:
        existing = self.get_completed(identity["condition_id"], identity["patient_id"], identity["question_index"])
        if existing is None:
            return False
        exp = existing.get("identity") or {}
        ignore = {"attempt_number", "identity_sha256", "execution_commit"}
        comparable = {k: identity[k] for k in identity if k not in ignore}
        diffs = [k for k in comparable if exp.get(k) != comparable[k]]
        if diffs:
            raise CheckpointError("Checkpoint identity conflict; resume aborted (" + ", ".join(diffs) + ")")
        return True
