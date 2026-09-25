#!/usr/bin/env python3
"""Existing-run performance-drop diagnostic analysis. No inference. No LongHealth."""

from __future__ import annotations

import json

from cac.performance_drop_analysis import run_existing_run_analysis


def main() -> int:
    payload = run_existing_run_analysis()
    primary = payload["primary"]
    print(
        json.dumps(
            {
                "n_items_total": payload.get("n_items_total"),
                "prefix_failures_total": payload.get("prefix_failures_total"),
                "human_review_cards_prepared": payload.get("human_review_cards_prepared"),
                "stage_b_primary_drop": primary["stage_b"]["groups"]["n_primary_drop"],
                "stage_c_primary_drop": primary["stage_c"]["groups"]["n_primary_drop"],
                "pooled_primary_drop": primary["pooled_exploratory_descriptive"]["groups"]["n_primary_drop"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
