from __future__ import annotations

import hashlib
import math
import random
from typing import Any

from cac.attribution import paired_outcomes

BOOTSTRAP_SEED = 20260912
BOOTSTRAP_REPLICATES = 10000
MCNEMAR_ALPHA = 0.05


def mcnemar_exact_p(n_a_only: int, n_b_only: int) -> dict[str, Any]:
    """Two-sided exact McNemar test on discordant pairs (binomial n, p=0.5)."""
    n = int(n_a_only) + int(n_b_only)
    if n == 0:
        return {
            "n_discordant": 0,
            "n_a_only": int(n_a_only),
            "n_b_only": int(n_b_only),
            "p_two_sided": 1.0,
            "alpha": MCNEMAR_ALPHA,
            "significant_at_alpha": False,
            "method": "exact_binomial",
        }
    k = min(int(n_a_only), int(n_b_only))
    tail = sum(math.comb(n, i) for i in range(k + 1)) * (0.5**n)
    p = min(1.0, 2.0 * tail)
    return {
        "n_discordant": n,
        "n_a_only": int(n_a_only),
        "n_b_only": int(n_b_only),
        "p_two_sided": p,
        "alpha": MCNEMAR_ALPHA,
        "significant_at_alpha": p < MCNEMAR_ALPHA,
        "method": "exact_binomial",
    }


def paired_bootstrap_acc_diff(
    a: dict[str, bool],
    b: dict[str, bool],
    *,
    seed: int = BOOTSTRAP_SEED,
    replicates: int = BOOTSTRAP_REPLICATES,
) -> dict[str, Any]:
    """Percentile 95% CI for acc(a) - acc(b). Positive means a is higher."""
    ids = sorted(set(a) & set(b))
    n = len(ids)
    if n == 0:
        return {"n": 0, "observed_diff": None, "ci95": None, "seed": seed, "replicates": replicates}
    av = [1.0 if a[i] else 0.0 for i in ids]
    bv = [1.0 if b[i] else 0.0 for i in ids]
    observed = (sum(av) / n) - (sum(bv) / n)
    rng = random.Random(seed)
    diffs = []
    for _ in range(replicates):
        picks = [rng.randrange(n) for _ in range(n)]
        da = sum(av[j] for j in picks) / n
        db = sum(bv[j] for j in picks) / n
        diffs.append(da - db)
    diffs.sort()
    lo = diffs[int(0.025 * replicates)]
    hi = diffs[int(0.975 * replicates)]
    return {
        "n": n,
        "observed_diff": observed,
        "observed_diff_pp": observed * 100.0,
        "ci95": {"low": lo, "high": hi, "low_pp": lo * 100.0, "high_pp": hi * 100.0},
        "seed": seed,
        "replicates": replicates,
        "method": "percentile_bootstrap",
    }


def compare_binary(name_a: str, a: dict[str, bool], name_b: str, b: dict[str, bool]) -> dict[str, Any]:
    paired = paired_outcomes(a, b)
    exact = mcnemar_exact_p(paired["a_correct_b_incorrect"], paired["a_incorrect_b_correct"])
    boot = paired_bootstrap_acc_diff(a, b)
    return {
        "a": name_a,
        "b": name_b,
        "paired": paired,
        "accuracy_diff_pp": ((paired["acc_a"] or 0) - (paired["acc_b"] or 0)) * 100.0,
        "a_only_correct": paired["a_correct_b_incorrect"],
        "b_only_correct": paired["a_incorrect_b_correct"],
        "both_correct": paired["both_correct"],
        "neither_correct": paired["both_incorrect"],
        "mcnemar_exact": exact,
        "bootstrap_acc_diff_a_minus_b": boot,
    }


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
