from __future__ import annotations

import re
from collections import defaultdict
from typing import Any, Iterable

from cac.nested_bm25 import NestedBudgetPack

NO_QUALIFIED_16K_EQUIVALENCE = "No tested budget met the frozen 16K-equivalence criterion."
NO_PLATEAU_IDENTIFIED = "No plateau was identified under the frozen protocol definition."
REQUESTED_16K_NARRATIVE = (
    "the requested 16K condition, representing the maximum available nested context for these records"
)
STAGE_B_HARM_SIGNAL = "Stage B harm signal meeting the prespecified descriptive threshold."
STAGE_C_HARM_SIGNAL = "Stage C harm signal meeting the prespecified descriptive threshold."
REFERENCE_BUDGET = 16384
PRIMARY_MARGIN_PP = -5.0
SENSITIVITY_MARGIN_PP = -10.0
MEANINGFUL_GAIN_PP = 2.0
ADJACENT_DECLINE_PP = -5.0

STAGE_B_FORBIDDEN_CLAIM = re.compile(
    r"\b(confirmed|statistically significant|significance|non-?inferiority|superiority|generalization)\b",
    re.IGNORECASE,
)


class ContextBudgetAnalysisError(RuntimeError):
    pass


def collapse_identical_effective_conditions(
    packs: dict[int, NestedBudgetPack],
) -> dict[str, list[int]]:
    """Map effective stream hash -> requested budgets that share that stream."""
    groups: dict[str, list[int]] = defaultdict(list)
    for budget in sorted(packs):
        groups[packs[budget].effective_stream_sha256].append(budget)
    return dict(groups)


def independent_accuracy_units(packs: dict[int, NestedBudgetPack]) -> list[str]:
    """One accuracy observation per unique effective document stream, not per requested label."""
    seen: list[str] = []
    for budget in sorted(packs):
        h = packs[budget].effective_stream_sha256
        if h not in seen:
            seen.append(h)
    return seen


def adjacent_information_changes(packs: dict[int, NestedBudgetPack]) -> list[tuple[int, int, bool]]:
    """Neighboring requested budgets; identical effective streams are not independent contrasts."""
    ordered = sorted(packs)
    out: list[tuple[int, int, bool]] = []
    for a, b in zip(ordered, ordered[1:]):
        changed = packs[a].effective_stream_sha256 != packs[b].effective_stream_sha256
        out.append((a, b, changed))
    return out


def smallest_16k_equivalent_budget(qualified_requested: Iterable[int]) -> int | str:
    """Engineering 16K-equivalence, not clinical sufficiency and not 16K optimality."""
    vals = sorted({int(x) for x in qualified_requested if int(x) != REFERENCE_BUDGET})
    if not vals:
        return NO_QUALIFIED_16K_EQUIVALENCE
    return min(vals)


def adjacent_step_is_plateau(gain_pp: float) -> bool:
    """Frozen adjacent-gain threshold; a −5 pp decline is never a plateau."""
    if gain_pp <= ADJACENT_DECLINE_PP + 1e-9:
        return False
    if gain_pp < 0:
        return False
    return gain_pp < MEANINGFUL_GAIN_PP


def plateau_designation(
    *,
    qualified_16k_equivalent: Iterable[int],
    adjacent_gains: list[dict[str, Any]],
) -> dict[str, Any]:
    """Primary plateau result depends on frozen 16K-equivalence, not adjacent gain alone."""
    no_16k = smallest_16k_equivalent_budget(qualified_16k_equivalent) == NO_QUALIFIED_16K_EQUIVALENCE
    labelled: list[dict[str, Any]] = []
    if not no_16k:
        labelled = [row for row in adjacent_gains if adjacent_step_is_plateau(float(row["gain_pp"]))]
    identified = bool(labelled)
    adjacent = []
    for row in adjacent_gains:
        gain = float(row["gain_pp"])
        item = dict(row)
        item["is_plateau"] = (not no_16k) and adjacent_step_is_plateau(gain)
        if gain < -1e-12:
            item["label"] = "descriptive_adjacent_decline"
        else:
            item["label"] = "descriptive_adjacent_change"
        adjacent.append(item)
    return {
        "identified": identified,
        "result": NO_PLATEAU_IDENTIFIED if not identified else (
            "Adjacent steps met the frozen plateau gain threshold after 16K-equivalence."
        ),
        "depends_on_16k_equivalence": True,
        "sixteen_k_equivalence_met": not no_16k,
        "adjacent_descriptive_changes": adjacent,
    }


def assert_stage_b_claim_language(text: str) -> None:
    if STAGE_B_FORBIDDEN_CLAIM.search(text or ""):
        raise ContextBudgetAnalysisError(
            "Stage B cannot use confirmatory claim language. "
            "Use descriptive wording such as: " + STAGE_B_HARM_SIGNAL
        )


def assert_not_empirical_max_as_reference(selected: int | None, empirical_max: int | None) -> None:
    if selected is not None and empirical_max is not None and selected == empirical_max:
        raise ContextBudgetAnalysisError(
            "The empirical accuracy maximum must not be retrospectively selected as the main reference."
        )
