"""Build the protected 50-card packet. Prints counts only."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from cac.evidence_sufficiency import (
    atomic_json,
    build_cards,
    coverage_counts,
    empty_annotation,
    load_csv,
    select_review_items,
    selection_hashes,
    structural_census,
    write_public_summary,
)

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "inspection" / "LongHealth" / "data" / "benchmark_v5.json"
CSV_PATH = ROOT / "inspection" / "LongHealth" / "data" / "answer_locations.csv"
PACKET = ROOT / "artifacts" / "oracle_evidence_review"
PUBLIC = ROOT / "docs" / "planning" / "evidence_sufficiency_selection_public.json"


def main() -> None:
    dataset = json.loads(DATASET.read_text(encoding="utf-8"))
    csv_rows = load_csv(CSV_PATH)
    census = structural_census(dataset, csv_rows)
    selection = select_review_items(census)
    hashes = selection_hashes(selection)
    coverage = coverage_counts(selection)
    atomic_json(PACKET / "selection_identity.json", {"hashes": hashes, "seed": selection["seed"]})
    cards, mapping = build_cards(dataset, csv_rows, selection)
    incomplete = sum(1 for card in cards if card["structurally_incomplete"])
    exact = 0
    padded = 0
    for card in cards:
        for block in card["blocks"]:
            if block.get("structurally_incomplete"):
                continue
            if block.get("added_characters", 0) == 0:
                exact += 1
            else:
                padded += 1
    audit = {
        "card_count": len(cards),
        "structurally_incomplete_cards": incomplete,
        "exact_span_blocks": exact,
        "padded_span_blocks": padded,
        "issue_counts": dict(Counter(issue for card in cards for issue in card["issues"])),
    }
    write_public_summary(PUBLIC, seed=selection["seed"], hashes=hashes, coverage=coverage, card_audit=audit)
    atomic_json(PACKET / "cards.json", cards)
    atomic_json(PACKET / "mapping.json", mapping)
    atomic_json(PACKET / "annotations.json", {card["card_id"]: empty_annotation(card["card_id"]) for card in cards})
    print(f"CARDS {len(cards)} INCOMPLETE {incomplete} EXACT {exact} PADDED {padded}")


if __name__ == "__main__":
    main()
