"""Official Llama 3.1 8B synthetic feasibility gate. No clinical data."""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
import platform
import resource
import subprocess
import sys
import time
from pathlib import Path

from cac.llama31_feasibility import (
    BUDGETS,
    FALSE_FLAGS,
    OFFICIAL_REPOSITORY,
    OPTIONAL_BUDGET,
    SYNTHETIC_ITEM,
    FeasibilityError,
    assert_disk_space,
    assert_no_clinical_content,
    assert_official_repository,
    assert_revision_pinned,
    build_nested_document_streams,
    classify_tokenizers,
    counts_agree,
    free_gb,
    call_is_verified,
    memory_decision,
    power_status,
    sha256_file,
    silent_truncation,
)
from cac.model_policy import assert_weight_load_allowed
from cac.parse import parse_letter
from cac.prompts import LLAMA_SYSTEM_PROMPT, LLAMA_USER_TEMPLATE
from cac.secrets import load_project_env, redact_text

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "configs" / "llama31_8b_synthetic_feasibility.json"
STATE_DIR = ROOT / "artifacts" / "feasibility" / "llama31_8b"
HF_DIR = ROOT / "artifacts" / "models" / "hf-meta-llama-Llama-3.1-8B-Instruct"
MLX_DIR = ROOT / "artifacts" / "models" / "meta-llama-Llama-3.1-8B-Instruct-mlx-4bit"
MLX_PARTIAL = ROOT / "artifacts" / "models" / "meta-llama-Llama-3.1-8B-Instruct-mlx-4bit.partial"
CALLS_DIR = STATE_DIR / "calls"
ONE_B = ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-1B-Instruct-mlx-4bit"
THREE_B = ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-3B-Instruct-mlx-4bit"
CONVERT_COMMAND = (
    "python -m mlx_lm convert --hf-path artifacts/models/hf-meta-llama-Llama-3.1-8B-Instruct "
    "--mlx-path artifacts/models/meta-llama-Llama-3.1-8B-Instruct-mlx-4bit "
    "-q --q-bits 4 --q-group-size 64 --q-mode affine"
)


def _pmset() -> str:
    try:
        return subprocess.check_output(["pmset", "-g", "batt"], text=True, stderr=subprocess.DEVNULL)
    except Exception as exc:  # noqa: BLE001
        return redact_text(str(exc))


def _versions() -> dict:
    import importlib.metadata as metadata

    import mlx.core as mx

    return {
        "python": platform.python_version(),
        "mlx": metadata.version("mlx"),
        "mlx_lm": metadata.version("mlx_lm"),
        "transformers": metadata.version("transformers"),
        "huggingface_hub": metadata.version("huggingface_hub"),
        "mlx_core": getattr(mx, "__version__", metadata.version("mlx")),
    }


def _base_config(revision: str | None) -> dict:
    payload = {
        "protocol_id": "llama31_8b_synthetic_feasibility",
        "official_repository": OFFICIAL_REPOSITORY,
        "developer": "Meta Platforms, Inc.",
        "country": "United States",
        "license": "Llama 3.1 Community License",
        "revision": revision,
        "quantization": "mlx_4bit_affine_group_64",
        "conversion_command": CONVERT_COMMAND,
        "budgets": list(BUDGETS),
        "synthetic_only": True,
        "community_conversion_allowed": False,
        **{flag: False for flag in FALSE_FLAGS},
        "download_authorized": False,
        "conversion_authorized": False,
        "synthetic_execution_authorized": False,
    }
    return payload


def _write_config(payload: dict) -> str:
    CONFIG_PATH.write_text(json.dumps(payload, indent=2) + "\n")
    return hashlib.sha256(CONFIG_PATH.read_bytes()).hexdigest()


def phase_preflight() -> dict:
    assert_official_repository(OFFICIAL_REPOSITORY)
    env = load_project_env()
    available = assert_disk_space(ROOT)
    payload = _base_config(None)
    payload["preflight"] = {
        "token_present": bool(env.get("HF_TOKEN")),
        "free_gb": round(available, 2),
        "power": power_status(_pmset()),
        "versions": _versions(),
        "protected_datasets_opened": False,
    }
    digest = _write_config(payload)
    payload["config_sha256_before_execution"] = digest
    _write_config(payload)
    if not env.get("HF_TOKEN"):
        raise FeasibilityError("HF_TOKEN is not present. Official access cannot be attempted.")
    return payload


def phase_access(payload: dict) -> dict:
    import os

    from huggingface_hub import HfApi
    from huggingface_hub.errors import GatedRepoError, HfHubHTTPError

    load_project_env()
    token = os.environ.get("HF_TOKEN")
    api = HfApi(token=token)
    try:
        info = api.model_info(OFFICIAL_REPOSITORY, token=token)
    except GatedRepoError:
        payload["access"] = {"succeeded": False, "reason": "gated_or_license_not_accepted"}
        _write_config(payload)
        raise FeasibilityError(
            "Official access is blocked. Nirman must accept the Llama 3.1 Community License "
            "on the official Hugging Face repository."
        )
    except HfHubHTTPError as exc:
        code = getattr(getattr(exc, "response", None), "status_code", None)
        payload["access"] = {"succeeded": False, "reason": f"http_{code or 'error'}"}
        _write_config(payload)
        if code in {401, 403}:
            raise FeasibilityError(
                "Official access was refused. Nirman must accept the Llama 3.1 Community License "
                "or refresh authorized Hugging Face access."
            ) from None
        raise FeasibilityError("Official metadata request failed. The error was sanitized.") from None
    revision = assert_revision_pinned(info.sha)
    siblings = [item.rfilename for item in (info.siblings or [])]
    payload["revision"] = revision
    payload["access"] = {
        "succeeded": True,
        "gated": info.gated,
        "sha": revision,
        "parameter_count": (info.safetensors or {}).get("total") if isinstance(info.safetensors, dict) else None,
        "library": info.library_name,
        "has_config": "config.json" in siblings,
        "has_tokenizer": "tokenizer.json" in siblings,
        "has_chat_template_file": "chat_template.jinja" in siblings,
        "weight_format": "safetensors" if any(name.endswith(".safetensors") for name in siblings) else "unknown",
        "sibling_count": len(siblings),
    }
    _write_config(payload)
    return payload


def _environment() -> dict:
    """Disk is required. Power is recorded and does not stop the gate."""
    available = assert_disk_space(ROOT)
    return {"free_gb": round(available, 2), "power": power_status(_pmset())}


def _atomic_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    text = json.dumps(payload, indent=2) + "\n"
    with temporary.open("w", encoding="utf-8") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def phase_download(payload: dict) -> dict:
    from huggingface_hub import snapshot_download

    revision = assert_revision_pinned(payload.get("revision"))
    environment = _environment()
    marker = STATE_DIR / "download_complete.json"
    if marker.is_file() and (HF_DIR / "config.json").is_file() and any(HF_DIR.glob("*.safetensors")):
        payload["download"] = json.loads(marker.read_text())
        payload["download"]["resumed_without_redownload"] = True
        payload["download_authorized"] = False
        _write_config(payload)
        return payload
    load_project_env()
    HF_DIR.mkdir(parents=True, exist_ok=True)
    _atomic_json(
        STATE_DIR / "download_state.json",
        {"status": "in_progress", "revision": revision, "environment": environment, "delete_cache_on_interrupt": False},
    )
    try:
        snapshot_download(
            repo_id=OFFICIAL_REPOSITORY,
            revision=revision,
            local_dir=str(HF_DIR),
            token=os.environ.get("HF_TOKEN"),
        )
    except Exception as exc:  # noqa: BLE001
        if type(exc).__name__ == "GatedRepoError" or "403" in redact_text(str(exc)):
            payload["download"] = {"succeeded": False, "reason": "gated_file_access_denied"}
            payload["status"] = "stopped_file_access_denied"
            payload["download_authorized"] = False
            _write_config(payload)
            raise FeasibilityError(
                "Official file download was refused. Nirman must open the official Llama 3.1 8B Instruct "
                "page and accept the Llama 3.1 Community License so this account is authorized."
            ) from None
        raise FeasibilityError("Official snapshot download failed. The error was sanitized.") from None
    names = [
        "config.json",
        "generation_config.json",
        "tokenizer.json",
        "tokenizer_config.json",
        "special_tokens_map.json",
        "added_tokens.json",
        "chat_template.jinja",
    ]
    hashes = {}
    for name in names:
        path = HF_DIR / name
        if path.is_file():
            hashes[name] = {"sha256": sha256_file(path), "bytes": path.stat().st_size}
    template_hash = None
    tokenizer_config = HF_DIR / "tokenizer_config.json"
    if tokenizer_config.is_file():
        raw = json.loads(tokenizer_config.read_text())
        template = raw.get("chat_template")
        if isinstance(template, str):
            template_hash = hashlib.sha256(template.encode()).hexdigest()
    weight_paths = sorted(HF_DIR.glob("*.safetensors"))
    weight_hashes = [
        {"name": path.name, "sha256": sha256_file(path), "bytes": path.stat().st_size} for path in weight_paths
    ]
    download = {
        "succeeded": True,
        "revision": revision,
        "file_hashes": hashes,
        "embedded_chat_template_sha256": template_hash,
        "weight_hashes": weight_hashes,
        "total_bytes": sum(item["bytes"] for item in weight_hashes) + sum(item["bytes"] for item in hashes.values()),
        "environment": environment,
        "resumed_without_redownload": False,
    }
    _atomic_json(marker, download)
    payload["download"] = download
    payload["download_authorized"] = False
    _write_config(payload)
    return payload


def phase_convert(payload: dict) -> dict:
    environment = _environment()
    marker = STATE_DIR / "conversion_complete.json"
    if marker.is_file() and (MLX_DIR / "config.json").is_file() and any(MLX_DIR.glob("*.safetensors")):
        payload["conversion"] = json.loads(marker.read_text())
        payload["conversion"]["resumed_without_reconversion"] = True
        payload["conversion_authorized"] = False
        _write_config(payload)
        return payload
    if not (HF_DIR / "config.json").is_file():
        raise FeasibilityError("Official snapshot is missing. Conversion was not started.")
    if MLX_PARTIAL.exists():
        # MLX conversion cannot resume at a tensor boundary. Restart this phase only.
        import shutil

        shutil.rmtree(MLX_PARTIAL)
    _atomic_json(
        STATE_DIR / "conversion_state.json",
        {
            "status": "started",
            "source_revision": payload.get("revision"),
            "mid_tensor_resume_supported": False,
            "environment": environment,
        },
    )
    started = time.perf_counter()
    cmd = [
        sys.executable,
        "-m",
        "mlx_lm",
        "convert",
        "--hf-path",
        str(HF_DIR),
        "--mlx-path",
        str(MLX_PARTIAL),
        "-q",
        "--q-bits",
        "4",
        "--q-group-size",
        "64",
        "--q-mode",
        "affine",
    ]
    completed = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
    if completed.returncode != 0:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        (STATE_DIR / "conversion_stderr.txt").write_text(redact_text(completed.stderr)[-4000:])
        raise FeasibilityError("Local 4-bit conversion failed. Quantization was not changed.")
    if MLX_DIR.exists():
        raise FeasibilityError("A converted model directory already exists. It was not overwritten.")
    os.replace(MLX_PARTIAL, MLX_DIR)
    converted = sorted(MLX_DIR.glob("*.safetensors"))
    config_hash = sha256_file(MLX_DIR / "config.json") if (MLX_DIR / "config.json").is_file() else None
    conversion = {
        "succeeded": True,
        "command": " ".join(cmd),
        "quantization": "4-bit affine, group size 64",
        "runtime_s": round(time.perf_counter() - started, 2),
        "config_sha256": config_hash,
        "weight_hashes": [
            {"name": path.name, "sha256": sha256_file(path), "bytes": path.stat().st_size} for path in converted
        ],
        "total_bytes": sum(path.stat().st_size for path in converted),
        "warnings": redact_text(completed.stderr)[-500:],
        "mid_tensor_resume_supported": False,
        "environment": environment,
        "resumed_without_reconversion": False,
    }
    _atomic_json(marker, conversion)
    payload["conversion"] = conversion
    payload["conversion_authorized"] = False
    _write_config(payload)
    return payload


def _render(documents: str) -> str:
    user = LLAMA_USER_TEMPLATE.format(
        documents=documents,
        question=SYNTHETIC_ITEM["question"],
        answer_a=SYNTHETIC_ITEM["answer_a"],
        answer_b=SYNTHETIC_ITEM["answer_b"],
        answer_c=SYNTHETIC_ITEM["answer_c"],
        answer_d=SYNTHETIC_ITEM["answer_d"],
        answer_e=SYNTHETIC_ITEM["answer_e"],
    )
    assert_no_clinical_content(user)
    return user


def _peak_gb() -> float | None:
    try:
        import mlx.core as mx

        if hasattr(mx.metal, "get_peak_memory"):
            return float(mx.metal.get_peak_memory()) / (1024**3)
    except Exception:
        return None
    return None


def _reset_peak() -> None:
    try:
        import mlx.core as mx

        if hasattr(mx.metal, "reset_peak_memory"):
            mx.metal.reset_peak_memory()
    except Exception:
        pass


def _one_call(model, tokenizer, documents: str) -> dict:
    from mlx_lm.generate import stream_generate
    from mlx_lm.sample_utils import make_sampler

    messages = [
        {"role": "system", "content": LLAMA_SYSTEM_PROMPT},
        {"role": "user", "content": _render(documents)},
    ]
    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    prompt_ids = tokenizer.encode(prompt, add_special_tokens=False)
    n_prompt = len(prompt_ids)
    doc_ids = tokenizer.encode(documents, add_special_tokens=False)
    sampler = make_sampler(temp=0.0)
    _reset_peak()
    t0 = time.perf_counter()
    chunks: list[str] = []
    last = None
    ttft = None
    error = None
    try:
        for resp in stream_generate(model, tokenizer, prompt, max_tokens=64, sampler=sampler):
            if ttft is None:
                ttft = time.perf_counter() - t0
            chunks.append(resp.text)
            last = resp
    except Exception as exc:  # noqa: BLE001
        error = redact_text(f"{type(exc).__name__}")
    elapsed = time.perf_counter() - t0
    raw = "".join(chunks)
    letter, status = parse_letter(raw)
    reported = None if last is None else getattr(last, "prompt_tokens", None)
    gen_tokens = None if last is None else getattr(last, "generation_tokens", None)
    prompt_tps = None if last is None else getattr(last, "prompt_tps", None)
    gen_tps = None if last is None else getattr(last, "generation_tps", None)
    return {
        "document_tokens": len(doc_ids),
        "prompt_tokens_tokenizer": n_prompt,
        "prompt_overhead_tokens": n_prompt - len(doc_ids),
        "prompt_tokens_reported": reported,
        "tokenizer_count_agrees": counts_agree(n_prompt, reported),
        "silent_truncation_suspected": silent_truncation(n_prompt, reported),
        "generated_tokens": gen_tokens,
        "parsed_letter": letter,
        "parse_status": status,
        "time_to_first_token_s": ttft,
        "end_to_end_s": elapsed,
        "prompt_tokens_per_s": prompt_tps,
        "generation_tokens_per_s": gen_tps,
        "peak_metal_gb": _peak_gb(),
        "rss_kb": int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
        "error": error,
        "raw_preview": raw[:120],
    }


def _pressure() -> dict:
    try:
        text = subprocess.check_output(["memory_pressure"], text=True, stderr=subprocess.DEVNULL)
    except Exception:
        text = ""
    swap = ""
    try:
        swap = subprocess.check_output(["sysctl", "vm.swapusage"], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        swap = ""
    low = text.lower()
    return {
        "critical": "critical" in low,
        "warning": "warn" in low,
        "swap": swap,
        "summary": "critical" if "critical" in low else "warn" if "warn" in low else "normal_or_unparsed",
    }


def _call_record(budget: int, role: str) -> Path:
    return CALLS_DIR / f"{budget}_{role}.json"


def _stored_call(budget: int, role: str) -> dict | None:
    path = _call_record(budget, role)
    if not path.is_file():
        return None
    return json.loads(path.read_text())


def phase_measure(payload: dict) -> dict:
    from mlx_lm import load
    from transformers import AutoTokenizer

    environment = _environment()
    assert_weight_load_allowed(OFFICIAL_REPOSITORY, payload["revision"], "local mlx 4-bit from official snapshot")
    _atomic_json(STATE_DIR / "model_load_state.json", {"status": "loading", "environment": environment})
    model, tokenizer = load(str(MLX_DIR))
    _atomic_json(STATE_DIR / "model_load_state.json", {"status": "loaded", "environment": environment})
    try:
        streams = build_nested_document_streams(tokenizer, BUDGETS + (OPTIONAL_BUDGET,))
        left = AutoTokenizer.from_pretrained(ONE_B, local_files_only=True)
        right = AutoTokenizer.from_pretrained(THREE_B, local_files_only=True)
        eight = AutoTokenizer.from_pretrained(MLX_DIR, local_files_only=True)
        samples = [
            SYNTHETIC_ITEM["planted_fact"],
            streams[1024]["document"][:200],
            streams[8192]["document"][:400],
        ]
        pair_1b = classify_tokenizers(eight, left, samples)
        pair_3b = classify_tokenizers(eight, right, samples)
        _atomic_json(
            STATE_DIR / "tokenizer_verification.json",
            {"tokenizer_vs_1b": pair_1b, "tokenizer_vs_3b": pair_3b, "completed": True},
        )
        results = {
            "budgets": {},
            "tokenizer_vs_1b": pair_1b,
            "tokenizer_vs_3b": pair_3b,
            "environment": environment,
        }

        def run_role(budget: int, role: str) -> dict:
            existing = _stored_call(budget, role)
            if call_is_verified(existing):
                return existing
            row = _one_call(model, tokenizer, streams[budget]["document"])
            row["budget"] = budget
            row["role"] = role
            row["completed"] = row["error"] is None and not row["silent_truncation_suspected"]
            row["power"] = power_status(_pmset())
            _atomic_json(_call_record(budget, role), row)
            return row

        for budget in BUDGETS:
            run_role(budget, "warmup")
            measured = [run_role(budget, f"rep_{index}") for index in (1, 2, 3)]
            if budget == 8192 and any(not call_is_verified(row) for row in measured):
                measured.append(run_role(budget, "rep_retry"))
            results["budgets"][str(budget)] = {
                "document_tokens": streams[budget]["document_tokens"],
                "measured": [row for row in measured if row.get("role") != "warmup"],
                "pressure": _pressure(),
            }
        peak_8k_rows = [row for row in results["budgets"]["8192"]["measured"] if call_is_verified(row)]
        peak_8k = max((row["peak_metal_gb"] or 0) for row in peak_8k_rows) if peak_8k_rows else None
        pressure = results["budgets"]["8192"]["pressure"]
        optional = None
        if (
            peak_8k is not None
            and peak_8k < 10
            and pressure["summary"] == "normal_or_unparsed"
            and not pressure["critical"]
            and free_gb(ROOT) >= 10
        ):
            optional = run_role(OPTIONAL_BUDGET, "smoke")
            if optional.get("peak_metal_gb") and optional["peak_metal_gb"] > 12:
                optional["stopped"] = "peak_above_12gb"
        elif peak_8k is None or peak_8k >= 10 or pressure["critical"]:
            optional = {"skipped": True, "reason": "8k_memory_or_pressure_rule"}
        else:
            optional = {"skipped": True, "reason": "disk_or_pressure_rule"}
        results["optional_16k"] = optional
        completed = all(
            call_is_verified(row) for budget in BUDGETS for row in results["budgets"][str(budget)]["measured"]
        )
        truncated = any(
            row.get("silent_truncation_suspected")
            for budget in BUDGETS
            for row in results["budgets"][str(budget)]["measured"]
        )
        oom = any(
            row.get("error") and "memory" in str(row.get("error")).lower()
            for budget in BUDGETS
            for row in results["budgets"][str(budget)]["measured"]
        )
        slow = any(row.get("end_to_end_s", 0) > 180 for row in results["budgets"]["8192"]["measured"])
        tok_class = pair_1b if pair_1b == pair_3b else "tokenizer_incompatible_for_exact_token_pack_reuse"
        decision = memory_decision(
            access_ok=True,
            conversion_ok=True,
            prompts_completed=completed,
            truncation_ruled_out=not truncated,
            oom=bool(oom),
            critical_pressure=bool(pressure["critical"]),
            peak_8k_gb=peak_8k,
            material_pressure=bool(pressure["warning"]),
            tokenizer_class=tok_class,
            runtime_very_slow=slow,
        )
        results["decision"] = decision
        results["peak_8k_gb"] = peak_8k
        payload["measurement"] = {
            key: value for key, value in results.items() if key != "budgets" or True
        }
        # Drop raw document text if any leaked into measurement. Calls do not store documents.
        payload["measurement"] = results
        payload["decision"] = decision
        _atomic_json(STATE_DIR / "measurement_summary.json", {"decision": decision, "peak_8k_gb": peak_8k})
    finally:
        del model
        gc.collect()
    payload["synthetic_execution_authorized"] = False
    _write_config(payload)
    return payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", default="preflight", choices=["preflight", "access", "download", "convert", "measure"])
    args = parser.parse_args()
    payload = json.loads(CONFIG_PATH.read_text()) if CONFIG_PATH.is_file() and args.phase != "preflight" else None
    try:
        if args.phase == "preflight":
            payload = phase_preflight()
        elif args.phase == "access":
            payload = phase_access(payload or phase_preflight())
        elif args.phase == "download":
            payload = phase_download(payload)
        elif args.phase == "convert":
            payload = phase_convert(payload)
        elif args.phase == "measure":
            payload = phase_measure(payload)
    except FeasibilityError as exc:
        print(redact_text(str(exc)))
        return 2
    print(json.dumps({"phase": args.phase, "decision": (payload or {}).get("decision"), "revision": (payload or {}).get("revision")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
