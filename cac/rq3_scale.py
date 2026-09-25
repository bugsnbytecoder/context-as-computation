"""Exploratory RQ3 Llama 3.2 1B vs saved 3B context-budget comparison.

Not confirmatory. Does not rerun the quality-aware reranker.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from cac.checkpoints import atomic_write_json
from cac.chunking import chunk_patients
from cac.context_budget_protocol import sha256_file
from cac.evaluate import score_prediction
from cac.model_policy import assert_provenance_complete
from cac.nested_bm25 import pack_nested_budgets
from cac.parse import parse_letter
from cac.paths import project_root
from cac.prompts import DOC_SEPARATOR, LLAMA_PROMPT_ID
from cac.quality_aware_load import (
    DEV_INDICES,
    HOLDOUT_INDICES,
    QualityAwareProtocolError,
    default_dataset_path,
    load_question_slice,
)
from cac.quality_aware_stats import accuracy, cluster_bootstrap_mean
from cac.quality_rerank import pack_ranked, rerank
from cac.stage_a_runner import generate_llama

PROTOCOL_JSON = "configs/rq3_model_scale_protocol_v1.json"
PROTOCOL_MD = "docs/protocols/RQ3_MODEL_SCALE_PROTOCOL_v1.md"
EXECUTION_JSON = "configs/rq3_model_scale_execution.json"
HASH_MANIFEST = "configs/rq3_model_scale_hash_manifest.json"
ONE_B_REL = "artifacts/models/meta-llama-Llama-3.2-1B-Instruct-mlx-4bit"
THREE_B_REL = "artifacts/models/meta-llama-Llama-3.2-3B-Instruct-mlx-4bit"
OFFICIAL_1B_TOK = "artifacts/models/hf-meta-llama-Llama-3.2-1B-Instruct"
SEED = 20260925
N_BOOT = 10000
PRIMARY_BUDGETS = (0, 512, 1024, 2048, 4096, 8192, 16384)
SECONDARY_BUDGETS = (4096, 8192)
TIMING_BUDGETS = (0, 2048, 4096, 8192, 16384)

PINNED_FILES = {
    "protocol_document_sha256": PROTOCOL_MD,
    "protocol_configuration_sha256": PROTOCOL_JSON,
    "prompt_sha256": "cac/prompts.py",
    "nested_bm25_sha256": "cac/nested_bm25.py",
    "bm25_sha256": "cac/bm25.py",
    "parser_sha256": "cac/parse.py",
    "quality_rerank_sha256": "cac/quality_rerank.py",
    "rq3_scale_sha256": "cac/rq3_scale.py",
}


class RQ3ProtocolError(RuntimeError):
    pass


def _root() -> Path:
    return project_root()


def artifact_dir() -> Path:
    path = _root() / "artifacts" / "rq3_model_scale"
    (path / "protected").mkdir(parents=True, exist_ok=True)
    return path


def load_protocol() -> dict[str, Any]:
    return json.loads((_root() / PROTOCOL_JSON).read_text())


def load_execution() -> dict[str, Any]:
    return json.loads((_root() / EXECUTION_JSON).read_text())


def save_execution(exe: dict[str, Any]) -> None:
    atomic_write_json(_root() / EXECUTION_JSON, exe)


def expected_hashes() -> dict[str, str]:
    root = _root()
    return {key: sha256_file(root / rel) for key, rel in PINNED_FILES.items()}


def write_hash_manifest() -> dict[str, str]:
    live = expected_hashes()
    atomic_write_json(_root() / HASH_MANIFEST, live)
    return live


def validate_hash_manifest() -> dict[str, str]:
    live = expected_hashes()
    pinned = json.loads((_root() / HASH_MANIFEST).read_text())
    for key, value in live.items():
        if pinned.get(key) != value:
            raise RQ3ProtocolError(f"hash mismatch for {key}")
    return live


def assert_exploratory(protocol: dict[str, Any] | None = None) -> None:
    protocol = protocol or load_protocol()
    if protocol.get("confirmatory") is not False:
        raise RQ3ProtocolError("RQ3 protocol must stay non-confirmatory")
    if protocol.get("quality_aware_reranker_rerun") is not False:
        raise RQ3ProtocolError("quality-aware reranker must not be rerun")
    if protocol.get("external_inference") is not False:
        raise RQ3ProtocolError("cloud inference is not allowed")


def assert_tasks_closed(exe: dict[str, Any] | None = None) -> None:
    exe = exe or load_execution()
    if exe.get("tasks_2_3_authorized") or exe.get("open_task2") or exe.get("open_task3"):
        raise RQ3ProtocolError("Tasks 2 and 3 must stay closed")
    if exe.get("external_inference"):
        raise RQ3ProtocolError("external inference flag must stay false")


def _sha(path: Path) -> str:
    return sha256_file(path)


def verify_tokenizer_compatibility() -> dict[str, Any]:
    """Stop when vocab IDs or the chat template differ. Byte-level tokenizer.json may differ."""
    from transformers import AutoTokenizer

    protocol = load_protocol()
    compat = protocol["tokenizer_compatibility"]
    one = _root() / OFFICIAL_1B_TOK
    three = _root() / THREE_B_REL
    if not (one / "tokenizer.json").is_file() or not (three / "tokenizer.json").is_file():
        raise RQ3ProtocolError("tokenizer files are not available for the compatibility check")
    official_sha = _sha(one / "tokenizer.json")
    saved_sha = _sha(three / "tokenizer.json")
    if official_sha != compat["official_1b_tokenizer_json_sha256"]:
        raise RQ3ProtocolError("official 1B tokenizer.json hash does not match the frozen pin")
    if saved_sha != compat["saved_3b_tokenizer_json_sha256"]:
        raise RQ3ProtocolError("saved 3B tokenizer.json hash does not match the frozen pin")
    t1 = AutoTokenizer.from_pretrained(one, local_files_only=True)
    t3 = AutoTokenizer.from_pretrained(three, local_files_only=True)
    if t1.get_vocab() != t3.get_vocab():
        raise RQ3ProtocolError("1B and 3B tokenizer token IDs differ; stopping before LongHealth execution")
    converted = _root() / ONE_B_REL
    if (converted / "tokenizer.json").is_file():
        t_conv = AutoTokenizer.from_pretrained(converted, local_files_only=True)
        if t_conv.get_vocab() != t3.get_vocab():
            raise RQ3ProtocolError("converted 1B tokenizer token IDs differ from the saved 3B tokenizer")
    cfg = json.loads((one / "tokenizer_config.json").read_text())
    template = cfg.get("chat_template") or ""
    template_sha = hashlib.sha256(template.encode()).hexdigest()
    if template_sha != compat["chat_template_sha256"]:
        raise RQ3ProtocolError("chat template hash differs; stopping before LongHealth execution")
    return {
        "vocab_equal": True,
        "vocab_size": len(t1.get_vocab()),
        "chat_template_sha256": template_sha,
        "official_1b_tokenizer_json_sha256": official_sha,
        "saved_3b_tokenizer_json_sha256": saved_sha,
        "max_position_embeddings": int(t1.model_max_length),
    }


def _artifact_files(mlx_dir: Path) -> dict[str, Path]:
    names = {
        "tokenizer.json": mlx_dir / "tokenizer.json",
        "tokenizer_config.json": mlx_dir / "tokenizer_config.json",
        "chat_template.jinja": mlx_dir / "chat_template.jinja",
        "config.json": mlx_dir / "config.json",
        "generation_config.json": mlx_dir / "generation_config.json",
        "model.safetensors": mlx_dir / "model.safetensors",
    }
    if not names["model.safetensors"].is_file():
        shards = sorted(mlx_dir.glob("model-*.safetensors"))
        if len(shards) == 1:
            names["model.safetensors"] = shards[0]
    return names


def freeze_artifact_hashes() -> dict[str, str]:
    """Write 1B artifact hashes once. Refuses to change hashes that are already set."""
    protocol = load_protocol()
    reader = protocol["readers"]["llama_3_2_1b"]
    current = dict(reader["artifact_sha256"])
    files = _artifact_files(_root() / ONE_B_REL)
    live = {}
    for key, path in files.items():
        if not path.is_file():
            raise RQ3ProtocolError(f"1B artifact missing: {path.name}")
        live[key] = _sha(path)
    for key, value in current.items():
        if value not in (None, "") and value != live[key]:
            raise RQ3ProtocolError(f"refusing to change frozen artifact hash {key}")
    reader["artifact_sha256"] = live
    atomic_write_json(_root() / PROTOCOL_JSON, protocol)
    return live


def assert_artifact_hashes() -> dict[str, str]:
    protocol = load_protocol()
    expected = protocol["readers"]["llama_3_2_1b"]["artifact_sha256"]
    files = _artifact_files(_root() / ONE_B_REL)
    out = {}
    for key, path in files.items():
        if not expected.get(key):
            raise RQ3ProtocolError(f"artifact hash is not frozen: {key}")
        digest = _sha(path)
        if digest != expected[key]:
            raise RQ3ProtocolError(f"1B artifact hash mismatch: {key}")
        out[key] = digest
    cfg = json.loads(files["config.json"].read_text())
    if int(cfg.get("max_position_embeddings") or 0) != 131072:
        raise RQ3ProtocolError("1B checkpoint is not the 128K context model")
    if cfg.get("architectures") != ["LlamaForCausalLM"]:
        raise RQ3ProtocolError("unexpected 1B architecture")
    return out


def _rows_json(path: Path) -> list[dict[str, Any]]:
    return json.loads(path.read_text())


def load_saved_3b_primary() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for stage in ("stage_b", "stage_c"):
        path = _root() / "artifacts" / stage / "context_budget_sweep_v1_1" / "protected" / "accuracy_rows.json"
        blob = _rows_json(path)
        for row in blob:
            if int(row["question_no"]) not in DEV_INDICES:
                raise RQ3ProtocolError("saved 3B primary row is outside questions 0-9")
            rows.append(
                {
                    "model": "llama32_3b",
                    "population": "primary_0_9",
                    "patient_id": row["patient_id"],
                    "question_no": int(row["question_no"]),
                    "requested_budget": int(row["requested_budget"]),
                    "correct": bool(row["correct"]),
                    "valid": bool(row["valid_ae"]),
                    "technical_error": bool(row["technical_error"]),
                    "effective_document_tokens": int(row["effective_document_tokens"]),
                    "total_prompt_tokens": row.get("total_prompt_tokens"),
                    "model_s": row.get("end_to_end_s"),
                    "peak_memory_gb": row.get("peak_metal_gb"),
                    "effective_stream_sha256": row["effective_stream_sha256"],
                    "retrieval_s": None,
                }
            )
    if len(rows) != 200 * len(PRIMARY_BUDGETS):
        raise RQ3ProtocolError(f"saved 3B primary rows {len(rows)}, expected {200 * len(PRIMARY_BUDGETS)}")
    patients = {r["patient_id"] for r in rows}
    if len(patients) != 20:
        raise RQ3ProtocolError("saved 3B primary patient count is not 20")
    return rows


def verify_saved_3b_revision() -> dict[str, int]:
    counts: dict[str, int] = {}
    for stage in ("stage_b", "stage_c"):
        root = _root() / "artifacts" / stage / "context_budget_sweep_v1_1" / "checkpoints"
        for budget in PRIMARY_BUDGETS:
            folder = root / f"llama32_3b_nested_bm25_{budget}"
            n = 0
            for item_dir in folder.iterdir():
                completed = json.loads((item_dir / "completed.json").read_text())
                ident = completed["identity"]
                if ident["model_repository"] != "meta-llama/Llama-3.2-3B-Instruct":
                    raise RQ3ProtocolError("saved 3B repository identity mismatch")
                if ident["model_revision"] != "0cb88a4f764b7a12671c53f0838cd831a0843b95":
                    raise RQ3ProtocolError("saved 3B revision mismatch")
                if ident["selector_version"] != "nested_bm25_v1":
                    raise RQ3ProtocolError("saved 3B selector is not nested BM25")
                if completed.get("status") != "completed":
                    raise RQ3ProtocolError("saved 3B checkpoint is not completed")
                n += 1
            counts[f"{stage}:{budget}"] = n
    if sum(counts[f"stage_b:{b}"] for b in PRIMARY_BUDGETS) != 40 * len(PRIMARY_BUDGETS):
        raise RQ3ProtocolError("stage B checkpoint coverage is incomplete")
    if sum(counts[f"stage_c:{b}"] for b in PRIMARY_BUDGETS) != 160 * len(PRIMARY_BUDGETS):
        raise RQ3ProtocolError("stage C checkpoint coverage is incomplete")
    return counts


def load_saved_3b_secondary() -> list[dict[str, Any]]:
    path = _root() / "artifacts" / "quality_aware_bm25" / "protected" / "predictions.jsonl"
    wanted = {"bm25_4096": 4096, "bm25_8192": 8192}
    rows = []
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        raw = json.loads(line)
        if raw["condition"] not in wanted:
            continue
        if int(raw["question_no"]) not in HOLDOUT_INDICES:
            raise RQ3ProtocolError("saved secondary row is outside questions 10-19")
        rows.append(
            {
                "model": "llama32_3b",
                "population": "secondary_10_19",
                "patient_id": raw["patient_id"],
                "question_no": int(raw["question_no"]),
                "requested_budget": wanted[raw["condition"]],
                "correct": bool(raw["correct"]),
                "valid": raw.get("validity") == "valid",
                "technical_error": bool(raw.get("technical_error")),
                "effective_document_tokens": int(raw["effective_tokens"]),
                "total_prompt_tokens": None,
                "model_s": raw.get("model_s"),
                "peak_memory_gb": raw.get("peak_memory_gb"),
                "contributing_chunk_ids": list(raw.get("contributing_chunk_ids") or []),
                "retrieval_s": raw.get("retrieval_s"),
            }
        )
    if len(rows) != 400:
        raise RQ3ProtocolError(f"saved 3B secondary rows {len(rows)}, expected 400")
    return rows


def load_saved_3b_timing() -> list[dict[str, Any]]:
    rows = []
    for stage in ("stage_b", "stage_c"):
        path = _root() / "artifacts" / stage / "context_budget_sweep_v1_1" / "protected" / "timing_rows.json"
        for raw in _rows_json(path):
            budget = int(raw["requested_budget"])
            if budget not in TIMING_BUDGETS or int(raw["question_no"]) != 0:
                continue
            if raw.get("repeat_kind") != "measured":
                continue
            rows.append(
                {
                    "model": "llama32_3b",
                    "patient_id": raw["patient_id"],
                    "question_no": 0,
                    "requested_budget": budget,
                    "model_s": raw.get("end_to_end_s"),
                    "prompt_tokens_per_s": raw.get("prompt_tokens_per_s"),
                    "generation_tokens_per_s": raw.get("generation_tokens_per_s"),
                    "peak_memory_gb": raw.get("peak_metal_gb"),
                    "effective_document_tokens": raw.get("effective_document_tokens"),
                    "total_prompt_tokens": raw.get("total_prompt_tokens"),
                    "retrieval_s": None,
                }
            )
    if len(rows) != 20 * len(TIMING_BUDGETS) * 5:
        raise RQ3ProtocolError(f"saved 3B timing rows {len(rows)}")
    return rows


def _index(rows: list[dict[str, Any]]) -> dict[tuple[str, int, int], dict[str, Any]]:
    return {(r["patient_id"], int(r["question_no"]), int(r["requested_budget"])): r for r in rows}


def _prediction_path() -> Path:
    return artifact_dir() / "protected" / "predictions.jsonl"


def _timing_path() -> Path:
    return artifact_dir() / "protected" / "timing.jsonl"


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _append(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        fh.write(json.dumps(row, sort_keys=True) + "\n")
        fh.flush()


def _options(item: dict[str, Any]) -> list[str]:
    return [item[key] for key in ("answer_a", "answer_b", "answer_c", "answer_d", "answer_e")]


def _score(item: dict[str, Any], gen: dict[str, Any]) -> dict[str, Any]:
    try:
        scored = score_prediction(item, gen.get("raw_output"), gen.get("error"))
    except ValueError:
        pred, validity = parse_letter(gen.get("raw_output"))
        scored = {"correct": False, "pred": pred, "gold": None, "validity": "gold_not_unique"}
    return scored


def _check_peak(gen: dict[str, Any]) -> None:
    peak = gen.get("peak_metal_gb")
    limit = float(load_protocol()["peak_memory_stop_gb"])
    if peak is not None and float(peak) > limit:
        raise RQ3ProtocolError(f"peak memory {peak} GB exceeds the {limit} GB stop")


def _generate(model, tokenizer, item: dict[str, Any], documents: str) -> dict[str, Any]:
    gen = generate_llama(
        model,
        tokenizer,
        item,
        documents,
        max_tokens=64,
        enforce_synthetic=False,
        require_exact_prompt_tokens=True,
    )
    if gen.get("silent_truncation_suspected") or not gen.get("no_silent_truncation_verified"):
        raise RQ3ProtocolError("silent or unverified truncation")
    _check_peak(gen)
    return gen


def preflight() -> dict[str, Any]:
    assert_exploratory()
    assert_tasks_closed()
    validate_hash_manifest()
    assert_artifact_hashes()
    compat = verify_tokenizer_compatibility()
    exe = load_execution()
    if exe.get("status") not in {"feasibility_passed_pending_execution", "execution_running"}:
        raise RQ3ProtocolError(f"preflight refused status {exe.get('status')}")
    if exe.get("model_generation_authorized") or exe.get("scientific_execution_authorized"):
        if exe.get("status") != "execution_running":
            raise RQ3ProtocolError("authorization flags must be false before a new execution")
    verify_saved_3b_revision()
    primary = load_saved_3b_primary()
    secondary = load_saved_3b_secondary()
    timing = load_saved_3b_timing()
    summary = {
        "generation": False,
        "longhealth_opened": False,
        "tasks_2_3_opened": False,
        "external_inference": False,
        "confirmatory": False,
        "tokenizer": compat,
        "saved_3b_primary_rows": len(primary),
        "saved_3b_secondary_rows": len(secondary),
        "saved_3b_timing_rows": len(timing),
        "quality_aware_reranker_rerun": False,
    }
    atomic_write_json(artifact_dir() / "preflight.json", summary)
    return summary


def load_1b():
    from mlx_lm import load

    from cac.model_policy import assert_weight_load_allowed

    reader = load_protocol()["readers"]["llama_3_2_1b"]
    assert_weight_load_allowed(reader["official_model_repository"], reader["exact_revision"], reader["model_developer"])
    assert_provenance_complete(_provenance())
    path = _root() / ONE_B_REL
    if not path.is_dir():
        raise RQ3ProtocolError(f"1B MLX artifact missing: {path}")
    model, tokenizer = load(str(path))
    return model, tokenizer, str(path)


def _provenance() -> dict[str, str]:
    reader = load_protocol()["readers"]["llama_3_2_1b"]
    return {key: reader[key] for key in (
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
    )}


def official_1b_weight_path() -> Path:
    revision = load_protocol()["readers"]["llama_3_2_1b"]["exact_revision"]
    path = (
        Path.home()
        / ".cache/huggingface/hub/models--meta-llama--Llama-3.2-1B-Instruct/snapshots"
        / revision
        / "model.safetensors"
    )
    if not path.is_file():
        raise RQ3ProtocolError("official 1B snapshot weights are not available for the parameter count")
    return path


def count_safetensors_parameters(path: Path) -> int:
    from safetensors import safe_open

    total = 0
    with safe_open(path, framework="np") as handle:
        for name in handle.keys():
            shape = handle.get_slice(name).get_shape()
            n = 1
            for dim in shape:
                n *= int(dim)
            total += n
    return total


def _synthetic_document(tokenizer, target_tokens: int) -> str:
    line = "Synthetic filler sentence number {i:05d} about weather, colors, and counting.\n"
    text = "BEGIN SYNTHETIC DOCUMENT.\n"
    i = 0
    while True:
        ids = tokenizer.encode(text, add_special_tokens=False)
        n = len(ids.ids if hasattr(ids, "ids") else ids)
        if n >= target_tokens:
            break
        i += 1
        text += "".join(line.format(i=j) for j in range(i, i + 40))
        i += 39
        if i > 200000:
            raise RQ3ProtocolError("synthetic document did not reach the token target")
    while True:
        ids = tokenizer.encode(text, add_special_tokens=False)
        n = len(ids.ids if hasattr(ids, "ids") else ids)
        if n <= target_tokens + 8 or "\n" not in text:
            return text
        shorter = text.rsplit("\n", 1)[0]
        ids = tokenizer.encode(shorter, add_special_tokens=False)
        n_short = len(ids.ids if hasattr(ids, "ids") else ids)
        if n_short < target_tokens:
            return text
        text = shorter


def run_synthetic_feasibility(model, tokenizer) -> dict[str, Any]:
    compat = verify_tokenizer_compatibility()
    quant = json.loads((_root() / ONE_B_REL / "config.json").read_text()).get("quantization") or {}
    if quant.get("bits") != 4 or quant.get("group_size") != 64 or quant.get("mode") != "affine":
        raise RQ3ProtocolError(f"1B quantization {quant} is not 4-bit affine group 64")
    if compat["max_position_embeddings"] < 131072:
        raise RQ3ProtocolError("tokenizer context length is below 128K")
    weight = official_1b_weight_path()
    n_params = count_safetensors_parameters(weight)
    if not 1_000_000_000 <= n_params <= 1_500_000_000:
        raise RQ3ProtocolError(f"parameter count {n_params} is outside the 1B checkpoint range")
    item = {
        "item_id": "synth_sky",
        "patient_id": "synth_mapleford",
        "question_no": 0,
        "question": "What color is the invented Mapleford sky?",
        "answer_a": "blue",
        "answer_b": "green",
        "answer_c": "purple",
        "answer_d": "orange",
        "answer_e": "black",
        "correct_text": "blue",
    }
    rows = []
    for target in (8192, 16384):
        documents = _synthetic_document(tokenizer, target)
        gen = generate_llama(
            model,
            tokenizer,
            item,
            documents,
            max_tokens=64,
            enforce_synthetic=True,
            require_exact_prompt_tokens=True,
        )
        if not gen.get("no_silent_truncation_verified"):
            raise RQ3ProtocolError(f"synthetic {target} truncation check failed")
        n_doc = int(gen.get("document_tokens_tokenizer") or 0)
        if n_doc < target or n_doc > target + 8:
            raise RQ3ProtocolError(f"synthetic document tokens {n_doc} are not a genuine {target} condition")
        _check_peak(gen)
        rows.append(
            {
                "target_tokens": target,
                "document_tokens": n_doc,
                "prompt_tokens": gen.get("prompt_tokens_tokenizer"),
                "prompt_tokens_reported": gen.get("prompt_tokens_reported"),
                "valid_ae": bool(gen.get("valid_ae")),
                "parsed_letter": gen.get("parsed_letter"),
                "synthetic_output_preview": (gen.get("raw_output") or "")[:80],
                "end_to_end_s": gen.get("end_to_end_s"),
                "peak_metal_gb": gen.get("peak_metal_gb"),
                "no_silent_truncation_verified": True,
                "error": gen.get("error"),
            }
        )
    summary = {
        "data": "invented_nonclinical_only",
        "longhealth_opened": False,
        "parameter_count": n_params,
        "tokenizer": {k: compat[k] for k in ("vocab_equal", "vocab_size", "chat_template_sha256", "max_position_embeddings")},
        "conditions": rows,
        "mlx_version": "0.32.2",
        "mlx_lm_version": "0.31.3",
    }
    atomic_write_json(_root() / "docs/planning/rq3_llama32_1b_feasibility.json", summary)
    exe = load_execution()
    exe["status"] = "feasibility_passed_pending_execution"
    save_execution(exe)
    return summary


def _pack_secondary(item: dict[str, Any], chunks: list, tokenizer, budget: int) -> dict[str, Any]:
    t0 = time.perf_counter()
    ranked = rerank(chunks, item["question"], _options(item), mode="bm25", lam=0.0)
    packed = pack_ranked(ranked, tokenizer, budget)
    packed["retrieval_s"] = time.perf_counter() - t0
    return packed


def execute(model, tokenizer) -> dict[str, Any]:
    assert_exploratory()
    assert_tasks_closed()
    validate_hash_manifest()
    assert_artifact_hashes()
    assert_provenance_complete(_provenance())
    exe = load_execution()
    if exe.get("status") not in {"feasibility_passed_pending_execution", "execution_running"}:
        raise RQ3ProtocolError(f"execution refused for status {exe.get('status')}")
    exe["scientific_execution_authorized"] = True
    exe["model_generation_authorized"] = True
    exe["development_questions_authorized"] = True
    exe["heldout_questions_authorized"] = True
    exe["status"] = "execution_running"
    save_execution(exe)
    primary_3b = _index(load_saved_3b_primary())
    secondary_3b = _index(load_saved_3b_secondary())
    path = _prediction_path()
    done = {f"{r['population']}|{r['requested_budget']}|{r['item_id']}" for r in _load_jsonl(path)}
    _run_population(
        model,
        tokenizer,
        population="primary_0_9",
        question_nos=DEV_INDICES,
        budgets=PRIMARY_BUDGETS,
        saved=primary_3b,
        done=done,
        nested=True,
    )
    _run_population(
        model,
        tokenizer,
        population="secondary_10_19",
        question_nos=HOLDOUT_INDICES,
        budgets=SECONDARY_BUDGETS,
        saved=secondary_3b,
        done=done,
        nested=False,
    )
    _run_timing(model, tokenizer)
    return {"predictions": len(_load_jsonl(path)), "timing": len(_load_jsonl(_timing_path()))}


def _run_population(model, tokenizer, *, population: str, question_nos, budgets, saved, done: set[str], nested: bool) -> None:
    if not load_execution().get("model_generation_authorized"):
        raise RQ3ProtocolError("refusing dataset slice without execution authorization")
    patients, items = load_question_slice(default_dataset_path(), question_nos)
    chunks_by = chunk_patients(tokenizer, patients, 256, 32)
    path = _prediction_path()
    for item in items:
        chunks = chunks_by[item["patient_id"]]
        if nested:
            t0 = time.perf_counter()
            packs = pack_nested_budgets(item, chunks, tokenizer, list(budgets), separator=DOC_SEPARATOR)
            retrieval_s = time.perf_counter() - t0
            executed: dict[str, dict[str, Any]] = {}
            for budget, pack in packs.items():
                key = (item["patient_id"], int(item["question_no"]), int(budget))
                ref = saved[key]
                if int(pack.actual_document_tokens) != int(ref["effective_document_tokens"]):
                    raise RQ3ProtocolError("context pack token count differs from saved 3B for a reason other than model scale")
                if pack.effective_stream_sha256 != ref["effective_stream_sha256"]:
                    raise RQ3ProtocolError("context pack hash differs from saved 3B for a reason other than model scale")
            for budget, pack in packs.items():
                stream = pack.effective_stream_sha256
                row_key = f"{population}|{budget}|{item['item_id']}"
                if row_key in done:
                    continue
                if stream not in executed:
                    gen = _generate(model, tokenizer, item, pack.document_text)
                    executed[stream] = gen
                gen = executed[stream]
                _store_prediction(path, item, population, budget, pack.actual_document_tokens, retrieval_s, gen, done, row_key)
        else:
            for budget in budgets:
                row_key = f"{population}|{budget}|{item['item_id']}"
                packed = _pack_secondary(item, chunks, tokenizer, int(budget))
                ref = saved[(item["patient_id"], int(item["question_no"]), int(budget))]
                if int(packed["effective_tokens"]) != int(ref["effective_document_tokens"]):
                    raise RQ3ProtocolError("secondary pack length differs from saved 3B")
                if list(packed["contributing_chunk_ids"]) != list(ref["contributing_chunk_ids"]):
                    raise RQ3ProtocolError("secondary chunk selection differs from saved 3B")
                if row_key in done:
                    continue
                gen = _generate(model, tokenizer, item, packed["document_text"])
                _store_prediction(
                    path,
                    item,
                    population,
                    budget,
                    packed["effective_tokens"],
                    packed["retrieval_s"],
                    gen,
                    done,
                    row_key,
                    total_override=gen.get("prompt_tokens_tokenizer"),
                )


def _store_prediction(path, item, population, budget, effective, retrieval_s, gen, done, row_key, total_override=None) -> None:
    scored = _score(item, gen)
    row = {
        "population": population,
        "item_id": item["item_id"],
        "patient_id": item["patient_id"],
        "question_no": int(item["question_no"]),
        "requested_budget": int(budget),
        "correct": bool(scored["correct"]),
        "valid": scored.get("validity") == "valid",
        "validity": scored.get("validity"),
        "technical_error": bool(gen.get("error")),
        "effective_document_tokens": int(effective),
        "total_prompt_tokens": total_override if total_override is not None else gen.get("prompt_tokens_tokenizer"),
        "model_s": gen.get("end_to_end_s"),
        "retrieval_s": retrieval_s,
        "peak_memory_gb": gen.get("peak_metal_gb"),
        "prompt_tokens_per_s": gen.get("prompt_tokens_per_s"),
        "generation_tokens_per_s": gen.get("generation_tokens_per_s"),
        "parsed_letter": scored.get("pred"),
        "raw_output": gen.get("raw_output"),
    }
    _append(path, row)
    done.add(row_key)
    print(
        f"accuracy {population} {item['patient_id']} q{int(item['question_no']):02d} budget={budget} saved={len(done)}",
        flush=True,
    )


def _run_timing(model, tokenizer) -> None:
    path = _timing_path()
    done = {f"{r['patient_id']}|{r['requested_budget']}|{r['repeat']}" for r in _load_jsonl(path)}
    patients, items = load_question_slice(default_dataset_path(), DEV_INDICES)
    subset = [i for i in items if int(i["question_no"]) == 0]
    if len(subset) != 20:
        raise RQ3ProtocolError("timing subset must be question index 0 for 20 patients")
    chunks_by = chunk_patients(tokenizer, patients, 256, 32)
    total = len(subset) * len(TIMING_BUDGETS) * 8
    finished = len(done)
    for item in subset:
        t0 = time.perf_counter()
        packs = pack_nested_budgets(item, chunks_by[item["patient_id"]], tokenizer, list(TIMING_BUDGETS), separator=DOC_SEPARATOR)
        retrieval_s = time.perf_counter() - t0
        for budget in TIMING_BUDGETS:
            pack = packs[budget]
            for repeat in range(8):
                key = f"{item['patient_id']}|{budget}|{repeat}"
                if key in done:
                    continue
                gen = _generate(model, tokenizer, item, pack.document_text)
                _append(
                    path,
                    {
                        "patient_id": item["patient_id"],
                        "question_no": 0,
                        "requested_budget": int(budget),
                        "repeat": repeat,
                        "warmup": repeat < 3,
                        "retrieval_s": retrieval_s,
                        "model_s": gen.get("end_to_end_s"),
                        "prompt_tokens_per_s": gen.get("prompt_tokens_per_s"),
                        "generation_tokens_per_s": gen.get("generation_tokens_per_s"),
                        "peak_memory_gb": gen.get("peak_metal_gb"),
                        "effective_document_tokens": pack.actual_document_tokens,
                        "total_prompt_tokens": gen.get("prompt_tokens_tokenizer"),
                        "kv_cache_reused": False,
                        "technical_error": bool(gen.get("error")),
                    },
                )
                done.add(key)
                finished += 1
                kind = "warmup" if repeat < 3 else "measured"
                print(f"timing {finished}/{total} {item['patient_id']} budget={budget} {kind} {repeat + 1}/8", flush=True)


def _mean(vals: list[float]) -> float | None:
    return sum(vals) / len(vals) if vals else None


def _condition_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "n": len(rows),
        "n_correct": sum(1 for r in rows if r["correct"]),
        "accuracy": accuracy(rows),
        "n_valid": sum(1 for r in rows if r["valid"]),
        "n_invalid": sum(1 for r in rows if not r["valid"]),
        "n_technical": sum(1 for r in rows if r["technical_error"]),
        "mean_effective_document_tokens": _mean([float(r["effective_document_tokens"]) for r in rows]),
        "mean_total_prompt_tokens": _mean([float(r["total_prompt_tokens"]) for r in rows if r.get("total_prompt_tokens") is not None]),
        "mean_model_s": _mean([float(r["model_s"]) for r in rows if r.get("model_s") is not None]),
        "mean_retrieval_s": _mean([float(r["retrieval_s"]) for r in rows if r.get("retrieval_s") is not None]),
        "max_peak_memory_gb": max((float(r["peak_memory_gb"]) for r in rows if r.get("peak_memory_gb") is not None), default=None),
    }


def _paired(rows_a: list[dict[str, Any]], rows_b: list[dict[str, Any]]) -> list[dict[str, Any]]:
    index_b = {(r["patient_id"], r["question_no"]): r for r in rows_b}
    out = []
    for row in rows_a:
        other = index_b[(row["patient_id"], row["question_no"])]
        out.append(
            {
                "patient_id": row["patient_id"],
                "question_no": row["question_no"],
                "diff": int(bool(other["correct"])) - int(bool(row["correct"])),
                "correct_a": bool(row["correct"]),
                "correct_b": bool(other["correct"]),
            }
        )
    return out


def _flips(rows_lo: list[dict[str, Any]], rows_hi: list[dict[str, Any]]) -> dict[str, int]:
    paired = _paired(rows_lo, rows_hi)
    return {
        "correct_to_incorrect": sum(1 for r in paired if r["correct_a"] and not r["correct_b"]),
        "incorrect_to_correct": sum(1 for r in paired if (not r["correct_a"]) and r["correct_b"]),
    }


def _boot(rows: list[dict[str, Any]]) -> dict[str, float]:
    summary = cluster_bootstrap_mean(rows, seed=SEED, n_boot=N_BOOT)
    summary["interval_label"] = "diagnostic_95"
    summary["n_clusters_limit"] = "only_20_patient_clusters_available"
    return summary


def _gain_rows(low_1b, high_1b, low_3b, high_3b) -> list[dict[str, Any]]:
    i1 = {(r["patient_id"], r["question_no"]): r for r in low_1b}
    h1 = {(r["patient_id"], r["question_no"]): r for r in high_1b}
    i3 = {(r["patient_id"], r["question_no"]): r for r in low_3b}
    h3 = {(r["patient_id"], r["question_no"]): r for r in high_3b}
    out = []
    for key, row in i1.items():
        d1 = int(bool(h1[key]["correct"])) - int(bool(row["correct"]))
        d3 = int(bool(h3[key]["correct"])) - int(bool(i3[key]["correct"]))
        out.append({"patient_id": key[0], "question_no": key[1], "diff": d1 - d3})
    return out


def _curve(rows: list[dict[str, Any]], budgets: tuple[int, ...]) -> dict[str, Any]:
    by_budget = {}
    transitions = []
    for budget in budgets:
        subset = [r for r in rows if int(r["requested_budget"]) == budget]
        if len(subset) != 200:
            raise RQ3ProtocolError(f"expected 200 rows at budget {budget}, found {len(subset)}")
        by_budget[str(budget)] = _condition_summary(subset)
    for lo, hi in zip(budgets, budgets[1:]):
        left = [r for r in rows if int(r["requested_budget"]) == lo]
        right = [r for r in rows if int(r["requested_budget"]) == hi]
        paired = _paired(left, right)
        transitions.append(
            {
                "from_budget": lo,
                "to_budget": hi,
                **_flips(left, right),
                "accuracy_change": _boot(paired),
            }
        )
    accuracies = {b: by_budget[str(b)]["accuracy"] for b in budgets}
    best = max(accuracies.values())
    return {
        "by_budget": by_budget,
        "adjacent_transitions": transitions,
        "descriptive_highest_accuracy": best,
        "descriptive_highest_accuracy_budgets": [b for b, value in accuracies.items() if value == best],
        "descriptive_maximum_is_not_a_selected_operating_point": True,
    }


def _timing_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    out = {}
    for budget in TIMING_BUDGETS:
        subset = [r for r in rows if int(r["requested_budget"]) == budget]
        out[str(budget)] = {
            "n": len(subset),
            "mean_model_s": _mean([float(r["model_s"]) for r in subset if r.get("model_s") is not None]),
            "mean_retrieval_s": _mean([float(r["retrieval_s"]) for r in subset if r.get("retrieval_s") is not None]),
            "mean_prompt_tokens_per_s": _mean(
                [float(r["prompt_tokens_per_s"]) for r in subset if r.get("prompt_tokens_per_s") is not None]
            ),
            "mean_generation_tokens_per_s": _mean(
                [float(r["generation_tokens_per_s"]) for r in subset if r.get("generation_tokens_per_s") is not None]
            ),
            "max_peak_memory_gb": max((float(r["peak_memory_gb"]) for r in subset if r.get("peak_memory_gb") is not None), default=None),
        }
    return out


def _efficiency(curve: dict[str, Any], timing: dict[str, Any]) -> list[dict[str, Any]]:
    steps = []
    budgets = list(TIMING_BUDGETS)
    for lo, hi in zip(budgets, budgets[1:]):
        d_acc = curve["by_budget"][str(hi)]["accuracy"] - curve["by_budget"][str(lo)]["accuracy"]
        t_lo = timing[str(lo)]["mean_model_s"]
        t_hi = timing[str(hi)]["mean_model_s"]
        m_lo = timing[str(lo)]["max_peak_memory_gb"]
        m_hi = timing[str(hi)]["max_peak_memory_gb"]
        dt = None if t_lo is None or t_hi is None else t_hi - t_lo
        dm = None if m_lo is None or m_hi is None else m_hi - m_lo
        steps.append(
            {
                "from_budget": lo,
                "to_budget": hi,
                "accuracy_change": d_acc,
                "additional_model_s": dt,
                "additional_peak_gb": dm,
                "accuracy_per_additional_second": None if not dt or dt <= 0 else d_acc / dt,
                "accuracy_per_additional_gb": None if not dm or dm <= 0 else d_acc / dm,
            }
        )
    return steps


def aggregate() -> dict[str, Any]:
    one = _load_jsonl(_prediction_path())
    if len(one) != 200 * len(PRIMARY_BUDGETS) + 200 * len(SECONDARY_BUDGETS):
        raise RQ3ProtocolError(f"1B predictions incomplete: {len(one)}")
    primary_1b = [r for r in one if r["population"] == "primary_0_9"]
    secondary_1b = [r for r in one if r["population"] == "secondary_10_19"]
    primary_3b = load_saved_3b_primary()
    secondary_3b = load_saved_3b_secondary()
    for row in secondary_3b:
        row.pop("contributing_chunk_ids", None)
    timing_1b = [r for r in _load_jsonl(_timing_path()) if not r.get("warmup")]
    timing_3b = load_saved_3b_timing()
    if len(timing_1b) != 20 * len(TIMING_BUDGETS) * 5:
        raise RQ3ProtocolError("1B measured timing is incomplete")
    curve_1b = _curve(primary_1b, PRIMARY_BUDGETS)
    curve_3b = _curve(primary_3b, PRIMARY_BUDGETS)
    comparisons = []
    for budget in PRIMARY_BUDGETS:
        rows_3b = [r for r in primary_3b if int(r["requested_budget"]) == budget]
        rows_1b = [r for r in primary_1b if int(r["requested_budget"]) == budget]
        comparisons.append({"budget": budget, "accuracy_1b_minus_3b": _boot(_paired(rows_3b, rows_1b))})
    gain_512 = _boot(
        _gain_rows(
            [r for r in primary_1b if r["requested_budget"] == 512],
            [r for r in primary_1b if r["requested_budget"] == 16384],
            [r for r in primary_3b if r["requested_budget"] == 512],
            [r for r in primary_3b if r["requested_budget"] == 16384],
        )
    )
    secondary = []
    for budget in SECONDARY_BUDGETS:
        rows_3b = [r for r in secondary_3b if int(r["requested_budget"]) == budget]
        rows_1b = [r for r in secondary_1b if int(r["requested_budget"]) == budget]
        secondary.append(
            {
                "budget": budget,
                "label": "previously_used_same_patient_questions_10_19_not_an_untouched_holdout",
                "llama32_1b": _condition_summary(rows_1b),
                "llama32_3b": _condition_summary(rows_3b),
                "accuracy_1b_minus_3b": _boot(_paired(rows_3b, rows_1b)),
                "flips_1b_vs_3b": _flips(rows_3b, rows_1b),
            }
        )
    timing_summary = {"llama32_1b": _timing_summary(timing_1b), "llama32_3b": _timing_summary(timing_3b)}
    out = {
        "analysis_kind": "exploratory_rq3_same_family_model_scale",
        "confirmatory": False,
        "not_a_new_confirmation_set": True,
        "not_new_patient_generalization": True,
        "not_clinically_validated": True,
        "n_patient_clusters": 20,
        "interval_label": "diagnostic_95_only_20_patient_clusters",
        "bootstrap_seed": SEED,
        "bootstrap_repetitions": N_BOOT,
        "difference_definition": "accuracy_1b_minus_accuracy_3b",
        "primary_population": "questions_0_9_already_used_in_the_context_budget_sweeps",
        "primary_curves": {"llama32_1b": curve_1b, "llama32_3b": curve_3b},
        "primary_model_differences": comparisons,
        "gain_from_512_to_16384_1b_minus_3b": gain_512,
        "descriptive_highest_accuracy_budgets": {
            "llama32_1b": curve_1b["descriptive_highest_accuracy_budgets"],
            "llama32_3b": curve_3b["descriptive_highest_accuracy_budgets"],
            "differs": curve_1b["descriptive_highest_accuracy_budgets"] != curve_3b["descriptive_highest_accuracy_budgets"],
            "not_a_selected_operating_point": True,
        },
        "efficiency_from_dedicated_timing": {
            "llama32_1b": _efficiency(curve_1b, timing_summary["llama32_1b"]),
            "llama32_3b": _efficiency(curve_3b, timing_summary["llama32_3b"]),
        },
        "timing": timing_summary,
        "secondary_previously_used_questions_10_19": secondary,
        "technical_failures": {
            "llama32_1b_accuracy": sum(1 for r in one if r["technical_error"]),
            "llama32_1b_timing": sum(1 for r in _load_jsonl(_timing_path()) if r.get("technical_error")),
        },
        "tasks_2_3_accessed": False,
        "external_inference": False,
        "quality_aware_reranker_rerun": False,
    }
    atomic_write_json(_root() / "docs/planning/rq3_model_scale_sanitized_aggregates.json", out)
    return out


def close() -> None:
    exe = load_execution()
    exe["development_questions_authorized"] = False
    exe["heldout_questions_authorized"] = False
    exe["model_generation_authorized"] = False
    exe["scientific_execution_authorized"] = False
    exe["tasks_2_3_authorized"] = False
    exe["open_task2"] = False
    exe["open_task3"] = False
    exe["external_inference"] = False
    exe["status"] = "rq3_model_scale_closed"
    save_execution(exe)
