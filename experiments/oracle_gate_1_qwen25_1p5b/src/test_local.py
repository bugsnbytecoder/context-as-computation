from parse import gold_letter, parse_letter
from split import load_patient_ids, make_split, extract_dev_items
from pathlib import Path
import json

EXP = Path(__file__).resolve().parents[1]
PROJECT_ROOT = EXP.parents[1]
CFG = json.loads((EXP / "configs/oracle_gate1.json").read_text())


def dataset_path():
    raw = Path(CFG["dataset_json"])
    return raw if raw.is_absolute() else PROJECT_ROOT / raw


def test_parser():
    assert parse_letter("The correct answer is C: foo") == ("C", "valid")
    assert parse_letter("the correct answer is a: x") == ("A", "valid")
    assert parse_letter("B: option") == ("B", "valid")
    assert parse_letter("I think maybe C or D")[1] == "invalid"
    assert parse_letter("")[1] == "invalid"
    assert parse_letter("No letter here")[1] == "invalid"
    item = {
        "item_id": "t",
        "correct_text": "Beta",
        "answer_a": "Alpha",
        "answer_b": "Beta",
        "answer_c": "Gamma",
        "answer_d": "Delta",
        "answer_e": "Epsilon",
    }
    assert gold_letter(item) == "B"


def test_split():
    ids = load_patient_ids(dataset_path())
    s1 = make_split(ids, CFG["seed"])
    s2 = make_split(ids, CFG["seed"])
    assert s1 == s2
    assert len(s1["dev_patients"]) == 4
    assert len(s1["reserved_patients"]) == 16
    items = extract_dev_items(dataset_path(), s1)
    assert len(items) == 40
    assert len({i["patient_id"] for i in items}) == 4
    counts = {}
    for i in items:
        counts[i["patient_id"]] = counts.get(i["patient_id"], 0) + 1
    assert set(counts.values()) == {10}
    assert not set(i["patient_id"] for i in items) & set(s1["reserved_patients"])
    print("dev", s1["dev_patients"])
    print("reserved", s1["reserved_patients"])


if __name__ == "__main__":
    test_parser()
    test_split()
    print("unit tests ok")
