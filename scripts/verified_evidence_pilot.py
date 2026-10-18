"""Build and run the frozen 20-item verified-evidence explanation pilot.

Protected card text stays under artifacts/verified_evidence_pilot/.
"""

from __future__ import annotations

import argparse
import csv
import gc
import hashlib
import json
import random
import time
from collections import Counter
from pathlib import Path

from transformers import AutoTokenizer

from cac.synthetic_explanation import atomic_json, call_identity, call_is_verified, write_call_unless_verified
from cac.template_fairness import FROZEN_DATE_STRING, canonical_message, render_native
from cac.verified_evidence_pilot import (
    BLOCKED_FAMILIES,
    BUDGET,
    CONDITIONS,
    PILOT_SEED,
    TIMING_MANIPULATION,
    TIMING_REPEATS,
    TIMING_WARMUPS,
    assert_frozen_identity,
    assert_public_pilot,
    build_control,
    build_dispersion,
    build_irrelevance,
    build_lure,
    build_position_late,
    build_redundancy,
    content_words,
    evidence_prefix_ok,
    explanation_signal,
    holm,
    identity_sha256,
    overlap_count,
    paired_flips,
    roundtrip,
    same_patient,
    validate_item,
    windows_from_record,
)

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "artifacts" / "oracle_evidence_review"
STATE = ROOT / "artifacts" / "verified_evidence_pilot"
CALLS = STATE / "calls"
DATA = ROOT / "inspection" / "LongHealth" / "data" / "benchmark_v5.json"
SPANS = ROOT / "inspection" / "LongHealth" / "data" / "answer_locations.csv"
PROTOCOL = ROOT / "docs" / "protocols" / "VERIFIED_EVIDENCE_EXPLANATION_PILOT_v1.md"
CONFIG = ROOT / "configs" / "verified_evidence_pilot_v1.json"
CANONICAL = "llama32_3b"
MODELS = {
    "llama32_1b": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-1B-Instruct-mlx-4bit",
    "llama32_3b": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-3B-Instruct-mlx-4bit",
    "llama31_8b": ROOT / "artifacts" / "models" / "meta-llama-Llama-3.1-8B-Instruct-mlx-4bit",
}
FINGERPRINTS = {
    "llama32_1b": {
        "revision": "9213176726f574b556790deb65791e0c5aa438b6",
        "files": {
            "config.json": "44606383117cdb27a71cd6e47bd3c0c61dbe0aab2c42c7c9402d1cc7264f1160",
            "tokenizer.json": "6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b",
            "model.safetensors": "69dedb12a33e97738dc79622fb4bb79d55b5ea7557f9e2181b18c9791a84f877",
        },
    },
    "llama32_3b": {
        "revision": "0cb88a4f764b7a12671c53f0838cd831a0843b95",
        "files": {
            "config.json": "044d0f298f5ea8503143b32af701d3b8f8f68dd20fa7edac560ebf52284f4c2a",
            "tokenizer.json": "6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b",
            "model.safetensors": "69111688464f655efd55cd444df44ecd265ac4c2d27d9d77741c53f141f3c395",
        },
    },
    "llama31_8b": {
        "revision": "0e9e39f249a16976918f6564b8830bc894c89659",
        "files": {
            "config.json": "c04abd4ff9e86be6468d19a40a217360b2a2e59c987e30e8fd9c32f0031fc040",
            "model.safetensors": "fe36d962309a5c379bc203996f56a6dde228652d0bb3ed78d4bf60dc9ea7da6c",
        },
    },
}


def _sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sha_text(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_fingerprints() -> dict:
    checked = {}
    for model_id, spec in FINGERPRINTS.items():
        folder = MODELS[model_id]
        if not folder.is_dir():
            raise RuntimeError(f"missing local model: {model_id}")
        files = {}
        for name, expected in spec["files"].items():
            observed = _sha_file(folder / name)
            if observed != expected:
                raise RuntimeError(f"fingerprint mismatch: {model_id} {name}")
            files[name] = observed
        checked[model_id] = {"revision": spec["revision"], "files": files}
    return checked


def _load_inputs() -> tuple[dict, dict, dict]:
    annotations = json.loads((REVIEW / "final_annotations.json").read_text(encoding="utf-8"))
    assert_frozen_identity(annotations)
    mapping = {row["card_id"]: row for row in json.loads((REVIEW / "mapping.json").read_text(encoding="utf-8")) if row["card_id"] in set(annotations)}
    cards = {row["card_id"]: row for row in json.loads((REVIEW / "cards.json").read_text(encoding="utf-8")) if row["card_id"] in mapping}
    return annotations, mapping, cards


def _selected_questions(mapping: dict) -> dict[str, set[int]]:
    chosen: dict[str, set[int]] = {}
    for card_id in identity_cards():
        row = mapping[card_id]
        chosen.setdefault(row["patient_id"], set()).add(int(row["question_no"]))
    return chosen


def identity_cards() -> tuple[str, ...]:
    payload = json.loads(CONFIG.read_text(encoding="utf-8"))
    return tuple(payload["frozen_card_ids"])


def _load_records(mapping: dict) -> dict:
    needed = _selected_questions(mapping)
    dataset = json.loads(DATA.read_text(encoding="utf-8"))
    records = {}
    for patient_id, questions in needed.items():
        patient = dataset[patient_id]
        texts = patient["texts"]
        kept = [item for item in patient.get("questions") or [] if int(item["No"]) in questions]
        records[patient_id] = {"texts": texts, "questions": {int(item["No"]): item for item in kept}}
    del dataset
    return records


def _span_rows(mapping: dict) -> dict[tuple[str, int], list[dict]]:
    needed = {(mapping[card_id]["patient_id"], int(mapping[card_id]["question_no"])) for card_id in identity_cards()}
    grouped: dict[tuple[str, int], list[dict]] = {}
    with SPANS.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            key = (row["patient_id"], int(row["question_id"]))
            if key in needed:
                grouped.setdefault(key, []).append(row)
    return grouped


def _record_text(texts: dict[str, str]) -> tuple[str, dict[str, int]]:
    parts = []
    origins = {}
    cursor = 0
    for text_id in sorted(texts):
        if parts:
            parts.append("\n")
            cursor += 1
        origins[text_id] = cursor
        parts.append(texts[text_id])
        cursor += len(texts[text_id])
    return "".join(parts), origins


def _join_evidence(tokenizer, segments: list[list[int]], record_ids: list[int], exacts: list[str], card_id: str) -> list[int]:
    direct: list[int] = []
    for segment in segments:
        direct.extend(segment)
    if roundtrip(tokenizer, direct) and all(snippet in tokenizer.decode(direct) for snippet in exacts):
        return direct
    bridges = []
    seen = set()
    for token_id in record_ids:
        if token_id in seen:
            continue
        seen.add(token_id)
        if not roundtrip(tokenizer, [token_id]):
            continue
        text = tokenizer.decode([token_id])
        if text and text.strip() == "":
            bridges.append((len(text), token_id))
    for _length, token_id in sorted(bridges):
        joined: list[int] = []
        for index, segment in enumerate(segments):
            if index:
                joined.append(token_id)
            joined.extend(segment)
        decoded = tokenizer.decode(joined)
        if roundtrip(tokenizer, joined) and all(snippet in decoded for snippet in exacts):
            return joined
    raise RuntimeError(f"{card_id}: evidence segments do not join")


def _evidence_segments(tokenizer, record: str, origins: dict[str, int], spans: list[dict], card: dict) -> tuple[list[int], set[int], list[str]]:
    encoding = tokenizer(record, add_special_tokens=False, return_offsets_mapping=True)
    offsets = encoding["offset_mapping"]
    token_ids = encoding["input_ids"]
    exacts = []
    indexes: set[int] = set()
    segments = []
    ordered = sorted(spans, key=lambda row: (row["text_id"], int(row["answer_start"]), int(row["answer_end"])))
    for row in ordered:
        local_start = int(row["answer_start"]) - int(row["text_start"])
        local_end = int(row["answer_end"]) - int(row["text_start"])
        base = origins[row["text_id"]]
        start, end = base + local_start, base + local_end
        snippet = record[start:end]
        if not snippet:
            raise RuntimeError(f"{card['card_id']}: empty evidence span")
        exacts.append(snippet)
        covered = [index for index, (left, right) in enumerate(offsets) if right > left and not (right <= start or left >= end)]
        if not covered or covered[-1] - covered[0] + 1 != len(covered):
            raise RuntimeError(f"{card['card_id']}: evidence is not one token span")
        segment = token_ids[covered[0] : covered[-1] + 1]
        if snippet not in tokenizer.decode(segment) or not roundtrip(tokenizer, segment):
            raise RuntimeError(f"{card['card_id']}: evidence tokens changed")
        segments.append(segment)
        indexes.update(covered)
    joined = _join_evidence(tokenizer, segments, token_ids, exacts, card["card_id"])
    block_exacts = [block["exact"] for block in card["blocks"]]
    if block_exacts != exacts:
        raise RuntimeError(f"{card['card_id']}: reviewed span identity mismatch")
    return joined, indexes, exacts


def _annotate(windows: list[dict], question: str, choices: dict[str, str], gold: str, evidence_text: str, patient_id: str) -> list[dict]:
    question_vocab = content_words(question)
    needles = []
    for letter, text in choices.items():
        cleaned = text.strip()
        if letter == gold or len(cleaned) < 4:
            continue
        if cleaned.lower() in evidence_text.lower():
            continue
        needles.append(cleaned)
    annotated = []
    for window in windows:
        wrong = [needle for needle in needles if needle.lower() in window["text"].lower()]
        annotated.append(
            {
                **window,
                "patient_id": patient_id,
                "question_overlap": overlap_count(window["text"], question_vocab),
                "wrong_choice_overlap": len(wrong),
                "contains_wrong_choice": bool(wrong),
                "lure_needles": wrong,
            }
        )
    return annotated


def _prompt_ok(tokenizer, ids: list[int], question: str, choices: dict[str, str]) -> bool:
    document = tokenizer.decode(ids)
    message = canonical_message(document=document, question=question, choices=choices)
    prompt = render_native(tokenizer, message)
    prompt_ids = tokenizer.encode(prompt, add_special_tokens=False)
    width = len(ids)
    return any(prompt_ids[index : index + width] == ids for index in range(0, len(prompt_ids) - width + 1))


def _stabilize(tokenizer, ids: list[int], evidence: list[int], question: str, choices: dict[str, str]) -> list[int] | None:
    def acceptable(candidate: list[int]) -> bool:
        return evidence_prefix_ok(candidate, evidence) and roundtrip(tokenizer, candidate) and _prompt_ok(tokenizer, candidate, question, choices)

    if acceptable(ids):
        return ids
    for pos in range(len(evidence), len(ids) - 1):
        trial = list(ids)
        trial[pos], trial[-1] = trial[-1], trial[pos]
        if acceptable(trial):
            return trial
    return None


def _gold_letter(question: dict) -> str:
    correct = str(question["correct"]).strip()
    matches = [letter for letter, key in zip("ABCDE", ("answer_a", "answer_b", "answer_c", "answer_d", "answer_e")) if str(question[key]).strip() == correct]
    if len(matches) != 1:
        raise RuntimeError("gold letter is not unique")
    return matches[0]


def build_packet(tokenizer) -> dict:
    _annotations, mapping, cards = _load_inputs()
    records = _load_records(mapping)
    span_rows = _span_rows(mapping)
    items = []
    exclusions = {name: Counter() for name in CONDITIONS}
    for card_id in identity_cards():
        mapped = mapping[card_id]
        card = cards[card_id]
        patient_id = mapped["patient_id"]
        question_no = int(mapped["question_no"])
        question = records[patient_id]["questions"][question_no]
        choices = {letter: question[f"answer_{letter.lower()}"] for letter in "ABCDE"}
        gold = _gold_letter(question)
        record, origins = _record_text(records[patient_id]["texts"])
        evidence, indexes, exacts = _evidence_segments(tokenizer, record, origins, span_rows[(patient_id, question_no)], card)
        encoding = tokenizer(record, add_special_tokens=False, return_offsets_mapping=True)
        windows = windows_from_record(tokenizer, encoding["input_ids"], indexes)
        windows = _annotate(windows, question["question"], choices, gold, tokenizer.decode(evidence), patient_id)
        if not same_patient(windows, patient_id):
            raise RuntimeError(f"{card_id}: mixed-patient filler")
        control = build_control(tokenizer, evidence, windows)
        if control is None:
            raise RuntimeError(f"{card_id}: control cannot fill {BUDGET} real tokens")
        control = _stabilize(tokenizer, control, evidence, question["question"], choices)
        if control is None:
            raise RuntimeError(f"{card_id}: control document is not a prompt span")
        built = {
            "evidence_focused_control": control,
            "irrelevance": build_irrelevance(tokenizer, evidence, windows, control),
            "redundancy": build_redundancy(tokenizer, evidence, windows, control),
            "lexical_lure": build_lure(tokenizer, evidence, windows, control),
        }
        late = build_position_late(tokenizer, control, evidence)
        built["position_late"] = None if late is None else late[0]
        built["dispersion"] = build_dispersion(tokenizer, control, evidence)
        reasons = validate_item(
            {key: value for key, value in built.items() if value is not None},
            evidence,
            exact_strings=exacts,
            decode=tokenizer.decode,
        )
        lure = built.get("lexical_lure")
        if lure is not None:
            lure_text = tokenizer.decode(lure)
            control_text = tokenizer.decode(control)
            needles = sorted({needle for window in windows for needle in window.get("lure_needles", [])})
            if not any(needle.lower() in lure_text.lower() and needle.lower() not in control_text.lower() for needle in needles):
                reasons["lexical_lure"] = "lure_text_absent"
                built["lexical_lure"] = None
        for name in CONDITIONS:
            if name in reasons or built.get(name) is None:
                exclusions[name][reasons.get(name, "not_built")] += 1
                built[name] = None
            elif not _prompt_ok(tokenizer, built[name], question["question"], choices):
                exclusions[name]["prompt_span_failed"] += 1
                built[name] = None
        if built["evidence_focused_control"] is None:
            raise RuntimeError(f"{card_id}: control failed validation")
        items.append(
            {
                "card_id": card_id,
                "patient_id": patient_id,
                "question_no": question_no,
                "question": question["question"],
                "choices": choices,
                "gold": gold,
                "evidence_token_ids": evidence,
                "exact_character_count": sum(len(text) for text in exacts),
                "conditions": {name: ids for name, ids in built.items() if ids is not None},
            }
        )
    return {"items": items, "exclusions": {name: dict(counter) for name, counter in exclusions.items()}}


def _other_tokenizers() -> dict:
    return {model_id: AutoTokenizer.from_pretrained(path, local_files_only=True) for model_id, path in MODELS.items() if model_id != CANONICAL}


def assert_cross_tokenizer(packet: dict, tokenizers: dict) -> None:
    canonical = AutoTokenizer.from_pretrained(MODELS[CANONICAL], local_files_only=True)
    for item in packet["items"]:
        for name, ids in item["conditions"].items():
            text = canonical.decode(ids)
            for model_id, tokenizer in tokenizers.items():
                other = tokenizer.encode(text, add_special_tokens=False)
                if other != ids or not _prompt_ok(tokenizer, ids, item["question"], item["choices"]):
                    raise RuntimeError(f"document-token identity failed for {item['card_id']} {name} {model_id}")


def prepare() -> dict:
    freeze = {
        "protocol_sha256": _sha_text(PROTOCOL),
        "config_sha256": _sha_text(CONFIG),
        "identity_sha256": identity_sha256(identity_cards()),
        "budget": BUDGET,
        "blocked_families": list(BLOCKED_FAMILIES),
    }
    atomic_json(STATE / "freeze.json", freeze)
    tokenizer = AutoTokenizer.from_pretrained(MODELS[CANONICAL], local_files_only=True)
    packet = build_packet(tokenizer)
    assert_cross_tokenizer(packet, _other_tokenizers())
    atomic_json(STATE / "packet.json", packet)
    summary = {
        "n_items": len(packet["items"]),
        "identity_sha256": freeze["identity_sha256"],
        "protocol_sha256": freeze["protocol_sha256"],
        "config_sha256_before_inference": freeze["config_sha256"],
        "validated": {name: sum(1 for item in packet["items"] if name in item["conditions"]) for name in CONDITIONS},
        "exclusions": packet["exclusions"],
        "blocked_families": list(BLOCKED_FAMILIES),
        "document_token_ids_equal": True,
        "budget": BUDGET,
    }
    assert_public_pilot(summary)
    atomic_json(ROOT / "docs" / "planning" / "verified_evidence_pilot_validation.json", summary)
    print("PREPARED", summary["n_items"], json.dumps(summary["validated"]), flush=True)
    return summary


def _generate(model, tokenizer, item: dict, condition_id: str) -> dict:
    import mlx.core as mx
    from mlx_lm.generate import stream_generate
    from mlx_lm.sample_utils import make_sampler

    from cac.parse import parse_letter

    ids = item["conditions"][condition_id]
    document = tokenizer.decode(ids)
    message = canonical_message(document=document, question=item["question"], choices=item["choices"])
    prompt = render_native(tokenizer, message)
    prompt_ids = tokenizer.encode(prompt, add_special_tokens=False)
    present = any(prompt_ids[index : index + len(ids)] == ids for index in range(0, len(prompt_ids) - len(ids) + 1))
    try:
        mx.reset_peak_memory()
    except Exception:
        mx.metal.reset_peak_memory()
    sampler = make_sampler(temp=0.0, top_p=0.0)
    started = time.perf_counter()
    pieces = []
    finish = None
    for response in stream_generate(model, tokenizer, prompt, max_tokens=64, sampler=sampler):
        pieces.append(response.text)
        finish = getattr(response, "finish_reason", None)
    elapsed = time.perf_counter() - started
    completion = "".join(pieces)
    letter, status = parse_letter(completion)
    return {
        "completed": True,
        "error": None,
        "requested_document_tokens": BUDGET,
        "document_ids_present_in_prompt": present,
        "prompt_overhead_tokens": len(prompt_ids) - len(ids) if present else None,
        "generated_tokens": len(tokenizer.encode(completion, add_special_tokens=False)),
        "parsed_answer": letter,
        "parser_status": status,
        "correct": letter == item["gold"] if letter else False,
        "latency_seconds": round(elapsed, 4),
        "peak_metal_gb": round(mx.get_peak_memory() / (1024**3), 4),
        "finish_reason": finish,
        "silent_truncation": (not present) or finish == "length",
    }


def _call_path(model_id: str, card_id: str, condition_id: str) -> Path:
    return CALLS / f"{model_id}__{card_id}__{condition_id}.json"


def _identity(model_id: str, item: dict, condition_id: str) -> str:
    return call_identity(
        model_id,
        {
            "condition_id": f"{item['card_id']}__{condition_id}",
            "seed": PILOT_SEED,
            "gold": item["gold"],
            "requested_document_tokens": BUDGET,
            "document_token_ids": item["conditions"][condition_id],
        },
    )


def run_accuracy(packet: dict) -> int:
    from mlx_lm import load

    written = 0
    for model_id, path in MODELS.items():
        model, tokenizer = load(str(path))
        for item in packet["items"]:
            for condition_id in CONDITIONS:
                if condition_id not in item["conditions"]:
                    continue
                destination = _call_path(model_id, item["card_id"], condition_id)
                identity = _identity(model_id, item, condition_id)
                if destination.is_file() and call_is_verified(json.loads(destination.read_text(encoding="utf-8")), identity):
                    continue
                row = _generate(model, tokenizer, item, condition_id)
                payload = {
                    **row,
                    "identity": identity,
                    "model_id": model_id,
                    "card_id": item["card_id"],
                    "condition_id": condition_id,
                    "gold": item["gold"],
                }
                if row["silent_truncation"]:
                    raise RuntimeError(f"silent truncation: {model_id} {item['card_id']} {condition_id}")
                write_call_unless_verified(destination, payload, identity)
                written += 1
                print(f"DONE {model_id} {item['card_id']} {condition_id}", flush=True)
        del model
        gc.collect()
        try:
            import mlx.core as mx

            mx.clear_cache()
        except Exception:
            pass
    return written


def run_timing(packet: dict) -> dict:
    from mlx_lm import load

    item = next(row for row in packet["items"] if TIMING_MANIPULATION in row["conditions"])
    rows = []
    for model_id, path in MODELS.items():
        model, tokenizer = load(str(path))
        for condition_id in ("evidence_focused_control", TIMING_MANIPULATION):
            for repeat in range(TIMING_WARMUPS + TIMING_REPEATS):
                measured = _generate(model, tokenizer, item, condition_id)
                if repeat >= TIMING_WARMUPS:
                    rows.append({"model_id": model_id, "condition_id": condition_id, "latency_seconds": measured["latency_seconds"], "peak_metal_gb": measured["peak_metal_gb"]})
        del model
        gc.collect()
    summary = {"item_count": 1, "warmups_discarded": TIMING_WARMUPS, "measured_repeats": TIMING_REPEATS, "rows": rows}
    atomic_json(STATE / "timing.json", summary)
    return summary


def _bootstrap(control: list[bool], other: list[bool]) -> list[float] | None:
    if not control:
        return None
    rng = random.Random(PILOT_SEED)
    count = len(control)
    diffs = []
    for _ in range(10000):
        indexes = [rng.randrange(count) for _ in range(count)]
        diffs.append(sum(other[index] for index in indexes) / count - sum(control[index] for index in indexes) / count)
    diffs.sort()
    return [round(diffs[250], 4), round(diffs[9749], 4)]


def analyze(packet: dict, timing: dict | None) -> dict:
    calls = []
    for path in sorted(CALLS.glob("*.json")):
        calls.append(json.loads(path.read_text(encoding="utf-8")))
    by_model = {}
    p_values = []
    for model_id in MODELS:
        rows = [row for row in calls if row["model_id"] == model_id and row["condition_id"] in CONDITIONS]
        by_condition = {}
        control_rows = {row["card_id"]: row for row in rows if row["condition_id"] == "evidence_focused_control"}
        for condition_id in CONDITIONS:
            selected = [row for row in rows if row["condition_id"] == condition_id and row["card_id"] in control_rows]
            correct = sum(1 for row in selected if row["correct"])
            by_condition[condition_id] = {
                "n": len(selected),
                "n_correct": correct,
                "accuracy": round(correct / len(selected), 4) if selected else None,
                "invalid": sum(1 for row in selected if row["parser_status"] != "valid"),
            }
        contrasts = {}
        for condition_id in CONDITIONS:
            if condition_id == "evidence_focused_control":
                continue
            paired = [row for row in rows if row["condition_id"] == condition_id and row["card_id"] in control_rows]
            if not paired:
                continue
            left = [control_rows[row["card_id"]]["correct"] for row in paired]
            right = [row["correct"] for row in paired]
            left_valid = [control_rows[row["card_id"]]["parser_status"] == "valid" for row in paired]
            right_valid = [row["parser_status"] == "valid" for row in paired]
            flips = paired_flips(left, right, left_valid, right_valid)
            flips["interval_95"] = _bootstrap(left, right)
            contrasts[condition_id] = flips
            if flips["p_unadjusted"] is not None:
                p_values.append((f"{model_id}:{condition_id}", flips["p_unadjusted"]))
        by_model[model_id] = {"accuracy": by_condition, "contrasts": contrasts}
    signals = {}
    for condition_id in CONDITIONS:
        if condition_id == "evidence_focused_control":
            continue
        differences = {}
        valid_flip = False
        for model_id, payload in by_model.items():
            contrast = payload["contrasts"].get(condition_id)
            if contrast is None:
                continue
            differences[model_id] = contrast["accuracy_difference"]
            content_flips = contrast["correct_to_incorrect"] + contrast["incorrect_to_correct"]
            if content_flips > contrast["invalid_answer_changes"]:
                valid_flip = True
        present = condition_id in {name for item in packet["items"] for name in item["conditions"]}
        signals[condition_id] = explanation_signal(differences, valid_flip, True, present)
    agreement = []
    card_ids = [item["card_id"] for item in packet["items"]]
    for condition_id in CONDITIONS:
        same = 0
        comparable = 0
        for card_id in card_ids:
            letters = [row["parsed_answer"] for row in calls if row["card_id"] == card_id and row["condition_id"] == condition_id]
            if len(letters) == 3:
                comparable += 1
                same += int(len(set(letters)) == 1)
        agreement.append({"condition_id": condition_id, "n": comparable, "exact_agreement": same})
    public = {
        "n_items": len(packet["items"]),
        "n_calls": len(calls),
        "identity_sha256": identity_sha256(identity_cards()),
        "models": by_model,
        "holm": holm(p_values),
        "signals": signals,
        "cross_model_exact_agreement": agreement,
        "timing": timing,
        "blocked_families": list(BLOCKED_FAMILIES),
        "scope": "exploratory 20-item usable-evidence pilot",
    }
    assert_public_pilot(public)
    atomic_json(ROOT / "docs" / "planning" / "verified_evidence_pilot_results.json", public)
    print("CALLS", len(calls), flush=True)
    return public


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--analyze-only", action="store_true")
    parser.add_argument("--skip-timing", action="store_true")
    args = parser.parse_args()
    if args.analyze_only:
        packet = json.loads((STATE / "packet.json").read_text(encoding="utf-8"))
        timing = json.loads((STATE / "timing.json").read_text(encoding="utf-8")) if (STATE / "timing.json").is_file() else None
        analyze(packet, timing)
        return
    summary = prepare()
    if args.prepare_only:
        return
    fingerprints = verify_fingerprints()
    atomic_json(STATE / "fingerprints.json", fingerprints)
    if _sha_text(PROTOCOL) != summary["protocol_sha256"]:
        raise RuntimeError("protocol changed after the freeze")
    packet = json.loads((STATE / "packet.json").read_text(encoding="utf-8"))
    run_accuracy(packet)
    timing = None if args.skip_timing else run_timing(packet)
    analyze(packet, timing)


if __name__ == "__main__":
    main()
