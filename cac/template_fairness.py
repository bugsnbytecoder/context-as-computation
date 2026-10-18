"""Native chat-template fairness audit. Render only. No inference."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from cac.prompts import LLAMA_SYSTEM_PROMPT, LLAMA_USER_TEMPLATE

FROZEN_DATE_STRING = "26 Jul 2024"
DECISION_FROZEN = "native_template_fairness_frozen"
DECISION_CONDITIONAL = "native_template_fairness_conditional"
DECISION_FAILED = "native_template_fairness_failed"

RULE = (
    "Each model uses its official native chat template. The semantic message content "
    "stays identical across models. Tools, a changing date, environment metadata, and "
    "optional features stay off. Document-context token IDs stay identical when the "
    "tokenizers allow it. Wrapper tokens may differ. A frozen date string of "
    f"{FROZEN_DATE_STRING} disables the template's changing date."
)


def canonical_message(*, document: str, question: str, choices: dict[str, str]) -> dict:
    return {
        "system_instruction": LLAMA_SYSTEM_PROMPT,
        "task_instruction": "Answer using only the documents provided. Choose one of A, B, C, D, or E.",
        "document": document,
        "question": question,
        "choices": {key: choices[key] for key in "ABCDE"},
        "answer_format": "The correct answer is X: <option text>",
        "tools": None,
        "dynamic_date": None,
        "model_name": None,
        "dataset_name": None,
        "model_specific_guidance": None,
    }


def canonical_hash(message: dict) -> str:
    raw = json.dumps(message, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def user_text(message: dict) -> str:
    choices = message["choices"]
    return LLAMA_USER_TEMPLATE.format(
        documents=message["document"],
        question=message["question"],
        answer_a=choices["A"],
        answer_b=choices["B"],
        answer_c=choices["C"],
        answer_d=choices["D"],
        answer_e=choices["E"],
    )


def messages_for(message: dict) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": message["system_instruction"]},
        {"role": "user", "content": user_text(message)},
    ]


def render_native(tokenizer, message: dict) -> str:
    """Render with tools unset and the date pinned to the template fallback."""
    return tokenizer.apply_chat_template(
        messages_for(message),
        tokenize=False,
        add_generation_prompt=True,
        date_string=FROZEN_DATE_STRING,
    )


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _span_present(tokenizer, prompt: str, document: str) -> bool:
    prompt_ids = tokenizer.encode(prompt, add_special_tokens=False)
    doc_ids = tokenizer.encode(document, add_special_tokens=False)
    if not doc_ids:
        return False
    return any(prompt_ids[i : i + len(doc_ids)] == doc_ids for i in range(len(prompt_ids) - len(doc_ids) + 1))


def audit_render(tokenizer, message: dict) -> dict:
    prompt = render_native(tokenizer, message)
    template = tokenizer.chat_template or ""
    prompt_ids = tokenizer.encode(prompt, add_special_tokens=False)
    doc_ids = tokenizer.encode(message["document"], add_special_tokens=False)
    user = user_text(message)
    choices_once = all(prompt.count(f"{letter}: {text}") == 1 for letter, text in message["choices"].items())
    return {
        "rendered_prompt_sha256": _sha(prompt),
        "template_sha256": _sha(template),
        "total_prompt_tokens": len(prompt_ids),
        "document_tokens": len(doc_ids),
        "overhead_tokens": len(prompt_ids) - len(doc_ids),
        "bos_token_id": tokenizer.bos_token_id,
        "eos_token_id": tokenizer.eos_token_id,
        "eot_present": "<|eot_id|>" in prompt,
        "header_structure": ["system", "user", "assistant"],
        "generation_marker_present": "<|start_header_id|>assistant<|end_header_id|>" in prompt,
        "document_once": prompt.count(message["document"]) == 1,
        "question_once": prompt.count(message["question"]) == 1,
        "choices_once": choices_once,
        "user_instruction_once": prompt.count(user.strip()) == 1,
        "document_token_ids_unchanged": _span_present(tokenizer, prompt, message["document"]),
        "cutting_knowledge_date_count": prompt.count("Cutting Knowledge Date: December 2023"),
        "frozen_today_date_count": prompt.count(f"Today Date: {FROZEN_DATE_STRING}"),
        "changing_date_injected": "strftime_now" in prompt or "28 Sep 2026" in prompt,
        "tool_text_injected": "ipython" in prompt or "function call" in prompt,
        "environment_injected": "Environment:" in prompt,
        "model_name_injected": "Llama" in prompt,
        "dataset_name_injected": "LongHealth" in prompt or "benchmark" in prompt.lower(),
    }


def decide(audits: dict[str, dict], document_ids: dict[str, list[int]]) -> str:
    rows = list(audits.values())
    if not rows:
        return DECISION_FAILED
    if any(
        row["tool_text_injected"]
        or row["environment_injected"]
        or row["changing_date_injected"]
        or row["model_name_injected"]
        or row["dataset_name_injected"]
        for row in rows
    ):
        return DECISION_FAILED
    if any(not row["document_once"] or not row["question_once"] or not row["choices_once"] for row in rows):
        return DECISION_FAILED
    if any(not row["generation_marker_present"] for row in rows):
        return DECISION_FAILED
    if any(row["frozen_today_date_count"] != 1 or row["cutting_knowledge_date_count"] != 1 for row in rows):
        return DECISION_FAILED
    id_rows = list(document_ids.values())
    if any(ids != id_rows[0] for ids in id_rows[1:]):
        return DECISION_FAILED
    templates = {row["template_sha256"] for row in rows}
    renders = {row["rendered_prompt_sha256"] for row in rows}
    if len(templates) > 1 and len(renders) == 1:
        return DECISION_FROZEN
    if len(renders) == 1 and len(templates) == 1:
        return DECISION_FROZEN
    if len(renders) > 1:
        return DECISION_CONDITIONAL
    return DECISION_FROZEN


def audit_local_models(model_paths: dict[str, Path], message: dict) -> dict:
    from transformers import AutoTokenizer

    audits = {}
    doc_ids = {}
    for name, path in model_paths.items():
        tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
        audits[name] = audit_render(tokenizer, message)
        doc_ids[name] = list(tokenizer.encode(message["document"], add_special_tokens=False))
    return {
        "canonical_sha256": canonical_hash(message),
        "frozen_date_string": FROZEN_DATE_STRING,
        "tools_passed": False,
        "decoding": {"temperature": 0, "sampling": False, "max_new_tokens": 64},
        "decision": decide(audits, doc_ids),
        "rule": RULE,
        "models": audits,
        "document_token_ids_equal": all(ids == next(iter(doc_ids.values())) for ids in doc_ids.values()),
    }
