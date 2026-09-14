from __future__ import annotations

from cac.csv_span_oracle import construct_span_oracle_padded, parse_csv_bytes
from cac.offsets import WhitespaceOffsetTokenizer

TOK = WhitespaceOffsetTokenizer()


def _item(iid="p_q00", q=0, loc=None):
    return {
        "item_id": iid,
        "patient_id": "p",
        "question_no": q,
        "question": "What color is mentioned?",
        "answer_a": "blue",
        "answer_b": "SECRET_LABEL_LEAK",
        "answer_c": "green",
        "answer_d": "red",
        "answer_e": "black",
        "correct_text": "blue",
        "evidence_text_ids": ["text_0"],
        "json_answer_location": loc,
    }


def _words(n: int, prefix: str = "w") -> str:
    return " ".join(f"{prefix}{i:03d}" for i in range(n))


def test_one_interval_and_exclusive_end():
    text = "alpha beta gamma"
    # exclusive end: "alpha" is [0, 5)
    rows = [{"patient_id": "p", "text_id": "text_0", "question_id": "0", "text_start": "0", "text_end": str(len(text)), "answer_start": "0", "answer_end": "5"}]
    loc = {"text_0": {"start": [0.0], "end": [5 / len(text)]}}
    built = construct_span_oracle_padded(item=_item(loc=loc), texts={"text_0": text}, text_ids_ordered=["text_0"], csv_rows=rows, tokenizer=TOK, pad_tokens=1)
    assert built.status == "valid"
    assert built.documents.startswith("alpha")
    assert "SECRET_LABEL_LEAK" not in built.documents
    assert built.csv_json_agree is True
    assert built.construction["json_used_for_construction"] is False
    assert built.csv_exact is True


def test_multiple_overlapping_adjacent_and_pad():
    text = _words(80)
    # two overlapping word spans in first 10 words
    parts = text.split()
    a0, a1 = text.find(parts[0]), text.find(parts[2]) + len(parts[2])
    b0, b1 = text.find(parts[2]), text.find(parts[4]) + len(parts[4])
    # adjacent: [end of word4, word5)
    c0 = text.find(parts[4]) + len(parts[4]) + 1
    c1 = text.find(parts[5]) + len(parts[5])
    rows = [
        {"patient_id": "p", "text_id": "text_0", "question_id": "0", "text_start": "0", "text_end": str(len(text)), "answer_start": str(a0), "answer_end": str(a1)},
        {"patient_id": "p", "text_id": "text_0", "question_id": "0", "text_start": "0", "text_end": str(len(text)), "answer_start": str(b0), "answer_end": str(b1)},
        {"patient_id": "p", "text_id": "text_0", "question_id": "0", "text_start": "0", "text_end": str(len(text)), "answer_start": str(c0), "answer_end": str(c1)},
    ]
    built = construct_span_oracle_padded(item=_item(), texts={"text_0": text}, text_ids_ordered=["text_0"], csv_rows=rows, tokenizer=TOK, pad_tokens=64)
    assert built.status == "valid"
    assert built.construction["merged_before_pad"] >= 1
    assert parts[10] in built.documents  # 64-token pad covers far beyond the span
    built2 = construct_span_oracle_padded(item=_item(), texts={"text_0": text}, text_ids_ordered=["text_0"], csv_rows=rows, tokenizer=TOK, pad_tokens=64)
    assert built.documents == built2.documents


def test_boundary_clip_and_invalid_offsets():
    text = "abcde"
    rows_end = [{"patient_id": "p", "text_id": "text_0", "question_id": "0", "text_start": "0", "text_end": "5", "answer_start": "0", "answer_end": "5"}]
    ok = construct_span_oracle_padded(item=_item(), texts={"text_0": text}, text_ids_ordered=["text_0"], csv_rows=rows_end, tokenizer=TOK, pad_tokens=0)
    assert ok.status == "valid"
    rows_beyond = [{"patient_id": "p", "text_id": "text_0", "question_id": "0", "text_start": "0", "text_end": "5", "answer_start": "0", "answer_end": "9"}]
    bad = construct_span_oracle_padded(item=_item(), texts={"text_0": text}, text_ids_ordered=["text_0"], csv_rows=rows_beyond, tokenizer=TOK, pad_tokens=0)
    assert bad.status == "invalid"
    rows_neg = [{"patient_id": "p", "text_id": "text_0", "question_id": "0", "text_start": "0", "text_end": "5", "answer_start": "-1", "answer_end": "2"}]
    neg = construct_span_oracle_padded(item=_item(), texts={"text_0": text}, text_ids_ordered=["text_0"], csv_rows=rows_neg, tokenizer=TOK, pad_tokens=0)
    assert neg.status == "invalid"
    miss = construct_span_oracle_padded(item=_item(), texts={"text_0": text}, text_ids_ordered=["text_0"], csv_rows=[], tokenizer=TOK, pad_tokens=0)
    assert miss.status == "unavailable"
    wrong_doc = [{"patient_id": "p", "text_id": "text_9", "question_id": "0", "text_start": "0", "text_end": "1", "answer_start": "0", "answer_end": "1"}]
    mapped = construct_span_oracle_padded(item=_item(), texts={"text_0": text}, text_ids_ordered=["text_0"], csv_rows=wrong_doc, tokenizer=TOK, pad_tokens=0)
    assert mapped.status == "invalid"


def test_json_disagreement_does_not_change_csv_context():
    text = "alpha beta gamma"
    rows = [{"patient_id": "p", "text_id": "text_0", "question_id": "0", "text_start": "0", "text_end": str(len(text)), "answer_start": "0", "answer_end": "5"}]
    loc = {"text_0": {"start": [0.5], "end": [1.0]}}
    built = construct_span_oracle_padded(item=_item(loc=loc), texts={"text_0": text}, text_ids_ordered=["text_0"], csv_rows=rows, tokenizer=TOK, pad_tokens=0)
    agree = construct_span_oracle_padded(
        item=_item(loc={"text_0": {"start": [0.0], "end": [5 / len(text)]}}),
        texts={"text_0": text},
        text_ids_ordered=["text_0"],
        csv_rows=rows,
        tokenizer=TOK,
        pad_tokens=0,
    )
    assert built.documents == agree.documents
    assert built.csv_json_agree is False
    assert agree.csv_json_agree is True


def test_parse_csv_bytes_and_two_docs_order():
    raw = b"patient_id,text_id,question_id,text_start,text_end,answer_start,answer_end\np,text_1,0,0,4,0,4\np,text_0,0,0,5,0,5\n"
    rows = parse_csv_bytes(raw)
    texts = {"text_0": "aaaaa", "text_1": "bbbb"}
    built = construct_span_oracle_padded(
        item=_item(),
        texts=texts,
        text_ids_ordered=["text_0", "text_1"],
        csv_rows=rows,
        tokenizer=TOK,
        pad_tokens=0,
    )
    assert built.selected_document_ids == ["text_0", "text_1"]
    assert built.documents.index("aaaaa") < built.documents.index("bbbb")
