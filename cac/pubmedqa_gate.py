"""PubMedQA PQA-L metadata gate. Tokenizer accounting only. No inference."""

from __future__ import annotations

import hashlib
import json
import re
import statistics
from pathlib import Path
from typing import Any

from cac.template_fairness import FROZEN_DATE_STRING

EXPECTED_PQA_L = 1000
EXPECTED_SPLIT = 500
LABELS = ("yes", "no", "maybe")
THRESHOLDS = (512, 1024, 2048, 4096, 8192)
ADDED_BLOCK_TOKENS = 128
TEMPORAL_RE = re.compile(
    r"\b(before|after|prior|previously|earlier|later|year|years|month|months|19\d\d|20\d\d)\b",
    re.IGNORECASE,
)
NEUTRAL_SENTENCE = "The marble clock sits in the orchard."
IRRELEVANT_SENTENCE = "The garden book rests beside the copper lamp."
FORBIDDEN_REPORT_KEYS = {
    "QUESTION",
    "CONTEXTS",
    "LONG_ANSWER",
    "question",
    "context",
    "abstract",
    "pmid",
    "prompt",
    "document",
    "final_decision",
}


class PubMedQAGateError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_pqa_l(path: Path) -> dict:
    if not path.is_file():
        raise PubMedQAGateError("PQA-L file is missing")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise PubMedQAGateError("PQA-L file is not a mapping")
    return payload


def load_test_ids(path: Path) -> set[str]:
    if not path.is_file():
        raise PubMedQAGateError("official test identity file is missing")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise PubMedQAGateError("official test identity file is not a mapping")
    return set(payload)


def validate_population(records: dict) -> list[str]:
    errors = []
    if len(records) != EXPECTED_PQA_L:
        errors.append("population is not the 1000 expert items")
    if len(set(records)) != len(records):
        errors.append("duplicate identifiers")
    questions = []
    contexts = []
    for item in records.values():
        for field in ("QUESTION", "CONTEXTS", "LONG_ANSWER", "final_decision"):
            if field not in item or item[field] in (None, "", []):
                errors.append(f"missing_{field}")
                break
        else:
            if item["final_decision"] not in LABELS:
                errors.append("label outside yes/no/maybe")
            if not isinstance(item["CONTEXTS"], list):
                errors.append("context is not a list")
            questions.append(item["QUESTION"])
            contexts.append("\n".join(item["CONTEXTS"]))
    if len(questions) != len(set(questions)):
        errors.append("duplicate questions")
    if len(contexts) != len(set(contexts)):
        errors.append("duplicate contexts")
    return errors


def official_split(records: dict, test_ids: set[str]) -> tuple[list[str], list[str]]:
    confirmation = sorted(identifier for identifier in records if identifier in test_ids)
    development = sorted(identifier for identifier in records if identifier not in test_ids)
    if len(confirmation) != EXPECTED_SPLIT or len(development) != EXPECTED_SPLIT:
        raise PubMedQAGateError("official split is not 500 and 500")
    if set(confirmation) & set(development):
        raise PubMedQAGateError("split overlap")
    extra = test_ids - set(records)
    if extra:
        raise PubMedQAGateError("official test file names items outside PQA-L")
    return development, confirmation


def identity_hash(identifiers: list[str]) -> str:
    raw = "\n".join(identifiers).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def document_text(item: dict) -> str:
    return "\n".join(item["CONTEXTS"])


def _summary(values: list[int], thresholds: bool = False) -> dict:
    ordered = sorted(values)
    def pct(fraction: float) -> float:
        index = min(len(ordered) - 1, max(0, round(fraction * (len(ordered) - 1))))
        return ordered[index]
    summary = {
        "n": len(ordered),
        "min": ordered[0],
        "mean": round(sum(ordered) / len(ordered), 2),
        "p25": pct(0.25),
        "median": pct(0.50),
        "p75": pct(0.75),
        "p90": pct(0.90),
        "p95": pct(0.95),
        "max": ordered[-1],
    }
    if thresholds:
        summary["share_reaching"] = {
            str(threshold): round(sum(value >= threshold for value in ordered) / len(ordered), 4)
            for threshold in THRESHOLDS
        }
    return summary


def metadata(records: dict) -> dict:
    labels = {label: 0 for label in LABELS}
    sections = []
    characters = []
    temporal = 0
    for item in records.values():
        labels[item["final_decision"]] += 1
        sections.append(len(item["CONTEXTS"]))
        text = document_text(item)
        characters.append(len(text))
        temporal += int(bool(TEMPORAL_RE.search(text)))
    return {
        "n_items": len(records),
        "n_unique_identifiers": len(records),
        "label_counts": labels,
        "context_sections": _summary(sections),
        "character_lengths": _summary(characters),
        "items_with_temporal_language": temporal,
        "long_answer_present": sum(1 for item in records.values() if item.get("LONG_ANSWER")),
        "natural_contradiction_labels": False,
        "natural_staleness_labels": False,
        "evidence_spans": False,
        "section_headings_are_not_evidence_spans": True,
        "publication_year_present": all("YEAR" in item for item in records.values()),
        "original_context_excludes_conclusion": True,
        "staleness_included": False,
    }


def render_prompt(tokenizer, document: str, question: str) -> str:
    messages = [
        {
            "role": "system",
            "content": (
                "You are answering a research question using only the documents provided. "
                "Choose exactly one of yes, no, or maybe. "
                "Do not use information that is not in the documents. "
                "Reply with one word."
            ),
        },
        {
            "role": "user",
            "content": (
                "--------------BEGIN DOCUMENTS--------------\n"
                f"{document}\n"
                "--------------END DOCUMENTS--------------\n\n"
                f"Question:\n{question}\n\n"
                "Options:\nyes\nno\nmaybe\n\n"
                "Reply with one word: yes, no, or maybe."
            ),
        },
    ]
    return tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
        date_string=FROZEN_DATE_STRING,
    )


def tokenize_population(records: dict, tokenizers: dict[str, Any]) -> dict:
    per_model = {}
    id_rows = []
    for name, tokenizer in tokenizers.items():
        documents = []
        questions = []
        overheads = []
        totals = []
        encoded = []
        date_ok = 0
        for item in records.values():
            document = document_text(item)
            document_ids = tokenizer.encode(document, add_special_tokens=False)
            question_ids = tokenizer.encode(item["QUESTION"], add_special_tokens=False)
            prompt = render_prompt(tokenizer, document, item["QUESTION"])
            prompt_ids = tokenizer.encode(prompt, add_special_tokens=False)
            documents.append(len(document_ids))
            questions.append(len(question_ids))
            overheads.append(len(prompt_ids) - len(document_ids))
            totals.append(len(prompt_ids))
            encoded.append(document_ids)
            date_ok += int(prompt.count(f"Today Date: {FROZEN_DATE_STRING}") == 1)
        per_model[name] = {
            "document_tokens": _summary(documents, thresholds=True),
            "question_tokens": _summary(questions),
            "template_overhead_tokens": _summary(overheads),
            "total_prompt_tokens": _summary(totals),
            "frozen_date_present": date_ok == len(records),
        }
        id_rows.append(encoded)
    return {
        "document_token_ids_equal_across_models": all(row == id_rows[0] for row in id_rows[1:]),
        "added_block_tokens": ADDED_BLOCK_TOKENS,
        "long_context_budget_supported": per_model["llama32_3b"]["document_tokens"]["share_reaching"]["2048"] > 0.5,
        "models": per_model,
    }


def repeat_to_tokens(tokenizer, sentence: str, count: int) -> str:
    piece = sentence if sentence.startswith(" ") else " " + sentence
    built = ""
    while len(tokenizer.encode(built, add_special_tokens=False)) < count:
        built += piece
    ids = tokenizer.encode(built, add_special_tokens=False)[:count]
    return tokenizer.decode(ids)


def validate_manipulation(original: str, question: str, gold: str, conditions: dict[str, str], tokenizer) -> list[str]:
    errors = []
    if gold not in LABELS:
        errors.append("gold outside yes/no/maybe")
    lengths = {}
    for name, document in conditions.items():
        if original not in document:
            errors.append(f"{name} drops the original evidence")
        if gold in document.lower().split() and gold not in original.lower().split():
            errors.append(f"{name} introduces the gold label")
        lengths[name] = len(tokenizer.encode(document, add_special_tokens=False))
        if "LONG_ANSWER" in document:
            errors.append(f"{name} includes a long-answer marker")
    compared = [lengths[name] for name in ("neutral", "contradiction", "irrelevant", "evidence_late") if name in lengths]
    if compared and len(set(compared)) != 1:
        errors.append("compared conditions are not the same document length")
    if "contradiction" in conditions:
        added = conditions["contradiction"].replace(original, "", 1)
        if original in added:
            errors.append("contradiction addition still contains the original evidence")
        if not added.strip():
            errors.append("contradiction addition is empty")
        if gold in added.lower().split():
            errors.append("contradiction addition states the gold label")
    if "irrelevant" in conditions and "neutral" in conditions:
        if conditions["irrelevant"] == conditions["neutral"]:
            errors.append("irrelevant text matches the neutral filler")
    return errors


def assert_public(report: dict) -> None:
    def walk(value: Any, key: str | None = None) -> None:
        if key in FORBIDDEN_REPORT_KEYS:
            raise PubMedQAGateError("public report contains a protected field")
        if isinstance(value, dict):
            for child_key, child in value.items():
                walk(child, str(child_key))
        elif isinstance(value, list):
            for child in value:
                walk(child)
        elif isinstance(value, str) and len(value) > 180 and key not in {"file_sha256", "tokenizer_sha256", "development_identity_sha256", "confirmation_identity_sha256"}:
            raise PubMedQAGateError("public report contains a long string")

    walk(report)


def assert_inference_disabled(config: dict) -> None:
    flags = (
        "inference_authorized",
        "scientific_execution_authorized",
        "development_inference_authorized",
        "confirmation_inference_authorized",
        "model_weight_loading_authorized",
        "ehrnoteqa_access_authorized",
        "mimic_access_authorized",
    )
    if any(config.get(flag) is True for flag in flags):
        raise PubMedQAGateError("an execution flag is enabled")
    if config.get("stage_authorized") != "P0":
        raise PubMedQAGateError("only stage P0 is authorized")
