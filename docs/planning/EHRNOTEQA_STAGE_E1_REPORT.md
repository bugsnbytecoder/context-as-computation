# EHRNoteQA Stage E1 development report

Status: `ehrnoteqa_stage_e1_complete_execution_closed`

This is a development description. It is not confirmation, clinical validation, or a cross-dataset generalization claim. The common-harm and common-benefit rules were not applied. Stage E2 is not authorized.

## Run

The frozen protocol and configuration hashes matched before inference. The split mapping matched. All 192 development items were constructed. No note-order disagreement occurred. The 770 confirmation patients were not loaded into prompts.

Requested accuracy labels: 2,880. Unique generations: 2,277. Reused identical conditions: 603. Technical failures: 0. Retries: 0. Invalid parses: 49 requested labels, almost all from the 1B model. Generations reaching the 64-token cap: 76 requested labels. Silent truncation: none. The longest development document stream was 5,660 tokens, inside the 131,072-token context limit.

Prompt overhead, excluding reused labels, had minimum 202, median 282, mean 291.1, and maximum 528 tokens. Mean generated tokens were 31.1.

## Accuracy

| Model | P_512 | P_1024 | P_2048 | P_4096 | P_full |
|---|---:|---:|---:|---:|---:|
| 1B | 74/192 (38.5%) | 77/192 (40.1%) | 77/192 (40.1%) | 86/192 (44.8%) | 92/192 (47.9%) |
| 3B | 109/192 (56.8%) | 115/192 (59.9%) | 137/192 (71.4%) | 157/192 (81.8%) | 158/192 (82.3%) |
| 8B | 96/192 (50.0%) | 115/192 (59.9%) | 147/192 (76.6%) | 171/192 (89.1%) | 173/192 (90.1%) |

Invalid counts were 2, 6, 10, 13, and 13 for the 1B model across those conditions. The 8B model had one invalid parse, at P_512. The 3B model had four invalid parses. An invalid parse counts as unsuccessful.

## Changed-context contrasts

Differences are accuracy at the longer condition minus accuracy at the shorter condition. Items whose two conditions had the same effective token count are excluded. Intervals are paired 95% bootstrap intervals with seed 20261016 and 10,000 draws.

For the move from 2,048 tokens to full context, 135 items were eligible.

| Model | Difference | 95% interval | Incorrect to correct | Correct to incorrect |
|---|---:|---:|---:|---:|
| 1B | +11.1 points | +3.0 to +19.3 | 25 | 10 |
| 3B | +15.6 points | +7.4 to +23.7 | 29 | 8 |
| 8B | +19.3 points | +11.9 to +26.7 | 29 | 3 |

Holm-adjusted McNemar p-values for the prespecified 3B and 8B pair were 0.00075 and 0.0000051. Those p-values do not assign the confirmatory benefit label. That label remains reserved for Stage E2.

The 8B-minus-3B interaction on the same 135 items was +3.7 points, with interval −3.0 to +11.1.

Adjacent changed-context gains were smaller at the ends of the curve. From 4,096 tokens to full context, the 3B gain was +2.0 points on 51 items and the 8B gain was +3.9 points. The larger steps were 1,024 to 2,048 and 2,048 to 4,096.

## Where the development difference sits

Level 1 was nearly flat from 2,048 tokens to full context: 3B moved from 88/105 to 89/105, and 8B stayed at 94/105. Level 2 moved from 49/87 to 69/87 for 3B and from 53/87 to 79/87 for 8B.

Packs of at most 2,048 tokens contributed no changed-context contrast. Packs of at least 4,096 tokens moved from 24/51 to 42/51 for 3B and from 25/51 to 45/51 for 8B.

## Timing

Eighteen development items, three measured repetitions, warm-ups excluded. KV cache was not reused. Mean peak Metal memory was about 1.5 GB for 1B, 2.8 GB for 3B, and 5.6 GB for 8B at full context. Mean end-to-end time at full context was 6.7 seconds for 1B, 20.8 seconds for 3B, and 39.0 seconds for 8B.

## LongHealth

The saved LongHealth 3B point estimate was the same at 2,048 tokens and at the maximum available context. The EHRNoteQA development 3B estimate moved up. Those directions do not agree. This does not establish replication, and the development run cannot make the earlier LongHealth analysis confirmatory.

## What remains closed

Stage E2, confirmation access, model loading, inference, and external services are closed. The next task is a separate written authorization before any confirmation patient is used.
