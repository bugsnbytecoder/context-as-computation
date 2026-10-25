# Current evidence matrix

**Archived status, 2026-10-19.** This is the 2026-09-30 snapshot. It is not the project index. Use `docs/RESEARCH_INDEX.md` and `docs/results/RESULTS_MANIFEST.json`. Rounded percentages in this note are not a second source of truth.

**Date:** 2026-09-30. Counts below are taken from the closed project records. No run was repeated.

All 20 LongHealth patients and all 400 questions have been scored. LongHealth can remain development and exploratory evidence. It cannot provide an untouched confirmation set. Official Tasks 2 and 3 reuse those questions and stay closed.

The synthetic benchmark is mechanism evidence. It is not clinical generalization and it is not an independent clinical dataset.

## LongHealth context-budget sweeps

| Piece | Record |
|---|---|
| Dataset | Fictional LongHealth, same-patient notes, five-choice questions |
| Models | Llama 3.2 3B in Stage B and Stage C. Llama 3.2 1B was added later on the same questions 0–9. Llama 3.1 8B was not in these sweeps. |
| Population | Stage B: 4 patients, 40 questions, seed 20260914. Stage C: 16 other patients, 160 questions. Together with the 1B comparison: questions 0–9, 200 items, all 20 patients. |
| Role | Development and exploratory. Questions 0–9 were reused. |
| Method | Nested BM25 prefixes at 0, 512, 1024, 2048, 4096, 8192, and a requested 16384 budget. |
| Baseline | The same nested packs compared across budgets, including zero context. |
| Outcome | Stage C 3B accuracy was 70.6% at 4096 and 67.5% at 8192. The 3B questions 0–9 curve dips at 8192 (−3.5 points, interval −6.5 to −0.5) and returns to 72.5% at the longest pack. The 1B curve peaks at 1024 and is lower afterward; those later 1B intervals include zero. |
| Statistics | Descriptive patient-clustered intervals. The Stage B and Stage C harm rule for 4096 to 8192 was not met. |
| Efficiency | Stage C mean time about 19 s at 4096 and 41 s at 8192. RQ3 timing at 8192 was about 15 s for 1B and 42 s for 3B, with peaks about 1.45 GB and 3.06 GB. |
| Supported | A context-amount curve and a large 1B-versus-3B accuracy gap on these reused questions. |
| Not supported | A general claim that longer context harms accuracy. An untouched confirmation. |
| Untouched remainder | None. |

## Quality-aware reranker

| Piece | Record |
|---|---|
| Dataset | LongHealth, questions 10–19, 200 items, 20 patients |
| Models | The saved 3B reader. Not rerun on 1B or 8B. |
| Role | Held-out questions inside already used patients. Not a new-patient test. |
| Method | Combined quality-aware BM25 reranker |
| Baseline | Original BM25 at the same 8192-token budget |
| Outcome | Reranker minus original BM25: −0.5 points, interval −3 to +2, p = 0.8736. Original BM25 8192 minus 4096: −1.5 points, interval −6 to +2.5, p = 0.6136, seed 20260922. |
| Statistics | Negative. The interval includes zero. |
| Efficiency | About 48 s at original BM25 8192 and about 47 s for the combined pack. |
| Supported | The reranker did not improve accuracy. |
| Not supported | Any claim that this reranker is the project’s method. |
| Untouched remainder | None. |

## Verified-evidence explanation pilot

| Piece | Record |
|---|---|
| Dataset | 20 LongHealth cards chosen from the failed 50-card sufficiency review |
| Models | Llama 3.2 1B, 3B, and Llama 3.1 8B |
| Population | 20 cards, 4096 document tokens. Control 20, irrelevance 14, redundancy 18, late position 20, dispersion 16, lexical lure 4. |
| Role | Exploratory. The cards were already inside the used LongHealth questions. |
| Method | Controlled rewrites of known candidate evidence |
| Baseline | Evidence-focused control |
| Outcome | Control accuracy 8/20, 16/20, and 16/20. No contrast met the full signal rule. Redundancy was exploratory because the 3B and 8B models shared a gain on one item. |
| Statistics | Descriptive intervals included zero. Holm p-values were 1.0. |
| Efficiency | Timing was measured separately on a small subset. 8B peak at 4096 tokens was 5.26 GB. |
| Supported | Nothing as a reliable explanation of the LongHealth length curve. |
| Not supported | Staleness and contradiction, which were blocked because the notes did not supply an unambiguous conflict. |
| Untouched remainder | None. |

## Synthetic mechanism benchmark

| Piece | Record |
|---|---|
| Dataset | 60 fictional registry items. Not clinical notes. |
| Models | Llama 3.2 1B, 3B, and Llama 3.1 8B |
| Population | 20 single-fact, 20 temporal, 20 composition. 1,920 accuracy calls. |
| Role | Controlled mechanism evidence. Not a clinical test and not a second clinical dataset. |
| Method | Programmatic context manipulations with a symbolic gold label |
| Baseline | Nested neutral documents at 1024, 4096, and 8192, plus the matched 4096 neutral document for each manipulation |
| Outcome | Contradiction and staleness are supported for the 3B and 8B models. Length from 8192 to 1024 has no reliable signal. The other contrasts are exploratory. |
| Statistics | Frozen Bonferroni intervals and a separate Holm report. See the wording audit. |
| Efficiency | Mean 8B latency 12 s, 38 s, and 80 s at 1024, 4096, and 8192 tokens. Peaks 1.45 GB, 3.06 GB, and 5.71 GB. |
| Supported | Contradiction and staleness as synthetic harmful-context mechanisms for 3B and 8B. |
| Not supported | Length, irrelevance, redundancy, lure, position, and dispersion as shared mechanisms. Any clinical generalization. |
| Untouched remainder | The synthetic items are fully used. They were never a clinical confirmation set. |

## PubMedQA controlled contradiction

| Piece | Record |
|---|---|
| Dataset | PubMedQA PQA-L, 1,000 expert-labeled biomedical abstracts. Not clinical notes. |
| Models | None. No weights were loaded. |
| Population | Development construction only. 401 candidates were revalidated. 66 were Tier A. The minimum was 250. The 500-item confirmation split was not opened. |
| Role | Reviewed secondary dataset. Not a completed cross-dataset model evaluation. |
| Method | A 128-token added-claim design. The generic marble-clock control was rejected. The replacement was a matched evidence-consistent claim. |
| Baseline | Not scored. |
| Outcome | Feasibility failure. Status `pubmedqa_matched_control_feasibility_failed_execution_closed`. |
| Statistics | None. No accuracy calls exist. |
| Supported | Nothing about the effect of contradiction. |
| Not supported | A claim that contradiction has no effect. A natural 4K or 8K budget study on these abstracts. |
| Untouched remainder | The 500-item confirmation split. |

## 8B on LongHealth

Llama 3.1 8B has a synthetic feasibility result and the two closed explanation studies. It has no LongHealth accuracy curve. A future clinical protocol can include it. That would be a new study, not a reuse of a hidden 8B LongHealth result.
