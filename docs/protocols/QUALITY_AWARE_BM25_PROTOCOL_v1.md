# Quality-Aware BM25 Reranking Protocol v1

**Protocol ID:** `quality_aware_bm25_protocol`  
**Version:** 1.0  
**Status at freeze:** `frozen_pending_calibration`  
**Machine-readable twin:** `configs/quality_aware_bm25_protocol_v1.json`  
**Research owner:** Nirman Khadka  
**Approval:** Professor Yunhe Feng approved trying this reranking approach.

This protocol tests whether three deployable retrieval-quality rules reduce performance loss when same-patient BM25 context grows from 4,096 to 8,192 tokens. A neutral or negative result is an acceptable outcome. Rules are not changed after held-out questions are opened.

## Populations

Development: question indices 0–9 from the same 20 LongHealth patients already used in the context-budget sweeps (200 questions). Used only to check code and to calibrate one shared weight. Not independent confirmation.

Held-out evaluation: question indices 10–19 from those same 20 patients (200 questions). This is an unseen-question evaluation inside the same patients. It is not a new-patient holdout and not clinical validation.

Structural check, completed before any held-out question text was used for scoring: `benchmark_v5.json` has 20 patients and 20 multiple-choice questions each (`No` 0–19) on the same `texts` object and the same field schema. Indices 10–19 are the remainder of that question list. They are not LongHealth Tasks 2 or 3. Tasks 2 and 3 are different document-context settings and stay closed. No saved prediction in this repository uses indices 10–19.

## Reader and baseline

Unchanged: `meta-llama/Llama-3.2-3B-Instruct` revision `0cb88a4f764b7a12671c53f0838cd831a0843b95`, existing local MLX 4-bit weights, tokenizer fingerprint `45f96a949e567f1a`, prompt `llama32_3b_mcq_v1`, greedy decoding, temperature 0, no sampling, 64 new tokens, existing A–E parser, thinking disabled. No cloud inference.

BM25: question stem only, Okapi BM25 `k1=1.5`, `b=0.75`, 256-token chunks, 32-token overlap, tie-break `(-score, repo_index, chunk_index, original_index)`, existing overlap removal and token accounting. No padding when the record is shorter than the budget.

## Features

All features are in `[0, 1]` and use only the stem, the five visible choices, and chunk text. Gold answers, correctness, model output, and supporting-document labels are not inputs.

Let `norm_bm25` be min–max normalization of BM25 scores within the question (1 if every score is equal and positive, else 0 if every score is 0).

**Lexical-lure penalty.** Option-unique tokens are tokens that appear in exactly one choice and not in the stem. `option_coverage` is the maximum, over choices, of the fraction of that choice’s unique tokens present in the chunk. `stem_coverage` is the fraction of stem tokens present in the chunk. `context_coverage` is the fraction of chunk tokens that also appear in the other five highest-BM25 chunks. The penalty is `option_coverage * (1 - stem_coverage) * (1 - context_coverage)` only when `option_coverage >= 0.50`, `stem_coverage <= 0.25`, and `context_coverage <= 0.25`. Otherwise it is 0.

**Competing-value penalty.** If the stem contains a comparison or history cue (`change`, `history`, `compared`, `comparison`, `versus`, `vs`, `trend`, `increase`, `decrease`, `progression`), the penalty is 0. Otherwise, content words of length at least 4 are concepts. Numbers, units, dates, years, negations, and status words within 8 feature tokens of a concept are values. A chunk conflicts with a better-BM25 chunk when the same concept has a disjoint value set. If the stem states a year or date and the chunk states a different year, that is a time mismatch. The penalty is the maximum of the conflicting-concept fraction and the time mismatch. The newest value is not treated as correct.

**Dispersion penalty and coverage reward.** Relative to better-BM25 chunks: `new_note` is 1 when the chunk’s source note is new; `new_coverage` is the fraction of stem tokens newly covered; `unique_yield` is the fraction of chunk tokens not seen earlier; `spread` is the number of earlier source notes divided by 5, capped at 1. Then

`dispersion = new_note * (1 - norm_bm25) * (1 - new_coverage) * (1 - 0.5 * unique_yield) * (0.5 + 0.5 * spread)`

`coverage_reward = new_coverage`.

The binary `many_notes` label is not used.

## Score, ablations, and tie-break

`quality_score = norm_bm25 + coverage_reward - lambda * active_penalties`

Active penalties: lexical lure only; competing value only; dispersion only; or the sum of all three. The original BM25 conditions ignore this score and keep BM25 order. Coverage reward stays on in every quality-aware condition so the three single-rule runs differ only by which penalty is active.

Tie-break: `(-quality_score, bm25_rank, repo_index, chunk_index, original_index)`.

## Weight

`lambda` is chosen from `{0.10, 0.20, 0.30, 0.40, 0.50}` on the development questions only, at the 8,192-token pack, combined mode, with no generation and no gold or correctness labels.

Retrieval change is the maximum of (1 − Jaccard of contributing chunk-id sets) and the pairwise order-disagreement rate on the intersection. Select the smallest lambda whose median change across the 200 development questions is between 0.10 and 0.25 inclusive. If none qualifies, stop. Record the chosen value before opening held-out questions for evaluation.

## Held-out conditions

1. Original BM25 at 4,096 tokens  
2. Original BM25 at 8,192 tokens  
3. BM25 plus lexical-lure rule at 8,192  
4. BM25 plus competing-value rule at 8,192  
5. BM25 plus dispersion rule at 8,192  
6. Combined quality-aware BM25 at 8,192  

Primary comparison: combined 8,192 versus original BM25 8,192. Invalid parses and technical failures count as unsuccessful.

Statistics: patient-cluster bootstrap, seed `20260922`, 10,000 repetitions, percentile 95% interval for the primary accuracy difference. Holm correction across the three single-rule comparisons versus original BM25 8,192. Two-sided bootstrap p-values use the fraction of patient-cluster replicates on either side of zero.

Timing, after accuracy and not reused from it: question index 10 from each of the 20 patients; original 4,096, original BM25 8,192, and combined 8,192; 3 discarded warm-ups; 5 measured repeats; no KV-cache reuse. Retrieval time is recorded separately from model time.

## Limits

Same 20 patients as development. Fictional LongHealth notes. Small cluster count. No claim that more context is always harmful, and no claim that the reranker must help.
