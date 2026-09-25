# Quality-aware BM25 closeout

**Status:** `quality_aware_bm25_heldout_closed`  
**Protocol:** `quality_aware_bm25_protocol` v1.0  
**Population:** question indices 10–19, same 20 patients, 200 items. Unseen-question evaluation inside those patients. Not a new-patient holdout and not clinical validation.

The combined quality-aware reranker did not improve on original BM25 at 8,192 tokens. That neutral result stands. This closeout does not reinterpret it as a success.

## Primary reranker contrast

Combined 8,192 minus original BM25 8,192: −0.005 (95% patient-cluster interval −0.03 to 0.02, p = 0.8736). Seed `20260922`, 10,000 repetitions, 20 clusters. Single-rule contrasts remain non-significant after Holm correction. Numeric source: `docs/planning/quality_aware_bm25_sanitized_aggregates.json`.

## Corrected context-growth contrast

This comparison was missing from the first aggregate. It uses only the saved held-out predictions. No model was loaded and no additional dataset text was opened.

Original BM25 8,192 minus original BM25 4,096:

| Quantity | Value |
|---|---|
| Accuracy difference | −0.015 |
| 95% patient-cluster interval | −0.06 to 0.025 |
| Two-sided p | 0.6136 |
| Seed / repetitions / clusters | `20260922` / 10,000 / 20 |
| Correct → incorrect | 15 |
| Incorrect → correct | 12 |

The interval includes zero. The point estimate is a small decline, not evidence that more context is harmful, and not evidence that the reranker repaired that change. Of the 15 correct-to-incorrect items, the combined packer recovered 4 and introduced 8 new errors relative to BM25 at 8,192.

## Timing

Dedicated timing finished 480/480 runs. Measured model time was about 22.3 s at 4,096 tokens and about 47.9 s at original BM25 8,192. Combined 8,192 was about 46.7 s. Source: `docs/planning/quality_aware_bm25_timing.json`.

Tasks 2 and 3 were not opened. No cloud inference was used.
