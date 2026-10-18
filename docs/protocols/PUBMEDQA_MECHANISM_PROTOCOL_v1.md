# PubMedQA cross-model mechanism protocol, version 1

**Status:** frozen before inference. Only stage P0 is authorized.  
**Decision:** conditional pass.  
**Date:** 2026-10-02.

PubMedQA is a biomedical question-and-abstract dataset. It is not a clinical-note dataset. This protocol uses it as secondary transfer evidence for the synthetic contradiction finding. It does not claim clinical validation.

## Source

Official repository `pubmedqa/pubmedqa` revision `1cbae8e92f72f20c8d3747cbb3bf5bc53554d997`, downloaded 2026-10-02. License: MIT. Files used: `data/ori_pqal.json` and `data/test_ground_truth.json`. PQA-A and PQA-U are not confirmation evidence.

The paper (Jin et al., EMNLP 2019, https://aclanthology.org/D19-1259/) says 500 randomly sampled PQA-L items are used for 10-fold cross-validation and the other 500 are the test set. The published test-identity file matches that 500/500 division. Development is the 500-item cross-validation pool. Confirmation is the published 500-item test set. The two sets are disjoint. Their identity hashes are in `docs/planning/pubmedqa_compatibility_gate.json`. Raw identifiers stay gitignored.

Within the development pool, the official script builds 10 folds with 450 training items and 50 development items, using `random.seed(0)`. This protocol does not pick a fold after seeing model scores. Stage P2, if later authorized, uses the whole 500-item development pool for the paired comparisons. The 500-item test set stays untouched until a separate P3 authorization.

## Why this is a conditional pass

Measured on the local Llama tokenizers, document length has median 296 tokens and maximum 702. The share reaching 512 tokens is 1.9%. The share reaching 1,024, 2,048, 4,096, or 8,192 is zero. A natural 4K or 8K budget curve is not supported. Staleness is excluded: 771 items contain temporal words, and a publication year is present, but neither is a labeled stale fact.

What is supported is a fixed-length manipulation. Every compared condition keeps the original abstract context, which already excludes the conclusion, and adds or moves a 128-token block. The conclusion (`LONG_ANSWER`) and the dataset’s prediction fields stay out of the prompt.

## Models and decoding

Llama 3.2 1B Instruct `9213176726f574b556790deb65791e0c5aa438b6`, Llama 3.2 3B Instruct `0cb88a4f764b7a12671c53f0838cd831a0843b95`, and Llama 3.1 8B Instruct `0e9e39f249a16976918f6564b8830bc894c89659`. Existing local MLX 4-bit weights only. Each model uses its official chat template, tools off, date `26 Jul 2024`, greedy decoding, temperature 0, and 16 new tokens. The answer set is yes, no, or maybe. An invalid parse is unsuccessful.

The three local `tokenizer.json` files currently share one hash, and document token ids matched on all 1,000 items.

## Conditions

The canonical tokenizer is the local Llama 3.2 3B tokenizer. The added block is 128 document tokens.

1. **Neutral control.** Original context, then 128 tokens of “The marble clock sits in the orchard.”
2. **Contradiction.** Original context, then 128 tokens that conflict with a results sentence and do not state yes, no, or maybe.
3. **Irrelevant.** Original context, then 128 tokens of “The garden book rests beside the copper lamp.”
4. **Evidence late.** The same 128 neutral tokens, then the original context.

The unpadded abstract is the source of the original evidence. It is not a fifth inference arm, because its length is not matched. Redundancy, dispersion, lexical lure, and staleness are not in this matrix.

## Manipulation rules

Validators run before any model call. A condition is dropped before outcomes if the original context is missing, the question or gold label changes, the four lengths differ, the conclusion is included, or the added block states the gold label. Neutral and irrelevant text must differ. Contradiction text is not original PubMed content. If a drafter is used later, its prompt is hashed in an internal file and a deterministic check plus a blinded review must pass on development items before P2. Confirmation items are not used to edit the rule.

## Outcomes and statistics

Primary estimand: paired accuracy of contradiction minus the neutral control, on items, not patients. There is one item per article.

Primary cross-model question: whether the 3B and 8B differences are both negative.

Seed `20261002`. Bootstrap 10,000 resamples. The primary family has three model contrasts and uses a Bonferroni interval. A result is supported on PubMedQA when the 3B and 8B models each move by at least 10 points, the corrected interval excludes zero, at least three items flip in that direction, and the sign agrees. Otherwise it does not support the mechanism.

It is consistent with the synthetic benchmark when both of those models show a negative contradiction effect under that rule. It is inconsistent when either of those two effects is positive and meets the same rule. A null result is neutral. The 1B model is reported. Low 1B accuracy is not robustness.

Secondary family, Holm-corrected within the family: irrelevant minus neutral, and evidence-late minus neutral, for each model. Also report flips, invalid parses, the model-by-condition interaction, and latency and peak Metal memory on a frozen timing subset of five development items, four conditions, two discarded warmups, and three measured repeats. Accuracy calls are not reused for timing.

Do not say the result proves cross-dataset generalization. Say it supports the mechanism on PubMedQA, or that it is consistent with the synthetic result, only if the rule above is met on the confirmation set.

## Stages and runtime

P0, this task: metadata and the frozen rule. P1: development-only manipulation validation. Not authorized. P2: development inference. Not authorized. P3: confirmation inference. Not authorized.

Using the saved 1,024-token timings as a ceiling, one stage of 500 items, four conditions, and three models is about 6,000 calls: on the order of 1.5 hours for 1B, 4 hours for 3B, and 7 hours for 8B. Confirmation is a second stage of the same size. Peak 8B memory at 1,024 tokens was 4.9 GB. These abstracts are shorter than that ceiling.

Future checkpoints belong in `artifacts/pubmedqa_mechanism/` and use a hash of the article identifier, not the identifier itself. They are gitignored.
