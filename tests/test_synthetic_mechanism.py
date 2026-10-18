import json
from pathlib import Path

from transformers import AutoTokenizer

from cac.synthetic_explanation import call_identity, write_call_unless_verified
from cac.synthetic_mechanism import (
    SEED,
    classify_signal,
    generate_specs,
    symbolic_letter,
    validate_benchmark,
    build_conditions,
)
from cac.template_fairness import canonical_hash, canonical_message

ROOT = Path(__file__).resolve().parents[1]


def test_specs_are_balanced_deterministic_and_symbolic():
    first = generate_specs()
    second = generate_specs()
    assert first == second
    assert first["seed"] == SEED
    items = first["items"]
    assert len(items) == 60
    assert {item["family"] for item in items if item["family"] == "single_fact"} 
    families = {}
    letters = {}
    for item in items:
        families[item["family"]] = families.get(item["family"], 0) + 1
        letters[item["gold"]] = letters.get(item["gold"], 0) + 1
        assert symbolic_letter(item) == item["gold"]
        assert item["choices"][item["gold"]].lower() not in item["question"].lower()
    assert families == {"single_fact": 20, "temporal": 20, "composition": 20}
    assert letters == {letter: 12 for letter in "ABCDE"}


def test_documents_isolate_evidence_and_reject_clinical_text():
    tokenizer = AutoTokenizer.from_pretrained(
        ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-3B-Instruct-mlx-4bit",
        local_files_only=True,
    )
    packet = build_conditions(tokenizer)
    assert validate_benchmark(tokenizer, packet) == []
    again = build_conditions(tokenizer)
    assert [item["conditions"] for item in packet["items"]] == [item["conditions"] for item in again["items"]]


def test_prompt_identity_and_resume(tmp_path: Path):
    tokenizer = AutoTokenizer.from_pretrained(
        ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-1B-Instruct-mlx-4bit",
        local_files_only=True,
    )
    other = AutoTokenizer.from_pretrained(
        ROOT / "artifacts" / "models" / "meta-llama-Llama-3.2-3B-Instruct-mlx-4bit",
        local_files_only=True,
    )
    spec = generate_specs()["items"][0]
    message = canonical_message(document="The registry says the yard keeps one marble.", question=spec["question"], choices=spec["choices"])
    assert canonical_hash(message) == canonical_hash(message)
    left = tokenizer.encode(tokenizer.decode(tokenizer.encode(" garden", add_special_tokens=False) * 8), add_special_tokens=False)
    right = other.encode(other.decode(left), add_special_tokens=False)
    assert left == right
    identity = call_identity("llama32_1b", {"condition_id": "c2", "seed": SEED, "gold": "A", "requested_document_tokens": 4, "document_token_ids": [1, 2, 3, 4]})
    path = tmp_path / "call.json"
    original = {"completed": True, "error": None, "silent_truncation": False, "identity": identity, "parsed_answer": "A"}
    write_call_unless_verified(path, original, identity)
    write_call_unless_verified(path, {**original, "parsed_answer": "B"}, identity)
    assert json.loads(path.read_text())["parsed_answer"] == "A"


def test_signal_rule_and_no_clinical_access_in_source():
    supported = classify_signal(
        {
            "1b": {"difference": -0.12, "interval_excludes_zero": True, "content_flips": 4, "invalid_only": False},
            "3b": {"difference": -0.11, "interval_excludes_zero": True, "content_flips": 4, "invalid_only": False},
            "8b": {"difference": -0.02, "interval_excludes_zero": False, "content_flips": 1, "invalid_only": False},
        }
    )
    weak = classify_signal(
        {
            "1b": {"difference": -0.12, "interval_excludes_zero": False, "content_flips": 4, "invalid_only": False},
            "3b": {"difference": -0.04, "interval_excludes_zero": False, "content_flips": 1, "invalid_only": False},
        }
    )
    assert supported == "supported"
    assert weak == "exploratory"
    source = (ROOT / "cac" / "synthetic_mechanism.py").read_text(encoding="utf-8")
    runner = (ROOT / "scripts" / "synthetic_mechanism_benchmark.py").read_text(encoding="utf-8")
    for blob in (source, runner):
        assert "benchmark_v5" not in blob
        assert "answer_locations" not in blob
        assert "ehrnoteqa" not in blob.lower() or "ehrnoteqa_access_authorized" in blob
