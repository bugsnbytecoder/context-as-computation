# Cross-dataset and cross-model synthesis

Datasets are not pooled. The adaptive rule is post-hoc and exploratory. It was not frozen before Stage E2. It is not confirmation, an optimized selector, or a deployment policy.

## Cross-dataset comparison

| | LongHealth Stage C | EHRNoteQA confirmation |
|---|---|---|
| Records | Retrieved fictional same-patient notes | Directly linked discharge summaries |
| Population | 160 items, 16 patients, exploratory | 770 untouched confirmation patients |
| Reader with a full budget curve | 3B only | 1B, 3B, and 8B |
| Contrast | Requested maximum versus 2,048 tokens | Full record versus 2,048 tokens, primary n=547 |
| 3B point difference | 0.0 (70.625% at both) | +11.3 points |
| 8B | No LongHealth budget curve | +9.1 points |
| What this supports | No reliable gain from the longest retrieved pack over the smaller useful budgets | Common long-context benefit for 3B and 8B |

## Cross-model comparison on EHRNoteQA

| Model | All 770, P_2048 | All 770, P_full | Changed-context effect | Reading |
|---|---:|---:|---:|---|
| 1B | 332/770 (43.1%) | 334/770 (43.4%) | +0.4 points, interval crosses zero | Weaker overall. Extra context did not help reliably. A near-zero effect is not robustness. |
| 3B | 533/770 (69.2%) | 595/770 (77.3%) | +11.3 points, Holm interval above zero | Extra discharge context was usable. |
| 8B | 580/770 (75.3%) | 630/770 (81.8%) | +9.1 points, Holm interval above zero | Extra discharge context was usable. The gain was not larger than 3B. |

## Level 1 versus Level 2

| Model | Level 1, 2,048 | Level 1, full | Level 2, 2,048 | Level 2, full |
|---|---:|---:|---:|---:|
| 1B | 195/424 | 198/424 | 137/346 | 136/346 |
| 3B | 336/424 | 342/424 | 197/346 | 253/346 |
| 8B | 361/424 | 364/424 | 219/346 | 266/346 |

## Exploratory level rule on all 770 saved items

Rule: Level 1 uses the 2,048-token prefix; Level 2 uses the full record; a record of at most 2,048 tokens reuses that identical stream. Intervals are paired bootstrap, seed 20261016, 10,000 draws.

| Model | Always 2,048 | Level rule | Always full | Rule minus 2,048 | Rule minus full | Token savings versus full | Time savings versus full |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1B | 332/770 | 331/770 | 334/770 | −0.1 points, interval crosses zero | −0.4 points, interval crosses zero | 1.9% | 1.5% |
| 3B | 533/770 | 589/770 | 595/770 | +7.3 points, +4.7 to +9.9 | −0.8 points, −1.8 to +0.1 | 1.9% | 1.6% |
| 8B | 580/770 | 627/770 | 630/770 | +6.1 points, +3.6 to +8.6 | −0.4 points, −1.3 to +0.4 | 1.9% | 1.5% |

Mean document tokens were 1,916 for always 2,048, 2,919 for the level rule, and 2,975 for always full. The token savings do not depend on the model. Mean time includes the 223 short identical streams, so it is lower than the mean of the long full-context calls alone.
