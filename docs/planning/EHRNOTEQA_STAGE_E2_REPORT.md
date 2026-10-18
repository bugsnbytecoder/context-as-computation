# EHRNoteQA Stage E2 confirmation report

Status: `ehrnoteqa_stage_e2_complete_execution_closed`

Decision: **common long-context benefit**

This confirms the frozen contrast inside EHRNoteQA. It is not clinical validation, and it does not show that the same pattern holds in other datasets.

## Run

The protocol, configuration, and confirmation-membership hashes matched before inference. All 770 confirmation items were constructed. No note-order disagreement occurred. Development patients were rejected. Conditions were only `P_2048` and `P_full`.

Requested labels: 4,620. Unique generations: 3,951. Reused identical conditions: 669. Technical failures: 0. Retries: 0. Construction exclusions: 0. Invalid parses: 114, all from the 1B model. Generations that reached the 64-token cap: 134. Silent truncation: none.

The run was interrupted once after 634 verified 8B checkpoints and then resumed. Completed successes were not overwritten.

## Accuracy on all 770 items

| Model | P_2048 | P_full |
|---|---:|---:|
| 1B | 332/770 (43.1%) | 334/770 (43.4%) |
| 3B | 533/770 (69.2%) | 595/770 (77.3%) |
| 8B | 580/770 (75.3%) | 630/770 (81.8%) |

## Primary contrast

The estimand is accuracy at full context minus accuracy at 2,048 tokens, on the 547 items whose full stream is longer than 2,048 tokens. The other 223 items stay in the table above and do not enter this contrast. Intervals use 10,000 paired bootstrap draws and seed 20261016. Holm critical levels for the two primary tests are 0.025 for 3B and 0.05 for 8B.

| Model | Difference | Holm-corrected interval | Incorrect to correct | Correct to incorrect |
|---|---:|---:|---:|---:|
| 3B | +11.3 points | +6.9 to +15.9 | 93 | 31 |
| 8B | +9.1 points | +5.5 to +12.8 | 79 | 29 |
| 1B | +0.4 points | not in the primary family; 95% interval −3.7 to +4.6 | 66 | 64 |

Both primary effects exceed 5 points, both corrected intervals lie above zero, and both effects are positive. The frozen rule is a common long-context benefit. The 1B result is secondary and does not meet that rule.

The 8B-minus-3B interaction was −2.2 points, with interval −6.0 to +1.6, on the same 547 items.

## Where the difference sits

Level 1 was nearly flat: 3B moved from 336/424 to 342/424, and 8B moved from 361/424 to 364/424. Level 2 moved from 197/346 to 253/346 for 3B and from 219/346 to 266/346 for 8B.

Packs of at least 4,096 tokens moved from 102/206 to 139/206 for 3B and from 111/206 to 150/206 for 8B. Packs of at most 2,048 tokens contributed no changed-context contrast.

## Operational time and memory

These figures come from the accuracy calls, not from a separate timing study. Mean full-context time was 5.3 seconds for 1B, 17.4 seconds for 3B, and 43.9 seconds for 8B. Mean peak Metal memory was about 1.5 GB, 2.8 GB, and 5.6 GB.

## Development and LongHealth

The development effects were also positive, at +15.6 points for 3B and +19.3 points for 8B. The confirmation direction matches that development pattern, with smaller percentages. The saved LongHealth 3B point difference between 2,048 tokens and maximum available context was zero, so the cross-dataset pattern did not replicate.

## What remains closed

Stage E1, Stage E2, confirmation access, model loading, inference, and external services are closed. No further experiment is authorized.
