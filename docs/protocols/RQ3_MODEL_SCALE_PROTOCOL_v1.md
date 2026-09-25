# RQ3 same-family model-scale protocol v1

**Protocol ID:** `rq3_model_scale_protocol`  
**Version:** 1.0  
**Classification:** exploratory model-scale analysis within the original proposal’s RQ3. Not confirmatory.  
**Machine-readable twin:** `configs/rq3_model_scale_protocol_v1.json`

## Question

Does model scale change how much retrieved context is useful, harmful, or computationally efficient?

## Models

Same family, local MLX 4-bit affine, group size 64. No community conversion. No cloud inference.

- `meta-llama/Llama-3.2-1B-Instruct` revision `9213176726f574b556790deb65791e0c5aa438b6`
- `meta-llama/Llama-3.2-3B-Instruct` revision `0cb88a4f764b7a12671c53f0838cd831a0843b95` (saved outputs only; do not regenerate valid 3B results)

Decoding stays fixed: prompt `llama32_3b_mcq_v1`, greedy, temperature 0, no sampling, 64 new tokens, thinking disabled, existing A–E parser. Failures count as unsuccessful.

## Limits

All 400 Task-1 questions were already used. Questions 10–19 are not an untouched holdout. The same 20 patients are used. This cannot establish new-patient generalization or clinical validity. Tasks 2 and 3 stay closed. Do not describe any result as confirmatory. Do not rerun the quality-aware reranker. Do not choose a new operating budget from the empirical maximum; report the full curves. Only 20 patient clusters are available, so intervals are diagnostic.

## Comparisons

Primary curve: question indices 0–9, 20 patients, 200 items, nested BM25 budgets 0, 512, 1024, 2048, 4096, 8192, and requested 16384 (maximum available). Compare new 1B outputs with saved Stage B and Stage C 3B outputs.

Secondary curve: question indices 10–19, 20 patients, 200 items, original BM25 at 4096 and 8192 only. This is previously used same-patient data. Compare new 1B outputs with the saved quality-aware original-BM25 conditions. Quality penalties stay off.

Context packs must match the saved 3B packs except for model scale. A tokenizer or pack mismatch stops execution before further generation.

## Statistics and timing

Patient-cluster paired bootstrap, seed `20260925`, 10,000 repetitions, diagnostic 95% intervals. The accuracy difference is 1B minus 3B at each budget.

1B timing uses question index 0, budgets 0, 2048, 4096, 8192, and 16384, three discarded warm-ups, five measured repeats, no KV-cache reuse, and no reuse of accuracy calls. Matching saved 3B timing rows are reused and not regenerated.

## Feasibility gate

Invented nonclinical text only. Official repository, pinned revision, license, 128K Instruct checkpoint, parameter count in the 1B range, identical vocab token IDs, identical chat-template hash, MLX 0.32.2, MLX-LM 0.31.3, and genuine 8,192- and 16,384-token execution with no silent truncation. Peak Metal memory must stay at or below 12 GB.
