#!/usr/bin/env python3
"""Run the EHRNoteQA metadata gate on synthetic fixtures, or refuse real data."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from transformers import AutoTokenizer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cac.ehrnoteqa_metadata_gate import (  # noqa: E402
    REAL_FLAGS,
    AuthorizationError,
    MetadataGateError,
    assert_synthetic_path,
    build_report,
    load_config,
)
from cac.synthetic_explanation import atomic_json  # noqa: E402

CONFIG = ROOT / "configs" / "ehrnoteqa_metadata_gate_v1.json"
FIXTURE_ROOT = ROOT / "tests" / "fixtures" / "ehrnoteqa_metadata_gate"
MODELS = {
    "llama32_1b": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-1B-Instruct-mlx-4bit",
    "llama32_3b": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-3B-Instruct-mlx-4bit",
    "llama31_8b": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.1-8B-Instruct-mlx-4bit",
}
EXAMPLE = ROOT / "docs" / "planning" / "ehrnoteqa_metadata_gate_synthetic_example.json"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tokenizers() -> tuple[dict, dict[str, str], dict[str, int], dict]:
    import transformers

    loaded = {}
    fingerprints = {}
    lengths = {}
    for name, folder in MODELS.items():
        tokenizer_file = folder / "tokenizer.json"
        if not tokenizer_file.is_file():
            raise MetadataGateError("local tokenizer file is missing")
        fingerprints[name] = _sha256(tokenizer_file)
        config = json.loads((folder / "config.json").read_text(encoding="utf-8"))
        lengths[name] = int(config.get("max_position_embeddings"))
        loaded[name] = AutoTokenizer.from_pretrained(folder, local_files_only=True)
    software = {"python": sys.version.split()[0], "transformers": transformers.__version__}
    return loaded, fingerprints, lengths, software


def close_real_authorization(path: Path, *, succeeded: bool, decision: str | None) -> None:
    config = load_config(path)
    for flag in REAL_FLAGS:
        config[flag] = False
    config["status"] = "closed_after_real_metadata_gate"
    history = list(config.get("authorization_history") or [])
    history.append(
        {
            "date": "2026-10-15",
            "authorized_by": "Nirman Khadka",
            "scope": "credentialed metadata inspection and discharge-note linkage",
            "succeeded": succeeded,
            "decision": decision,
            "inference_performed": False,
            "weights_loaded": False,
            "flags_closed": True,
        }
    )
    config["authorization_history"] = history
    atomic_json(path, config)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=CONFIG)
    parser.add_argument("--synthetic", action="store_true")
    parser.add_argument("--real", action="store_true")
    parser.add_argument("--questions", type=Path)
    parser.add_argument("--notes", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    config = load_config(args.config)
    if args.real == args.synthetic:
        raise AuthorizationError("choose one execution mode")
    mode = "real" if args.real else "synthetic"
    from cac.ehrnoteqa_metadata_gate import assert_execution_allowed

    assert_execution_allowed(config, mode)
    try:
        _run_mode(args, config, mode)
    except Exception:
        if mode == "real":
            close_real_authorization(args.config, succeeded=False, decision=None)
        raise


def _run_mode(args, config: dict, mode: str) -> None:
    tokenizers, fingerprints, lengths, software = _tokenizers()
    if mode == "synthetic":
        questions = assert_synthetic_path(args.questions or FIXTURE_ROOT / "questions.jsonl", FIXTURE_ROOT)
        notes = assert_synthetic_path(args.notes or FIXTURE_ROOT / "notes.jsonl", FIXTURE_ROOT)
        report = build_report(
            questions_path=questions,
            notes_path=notes,
            config=config,
            mode=mode,
            tokenizers=tokenizers,
            tokenizer_fingerprints=fingerprints,
            context_lengths=lengths,
            software=software,
        )
    else:
        from cac.ehrnoteqa_real_metadata import DISCHARGE_FILENAME, QUESTION_FILENAME, _locate, build_real_report

        questions_dir = ROOT / str(config.get("questions_dir") or "")
        discharge_dir = ROOT / str(config.get("discharge_dir") or "")
        if not questions_dir.is_dir() or not discharge_dir.is_dir():
            raise MetadataGateError("real mode requires local dataset directories in the authorization file")
        report = build_real_report(
            questions_path=_locate(questions_dir, QUESTION_FILENAME),
            discharge_path=_locate(discharge_dir, DISCHARGE_FILENAME),
            questions_dir=questions_dir,
            discharge_dir=discharge_dir,
            config=config,
            tokenizers=tokenizers,
            tokenizer_fingerprints=fingerprints,
            context_lengths=lengths,
            software=software,
        )
    planning = ROOT / "docs" / "planning"
    destination = args.output or (EXAMPLE if mode == "synthetic" else None)
    if destination is None:
        raise MetadataGateError("real mode requires an explicit output path")
    if mode == "synthetic":
        if destination.resolve() != EXAMPLE.resolve() and planning not in destination.resolve().parents:
            raise AuthorizationError("synthetic output must stay in the planning directory")
    else:
        resolved_output = destination.resolve()
        if planning not in resolved_output.parents or "physionet-protected" in resolved_output.parts:
            raise AuthorizationError("real metadata output must stay in the planning directory")
    atomic_json(destination, report)
    count = report["records"]["n_items"] if mode == "synthetic" else report["population"]["n_items"]
    decision = "synthetic" if mode == "synthetic" else report["decision"]["decision"]
    if mode == "real":
        close_real_authorization(args.config, succeeded=True, decision=decision)
    print("METADATA_GATE", mode, count, decision, "budget_frozen", report["budget_frozen"], flush=True)


if __name__ == "__main__":
    main()
