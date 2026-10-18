# Cross-dataset synthesis report

Status: existing results only. No model was called. No new dataset was opened. No completed protocol was changed.

## Sources

Protocol document SHA-256 `afddefb8f4a149db3d05e4db485ddf8b027c2feab6196543e891da913ddf2211` and protocol configuration SHA-256 `fa3b07bc536b8135e4a973fd466426e6e277fda3a50e6bf349749e30c0a3b14f` matched before the comparison. The confirmation decision was recomputed from the saved success rows and still reads `common_long_context_benefit`. Hashes of the sanitized aggregates are stored in `cross_dataset_synthesis_v1.json`.

## What is confirmed

On 770 untouched EHRNoteQA confirmation patients, the primary contrast uses 547 items whose full record exceeds 2,048 tokens. Full context minus 2,048 tokens was +11.3 points for 3B and +9.1 points for 8B. Both Holm-corrected intervals lie above zero. The 1B difference was +0.4 points and its interval crossed zero. Level 2 and the longer multi-note records produced most of the benefit. Level 1 was nearly flat. The same positive direction appeared in the development split.

## What differs

LongHealth Stage C, which is not pooled with EHRNoteQA, showed no reliable benefit of its maximum retrieved pack over the smaller useful budgets. The 3B point estimate was 70.625% at both 2,048 tokens and the requested maximum. There is no 8B LongHealth budget curve.

Retrieved same-patient LongHealth notes are not the same object as a directly linked discharge summary. Question complexity, note count, where the evidence sits, record length, and model capacity also differ. Those are interpretations, not proven causes.

## Models

The 1B model stayed substantially less accurate and did not gain reliably from the full record. The 3B and 8B models both did. That supports a capacity reading: extra context was usable for the stronger models on this discharge task, and it was not usable for the 1B model. A near-zero 1B effect is not robustness.

## Exploratory level rule

The rule was applied after Stage E2. Level 1 uses 2,048 tokens. Level 2 uses the full record. Records of at most 2,048 tokens reuse the identical stream. On 770 items it scored 589/770 for 3B and 627/770 for 8B, against 595 and 630 for always full and 533 and 580 for always 2,048. The gaps versus always full include zero. Token savings versus always full were 1.9%. This is not confirmation, an optimized selector, or a deployment policy.

## Research questions

RQ1 remains partial. Context can help or add nothing, depending on the task, the level, and the model. The reason is not established. RQ2 stays contradicted: the quality-aware reranker failed, and no successful compression-aware retrieval method has been demonstrated. RQ3 is partial: usefulness differs across 1B, 3B, and 8B and across the two datasets, and context does not substitute for scale. RQ4 is not completed. The level rule is only an exploratory reading of existing outputs. The central hypothesis remains unsupported. A narrower statement is supported: the useful amount of context is task- and model-dependent.

## Recommendation

Finish the manuscript. Another experiment is not necessary to explain the saved results. A new protocol would be required only if the goal changed to proving a cause or validating a policy. That work is not authorized.
