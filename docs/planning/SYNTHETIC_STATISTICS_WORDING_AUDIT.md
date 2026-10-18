# Synthetic statistics wording audit

**Date:** 2026-09-30.  
**Source:** `docs/planning/synthetic_mechanism_results.json`. No model was loaded. The frozen support rule was not changed.

## Frozen rule

A contrast is supported only when at least two models each show an absolute paired change of at least 10 points, a family-wise Bonferroni bootstrap interval that excludes zero, at least three content flips in that direction, and the same sign. Invalid parses are incorrect. Otherwise the label is exploratory or no reliable signal.

The Bonferroni interval uses a planned family size of 6 for the task-specific family. The tail probability is `0.05 / (2 × 6)`. Holm is computed separately, on the exact two-sided binomial p-values of discordant items, and comparisons with no discordant items are left out of that Holm list.

## Contradiction

Against the neutral 4,096-token document, on all 60 items:

- Llama 3.2 3B: 38/60 versus 50/60, difference −20.0 points, interval −38.3 to −5.0, 13 content flips.
- Llama 3.1 8B: 24/60 versus 53/60, difference −48.3 points, interval −66.7 to −30.0, 29 content flips.
- Llama 3.2 1B: 21/60 versus 19/60, difference +3.3 points, interval includes zero.

The 3B and 8B effects share a negative sign and meet the rule. Label: supported.

## Staleness

Against the temporal neutral document, on 20 temporal items:

- Llama 3.2 3B: 4/20 versus 20/20, difference −80 points, interval −100 to −55, 16 content flips, Holm p = 0.000153.
- Llama 3.1 8B: 13/20 versus 20/20, difference −35 points, interval −65 to −10, 7 content flips, unadjusted exact p = 0.015625, Holm p = 0.0625.
- Llama 3.2 1B: 8/20 versus 8/20, difference 0.

The 3B and 8B effects share a negative sign and meet the interval rule. Label: supported.

## Why the 8B interval excludes zero while Holm p is 0.0625

These are two different procedures that were both frozen before the outcome.

The interval is a bootstrap percentile interval for the paired accuracy difference on all 20 items. Seven items moved from correct to incorrect and none moved the other way, so the difference is −0.35. The Bonferroni tail for a planned family of six comparisons still leaves the upper end at −10 points.

The p-value ignores the 13 items that stayed wrong or stayed right. It is the exact two-sided binomial probability of a 7–0 split. Five task-family tests had a non-null p-value. The 3B staleness p-value is smaller, so it is ordered first. The 8B p-value is second. Holm multiplies it by the four tests that remain at that step: `0.015625 × 4 = 0.0625`. That adjusted value is above 0.05.

The interval can exclude zero while the Holm p-value stays above 0.05 because one procedure includes every paired item and uses a Bonferroni percentile, and the other procedure uses only discordant items and a Holm step on five tests. The frozen label follows the interval rule. It is not changed to match the Holm result, and the Holm result is not hidden.

## Wording suitable for a paper

On a 60-item fictional benchmark, a contradictory side note lowered accuracy for Llama 3.2 3B by 20 points (interval −38 to −5 points) and for Llama 3.1 8B by 48 points (interval −67 to −30 points). On 20 temporal items, a stale earlier fact lowered accuracy for the 3B model by 80 points (interval −100 to −55) and for the 8B model by 35 points (interval −65 to −10). A Holm test of discordant items rejects the 3B staleness comparison and does not reject the 8B comparison at 0.05 (Holm p = 0.0625). Under the prespecified interval rule, both mechanisms are supported for those two models. Llama 3.2 1B did not show either effect. Context length, irrelevance, redundancy, lexical lure, evidence position, and evidence dispersion did not meet the same rule. The items are synthetic. This is not a clinical finding.

## The 1B result is not robustness

At the neutral 4,096-token length, the 1B model answered 19 of 60 items correctly (31.7%). A five-choice chance rate is 20%. On the temporal items it answered 8 of 20 correctly, and staleness changed none of them. A harmful condition can only be seen on items the model already gets right. With 8 correct temporal items, the study has little power to detect harm, and the observed zero change does not show that the 1B model resists stale context.
