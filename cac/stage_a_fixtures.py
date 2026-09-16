from __future__ import annotations

"""Clearly synthetic, nonclinical fixtures for Stage A runner validation only."""

FILLER_LINE = "Fictional pebble {n:05d} sits on a gray garden path in invented Mapleford.\n"

ITEMS = [
    {
        "item_id": "synth_zero_cue",
        "patient_id": "synth_mapleford",
        "question_no": 0,
        "question": "The invented town of Bluehaven paints its garden gnome red. What color is the garden gnome?",
        "answer_a": "red",
        "answer_b": "green",
        "answer_c": "purple",
        "answer_d": "orange",
        "answer_e": "black",
        "correct_text": "red",
        "purpose": "answer_available_without_retrieved_documents",
    },
    {
        "item_id": "synth_early_marble",
        "patient_id": "synth_mapleford",
        "question_no": 1,
        "question": "What color is the garden marble in the first Mapleford note?",
        "answer_a": "blue",
        "answer_b": "green",
        "answer_c": "yellow",
        "answer_d": "white",
        "answer_e": "silver",
        "correct_text": "green",
        "purpose": "answer_appears_early_in_synthetic_context",
    },
    {
        "item_id": "synth_late_chime",
        "patient_id": "synth_mapleford",
        "question_no": 2,
        "question": "How many times does the Mapleford clock tower chime?",
        "answer_a": "three",
        "answer_b": "five",
        "answer_c": "seven",
        "answer_d": "nine",
        "answer_e": "twelve",
        "correct_text": "seven",
        "purpose": "answer_appears_later_in_synthetic_context",
    },
]


def _filler(n_lines: int, start: int = 1) -> str:
    return "".join(FILLER_LINE.format(n=i) for i in range(start, start + n_lines))


SHORT_ITEMS = [
    {
        "item_id": "synth_short_pebble",
        "patient_id": "synth_pebble",
        "question_no": 0,
        "question": "Which object is named in the tiny Mapleford pebble note?",
        "answer_a": "pebble",
        "answer_b": "river",
        "answer_c": "mountain",
        "answer_d": "comet",
        "answer_e": "lantern",
        "correct_text": "pebble",
        "purpose": "identical_effective_streams_when_record_is_shorter_than_requested_budgets",
    }
]


def synthetic_short_patients() -> dict[str, dict]:
    return {
        "synth_pebble": {
            "text_ids": ["note_tiny"],
            "texts": {"note_tiny": "A fictional pebble rests on the gray path.\n"},
        }
    }


def synthetic_patients(*, filler_lines: int = 2500) -> dict[str, dict]:
    early = "The garden marble is green.\n" + _filler(min(40, filler_lines), 1)
    filler = _filler(filler_lines, 100)
    late = _filler(filler_lines, 3000) + "The clock tower in Mapleford chimes seven times.\n"
    return {
        "synth_mapleford": {
            "text_ids": ["note_early", "note_filler", "note_late"],
            "texts": {
                "note_early": early,
                "note_filler": filler,
                "note_late": late,
            },
        }
    }
