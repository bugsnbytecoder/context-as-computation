# RQ3 same-family model-scale result

**Status:** `rq3_model_scale_closed`  
**Classification:** exploratory analysis within the original RQ3. Not confirmatory.  
**Starting commit:** `956a8331e9fd0615574e7d325157d0dfdde62b60`

Questions 0–19 from the same 20 patients were already used. This is not a new confirmation set, not new-patient generalization, and not clinical validation. Tasks 2 and 3 were not opened. No cloud inference. The quality-aware reranker was not rerun.

## Models

| | 1B | 3B |
|---|---|---|
| Repository | `meta-llama/Llama-3.2-1B-Instruct` | `meta-llama/Llama-3.2-3B-Instruct` |
| Revision | `9213176726f574b556790deb65791e0c5aa438b6` | `0cb88a4f764b7a12671c53f0838cd831a0843b95` |
| Parameters | 1,235,814,400 official unquantized tensors | saved 3B run, not regenerated |
| Quantization | local MLX 4-bit affine, group 64 | same settings, already saved |
| MLX / MLX-LM | 0.32.2 / 0.31.3 | 0.32.2 / 0.31.3 |

Vocab token IDs matched (128,256). Chat-template SHA-256 matched `5816fce10444e03c2e9ee1ef8a4a1ea61ae7e69e438613f3b17b69d0426223a4`. Converted 1B weight SHA-256 `69dedb12a33e97738dc79622fb4bb79d55b5ea7557f9e2181b18c9791a84f877`.

Synthetic feasibility used invented text only. Targets 8,192 and 16,384 produced 8,199 and 16,391 document tokens. Reported prompt tokens matched the tokenizer count. Peak Metal memory was 1.45 GB and 1.67 GB. The toy completion echoed the template letter, so the fixed parser marked it invalid; that was not a truncation failure.

## Calls

Primary: questions 0–9, 200 items, nested BM25 budgets 0, 512, 1024, 2048, 4096, 8192, and requested 16384. New 1B outputs compared with saved Stage B and Stage C 3B outputs. Mean effective document tokens at the 16384 label were 11,353.56 for both models, so the packs matched.

Secondary: questions 10–19, previously used same-patient data, original BM25 at 4096 and 8192. Compared with the saved quality-aware baseline conditions, not the reranker.

1B timing: question index 0, 20 patients, budgets 0, 2048, 4096, 8192, and 16384; 3 warm-ups discarded; 5 measured repeats; 800/800 calls. Accuracy calls were not reused. Matching saved 3B timing rows were reused. 3B timing did not record retrieval time.

Technical failures: 0 accuracy, 0 timing.

## Primary accuracy

Diagnostic patient-cluster intervals use seed `20260925`, 10,000 repetitions, and only 20 clusters. Difference is 1B minus 3B. The highest point on each curve is descriptive only and is not a selected operating budget.

| Budget | 1B correct | 1B accuracy | 3B correct | 3B accuracy | 1B − 3B | Diagnostic 95% interval |
|---|---:|---:|---:|---:|---:|---|
| 0 | 41/200 | 0.205 | 9/200 | 0.045 | +0.160 | 0.105 to 0.210 |
| 512 | 70/200 | 0.350 | 130/200 | 0.650 | −0.300 | −0.375 to −0.215 |
| 1024 | 81/200 | 0.405 | 140/200 | 0.700 | −0.295 | −0.355 to −0.230 |
| 2048 | 74/200 | 0.370 | 145/200 | 0.725 | −0.355 | −0.440 to −0.255 |
| 4096 | 69/200 | 0.345 | 146/200 | 0.730 | −0.385 | −0.475 to −0.285 |
| 8192 | 65/200 | 0.325 | 139/200 | 0.695 | −0.370 | −0.450 to −0.285 |
| 16384 / max available | 56/200 | 0.280 | 145/200 | 0.725 | −0.445 | −0.540 to −0.345 |

At zero documents the 1B model produced 200/200 valid answers and the 3B model produced 178/200 invalid answers. The zero-context difference is format compliance, not use of retrieved context. Once documents are present, every 1B minus 3B interval is negative.

1B adjacent flips, correct→incorrect / incorrect→correct: 0→512 7/36; 512→1024 13/24; 1024→2048 16/9; 2048→4096 21/16; 4096→8192 21/17; 8192→16384 18/9. After 1024 tokens the 1B point estimates fall. None of those later 1B intervals excludes zero.

3B rises from 512 to 4096, dips at 8192 (17 correct→incorrect, 10 incorrect→correct, −0.035, interval −0.065 to −0.005), then returns to 0.725 at maximum available context.

The descriptive highest points differ: 1B at 1024, 3B at 4096. The change from 512 to maximum available context, 1B minus 3B, is −0.145 (interval −0.245 to −0.040). The 1B model does not benefit from more context than the 3B model. Additional context is associated with lower 1B accuracy, while 3B accuracy stays high.

## Secondary, previously used questions 10–19

| Budget | 1B | 3B | 1B − 3B | Interval | 3B correct and 1B incorrect | 3B incorrect and 1B correct |
|---|---:|---:|---:|---|---:|---:|
| 4096 | 56/200 = 0.280 | 123/200 = 0.615 | −0.335 | −0.425 to −0.240 | 86 | 19 |
| 8192 | 65/200 = 0.325 | 120/200 = 0.600 | −0.275 | −0.380 to −0.170 | 74 | 19 |

Saved 3B rows for this slice do not contain total prompt tokens. 1B prompt tokens averaged 4,329.0 at 4096 and 8,419.6 at 8192.

## Timing and memory

Measured means, question index 0, 100 calls per budget. Retrieval for the 1B nested packs averaged 0.038 seconds and was not stored for the saved 3B timing.

| Budget | 1B model s | 3B model s | 1B prompt tok/s | 3B prompt tok/s | 1B gen tok/s | 3B gen tok/s | 1B peak GB | 3B peak GB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0.72 | 2.01 | 416 | 144 | 75.4 | 38.3 | 0.90 | 2.05 |
| 2048 | 3.49 | 9.95 | 674 | 236 | 75.6 | 37.7 | 1.40 | 2.43 |
| 4096 | 6.77 | 19.73 | 653 | 223 | 63.7 | 33.7 | 1.40 | 2.64 |
| 8192 | 14.56 | 42.07 | 587 | 203 | 52.6 | 27.3 | 1.45 | 3.06 |
| 16384 | 21.30 | 70.55 | 550 | 184 | 50.2 | 22.4 | 1.62 | 3.49 |

Accuracy gained per extra second is positive for 3B from 0 to 2048 (0.086) and near zero or negative afterward. For 1B it is positive only from 0 to 2048 (0.060) and negative on every longer step. The 1B 2048→4096 peak-memory change is about 0.000015 GB, so the per-GB ratio on that step is not interpretable.

## Limits

Same 20 patients. Small cluster count. Previously used questions. No claim of clinical validity or that more context is always harmful for every model. Authorization flags are false.

Numeric source: `docs/planning/rq3_model_scale_sanitized_aggregates.json`.
