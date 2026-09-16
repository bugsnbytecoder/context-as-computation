# Professor-Directed Context-Budget Sweep Protocol v1

**Protocol ID:** `context_budget_sweep_protocol`  
**Version:** 1.0  
**Status:** `protocol_frozen_pending_execution_approval`  
**Date frozen:** 2026-09-14  
**Machine-readable twin:** `configs/context_budget_sweep_protocol_v1.json`  
**Execution gate (defaults false):** `configs/context_budget_sweep_execution.json`  
**Hash manifest:** `configs/context_budget_sweep_hash_manifest.json`

This document freezes experimental rules. It is **not** authorization to open LongHealth, construct real question contexts, or run inference.

---

## 1. Scientific status

This study is an **exploratory, professor-directed follow-up** after Stage-1 Task-1. It evaluates **retrieval amount** (nested BM25 prefixes), not a new retrieval algorithm.

The previous 160 reserved Task-1 questions are **unblinded**. They are **not** a new confirmation set.

### Frozen stage sequence

| Stage | Scope | Authorization |
|---|---|---|
| **A** | Synthetic runner validation only (fixtures; no LongHealth) | This freeze includes Stage A tests. No scientific inference. |
| **B** | Exploratory execution on the existing **40 development** Task-1 questions (4 patients) | Separate explicit human authorization. Descriptive / engineering validation only. |
| **C** | Optional exploratory execution on the previous **160 reserved** Task-1 questions (16 patients) | Separate authorization **after** Stage B. Frozen scientific rules must not change. Label: exploratory post-confirmatory. |
| **D** | Future untouched confirmation on LongHealth **Task 2** | Separate protocol, written before Task 2 is opened. Out of scope here. |

Task 2 and Task 3 remain **unopened** under this freeze.

**Stage B before Stage C creates additional analytical flexibility.** Seeing 40 development items can tempt post-hoc changes to budgets, prompts, thresholds, or complexity cuts. That is **forbidden**. Technical defects (OOM, parser crash, resume bug, tokenizer mismatch) may be patched only if documented in an amendment **before Stage C starts**. Hypotheses, budget grid, smallest-sufficient / saturation / harm rules, multiplicity control, and scoring must remain the v1 freeze. Stage C is still not confirmation. Future confirmation is Stage D (Task 2).

Qwen, Groq, China-origin models, and Granite are **not** in the first scientific sweep. Granite 3.3 2B remains a validated fallback artifact only.

---

## 2. Research question

**Primary question.** How does progressively increasing BM25-retrieved same-patient context affect accuracy and computational cost for Llama 3.2 3B Instruct, and what is the smallest nested-BM25 document-context budget that provides sufficient performance relative to the 16,384-token nested-BM25 reference?

This is a dose-response study of **amount of retrieved same-patient text**. It does not introduce a new ranker.

---

## 3. Hypotheses (neutral; none assumed supported)

- **H1.** Accuracy may change as retrieved-context amount increases (improvement, no change, or decline are all allowed).
- **H2.** Accuracy may saturate: later tokens may add computation without a prespecified meaningful accuracy improvement.
- **H3.** Adding lower-ranked retrieved information may cause some items that are correct at a smaller budget to become incorrect.
- **H4.** Questions with greater structural evidence requirements (frozen annotation strata) may benefit from larger budgets.
- **H5.** Latency and memory usage will generally increase with context size; the magnitude must be measured, not assumed.

No-context / closed-book is **not** a primary condition. The study is about retrieved same-patient amount, not whether the model can answer from parameters alone. A zero-document arm would confound that question.

---

## 4. Reader identity (planning approval only)

Do not change this selection in this protocol.

| Field | Frozen value |
|---|---|
| Repository | `meta-llama/Llama-3.2-3B-Instruct` |
| Revision | `0cb88a4f764b7a12671c53f0838cd831a0843b95` |
| Developer | Meta Platforms, Inc. (United States) |
| License | Llama 3.2 Community License |
| Architecture | LlamaForCausalLM, ~3.21B |
| Source | Official 128K Instruct checkpoint (not Meta’s 8K quantized checkpoint; not community conversion) |
| Conversion | local `mlx_lm convert -q --q-bits 4` |
| Quantization | 4-bit affine, group size 64 |
| MLX / MLX-LM | 0.32.2 / 0.31.3 |
| Tokenizer class | PreTrainedTokenizerFast |
| Tokenizer fingerprint | `45f96a949e567f1a` |
| Official `max_position_embeddings` | 131072 |
| Synthetic 16K total prompt tokens | 16493 (feasibility only; not a document-budget definition) |
| Peak synthetic 16K Metal | ~3.87 GB |

Automatic model or tokenizer updates are prohibited. Execution must load the pinned local MLX directory and refuse a fingerprint mismatch.

Scientific `approval_status` remains `feasibility_gate_selected` until a later human step sets execution authorization. This protocol does **not** set `approval_status: approved`.

---

## 5. Token accounting

The numerical budget is **document-context tokens only**, counted with the pinned Llama tokenizer (`encode(..., add_special_tokens=False)`).

Log, for every item-condition:

| Quantity | Definition |
|---|---|
| Requested evidence/context budget | One of 512, 1024, 2048, 4096, 8192, 16384 |
| Retrieved evidence tokens | Actual document-context token count after nesting, dedup, separators, and clip (`actual_document_tokens`) |
| Question tokens | Question text tokens inside the user message |
| Choice tokens | A–E option tokens |
| Instruction / chat-template tokens | System message + special tokens added by the official Llama 3 instruct chat template |
| Total prompt tokens | Full formatted prompt after `apply_chat_template` |
| Output-token allowance | `max_tokens = 64` |

**The 16K condition is 16,384 document-context tokens, not 16,384 total prompt tokens.** Feasibility used ~16.5k *total* prompt tokens. Do not equate those measurements.

If the unique nested stream is shorter than the requested budget, use all available tokens and record `truncated_to_budget=false` and `all_available_tokens`. Do not pad with unrelated text.

---

## 6. Frozen document-context grid

Requested document-context caps:

`512 ⊆ 1024 ⊆ 2048 ⊆ 4096 ⊆ 8192 ⊆ 16384` (token-sequence prefixes; see §7)

512 is retained (about two Stage-1 256-token chunks). No technical impossibility was shown.

Condition IDs:

- `llama32_3b_nested_bm25_512`
- `llama32_3b_nested_bm25_1024`
- `llama32_3b_nested_bm25_2048`
- `llama32_3b_nested_bm25_4096`
- `llama32_3b_nested_bm25_8192`
- `llama32_3b_nested_bm25_16384` (**primary reference / comparator**)

The 16384 arm is `min(all unique nested-BM25 tokens, 16384)`, not repository-order long context.

**Secondary (not in the default Stage B/C accuracy matrix):** repository-order same-patient truncation at 16384 (`long_same_patient_repo_order_16k`). Justification: Stage-1’s long condition used repository file order, which can differ from BM25 rank order. Including it in the primary curve would confound amount with presentation order. It may be added only under a documented amendment and remains secondary.

---

## 7. Nested BM25 construction

### Unit of retrieval

Same-patient notes are chunked with the **Llama** tokenizer: **256-token** windows, **32-token** overlap, matching Stage-1 sizes but not the Qwen tokenizer. Empty notes yield no chunks.

### BM25

- Implementation: repository `cac.bm25.OkapiBM25`
- `k1 = 1.5`, `b = 0.75`
- Query: **question text only**
- BM25 lexical tokens: alphanumeric lowercase regex (independent of Llama subwords; documented mismatch)
- One ranking per question, frozen before reader inference
- Tie-break: higher score first, then `repo_index`, then `chunk_index`, then original list index (`cac.neighborhood.rank_bm25`)

Gold labels, gold document ids, CSV spans, and answer-choice strings must not enter the query or the packing rule.

### Nested meaning (exact)

1. Rank chunks once.
2. Walk the ranking and retain only **uncovered source-token intervals** (overlap deduplication in chunk token space). Later overlapping windows contribute only the still-uncovered suffix/prefix. Empty remainders are skipped (not a skip-for-fit).
3. Concatenate unique units in **rank encounter order**. Insert the frozen document separator between units that are not a contiguous same-note token continuation. Contiguous same-note unique runs concatenate without a separator. Separators count toward the document budget via their Llama token ids.
4. Form one maximum token-id stream. Every smaller budget is the **exact token-id prefix** of that stream, clipped to the requested budget (partial final unit **permitted**).
5. Do not independently retrieve at each budget. Do not reorder earlier units when the budget grows. Do not skip a non-fitting unit to pack a later shorter one (`stop_without_skipping` after clip).

Therefore the document-context token sequence at budget B is an exact prefix of the sequence at every larger budget, except when a larger budget is identical because the stream is already exhausted.

### Other rules

- Short/empty records: run with empty documents; flag `empty_document_context`; never pad.
- Maximum record: cap 16384 document tokens; flag if more unique tokens existed.
- Presentation order: **BM25 unique-stream order**, not chronology and not repository order.
- Context hash: SHA-256 of ranking hash + requested budget + document token-id list. Must reproduce after restart given the same tokenizer, chunks, and question.
- Rankings, packs, and hashes are frozen before reader inference.

---

## 8. Complexity rubric (pre-answer; model-independent)

Labels use annotation/record **structure**, never Llama correctness. Rubric frozen now. **Application is deferred** until execution authorization because assigning labels requires the Task-1 annotation CSV / metadata. This freeze does **not** open those files.

Strata (binary / tertile as listed):

1. Supporting documents: 1 vs ≥2 distinct supporting `text_id`s.
2. Supporting intervals: 1 vs ≥2 merged CSV intervals.
3. Annotated evidence mass: tertiles of total annotated character length, cutpoints frozen on the **development 40** only, then applied unchanged to Stage C.
4. Concentrated vs distributed: one merged interval in one note vs otherwise.
5. Relative evidence position: tertiles of `(answer_start − text_start) / (text_end − text_start)` on the primary supporting interval; development cutpoints only.
6. Patient-record length: tertiles of total note characters (development cutpoints).

Most Task-1 items have a single supporting document (planning memo: 35/40 development, 142/160 reserved). **Subgroup findings are exploratory.** Do not make strong claims from small cells. Require ≥2 patient clusters in a cell before even descriptive stratum contrasts. One-event vs multi-event reasoning is **not** coded here (would need question text).

---

## 9. Outcomes

**Primary:** Task-1 MCQ accuracy at each nested budget (eligible denominator = all scheduled items; see failures).

**Secondary:** valid-output rate; conservative accuracy treating invalid/OOM/technical failure as incorrect; actual document-context tokens; total prompt tokens; supporting-document inclusion; CSV exact-span coverage; partial-span coverage; fraction of selected source tokens/characters outside merged annotated evidence; incorrect→correct and correct→incorrect transitions vs the next larger budget and vs 16384; answer stability (same parsed letter as next budget); end-to-end latency; time to first token if the MLX generator exposes it honestly (else report NA, do not invent); peak Metal / unified memory; process RSS; accuracy gained per additional 1,000 actual document tokens (adjacent budgets); additional median latency per additional 1,000 tokens; accuracy/latency Pareto frontier (non-dominated budgets using clustered intervals, not peak-accuracy shopping).

Energy is **out of scope** unless a later approved measurement exists.

Coverage and “outside annotated evidence” are **oracle diagnostics**. They may be computed only after packs exist and must not influence packing.

---

## 10. Appropriate-amount rules (engineering, not clinical safety)

Reference: `llama32_3b_nested_bm25_16384`.

**Smallest sufficient budget (primary −5 pp).** Smallest k in {512, 1024, 2048, 4096, 8192} such that **k and every larger tested budget** have patient-clustered bootstrap 95% percentile CI lower bound for `acc(k) − acc(16384)` ≥ **−5 percentage points**. Isolated accidental passes are rejected by the “every larger also passes” clause. Simultaneous CIs are taken from the **same** cluster-resamples (one bootstrap world). This is an **engineering** margin, not a clinical-safety threshold.

**Sensitivity:** repeat the same rule at **−10 pp**, labelled sensitivity only.

**Stage B (4 patients):** compute the statistic for engineering checks; **do not declare** a confirmatory smallest-sufficient budget.

**Saturation.** Smallest k such that (i) k meets the −5 pp engineering rule against 16384, and (ii) for every larger tested m, the point estimate `acc(m) − acc(k)` is **< 2.0 pp**. Do not select the budget with the highest observed accuracy after seeing results.

**Harm (confirmed).** An adjacent step k → k+1 is confirmed harmful only if **both** (i) point estimate `acc(k+1) − acc(k)` ≤ **−5 pp** and (ii) the clustered 95% CI for that paired difference lies entirely below 0. Smaller downturns may be described, not called confirmed harm.

**Retrospective per-question minimum.** First budget that is correct and remains correct at all larger budgets is an **oracle diagnostic** only (uses the label; not deployable).

**Deployable stopping policy.** Any method using only pre-answer signals is **out of scope** and must not be implemented in this sweep.

---

## 11. Statistical analysis

**Unit:** patient cluster.

| Set | Patients | Role |
|---|---|---|
| Development 40 | 4 | Stage B: descriptive + engineering validation; no strong inference |
| Previous reserved 160 | 16 | Stage C: exploratory post-confirmatory clustered bootstrap; not new confirmation |

- Bootstrap seed: `20260914`
- Replicates: 10,000
- Paired: same items across budgets
- Multiplicity: Holm on the five adjacent McNemar exact tests (transition family, secondary). Primary smallest-sufficient rule uses the simultaneous clustered CIs in §10, not Holm.
- OOM, parser failure after retry, and technical failure: **unsuccessful** on the primary denominator. Complete-case analysis is secondary only. Never silently drop failures.
- Missing scheduled item: unsuccessful.
- Confidence intervals: patient-clustered percentile bootstrap for accuracy and paired differences (percentage points).
- Transition counts: descriptive plus the Holm McNemar family.

---

## 12. Efficiency measurement

Subset rule (no Llama correctness): **question index 0** for every patient in the authorized split (Stage B: 4 items; Stage C: 16 items). Same rule as Stage-1 efficiency, new seed for budget order.

- 3 warm-ups excluded; 5 measured repetitions
- Do not reuse accuracy-matrix generations as timing repeats
- Timed budget order: randomized per patient using `numpy` Generator seed `20260914 + patient_index`, logged
- Model: load once per process; load time logged separately; **no KV-cache reuse across items or budgets** on timed repeats
- AC power required; abort if on battery unless a written operator deviation is logged
- Low Power Mode must be off; log `pmset` thermal/battery lines
- End-to-end: from generate call start to last token; TTFT if backend returns a true first-token timestamp, else NA
- Peak Metal and process RSS as in the feasibility gate
- Resume-safe per-repeat timing checkpoints (`timing_checkpoints/`)
- Warm-ups: synthetic nonclinical prompts or already-authorized completed items only — never unauthorized LongHealth

**Call and runtime estimates (planning only; synthetic 58 s 16K is feasibility, not a result):**

| Stage | Accuracy gens | Timing gens (3+5) | Total gens | Planned mixed-budget wall | Worst-case if every call is ~58 s |
|---|---|---|---|---|---|
| B | 40×6 = 240 | 4×6×8 = 192 | 432 | ~2–4 h | ~7 h |
| C | 160×6 = 960 | 16×6×8 = 768 | 1728 | ~8–12 h | ~28 h |

Expected 16K Metal ~4 GB class (feasibility 3.87 GB). Storage: gitignored predictions/contexts; checkpoints without restricted text; < 2 GB expected.

---

## 13. Prompt, parser, decoding

- Prompt version: `llama32_3b_mcq_v1` (`configs/prompts/llama32_3b_mcq_v1.json`; also `cac.prompts.TEMPLATES`)
- Chat template: official Llama 3 instruct template from the pinned tokenizer; do not update
- Parser: `fixed_a_e` after stripping `<think>...</think>` if present (`cac.parse.parse_letter`)
- Invalid / two letters: invalid; one retry at identical settings; still incorrect if invalid
- `max_tokens`: 64
- Temperature 0; sampling off; greedy
- Seed: not used for sampling (greedy). Analysis seed `20260914`
- Stop sequences: generator defaults plus end-of-turn tokens from the official template
- **Thinking / hidden reasoning is disabled.** Llama 3.2 3B Instruct is not a Granite thinking model; do not enable extra analysis modes. Strip accidental tags before scoring so they cannot define the letter. Timed output includes all generated tokens; enabling thinking would contaminate latency — another reason it stays off.

Do not tune this prompt on LongHealth during this freeze.

---

## 14. Execution controls

- Deterministic greedy decoding as above
- Truncation detection: formatted prompt token count must equal tokenizer count; generation `max_tokens` hit is logged, not a silent document clip
- Failure/retry: one parser retry; OOM not retried at a smaller budget (would break the factor)
- Run ID immutable, e.g. `context_budget_sweep_stage_b_v1` only after authorization
- Atomic per-item-condition and per-timing-repeat checkpoints; skip completed pairs; refuse silent overwrite (`cac.checkpoints.CheckpointStore`)
- Identity includes protocol hashes, model revision, tokenizer fingerprint, ranking hash, context hash
- Resume after crash/power loss
- Interim `metrics.json` accuracy hidden until status `completed`
- Failure log `logs/technical_failures.jsonl`
- Completion fingerprint over the finished matrix
- Execution file must remain false until a human sets it

Accuracy matrix order: patients in split order; budgets **ascending** (nested). Timing order: randomized budgets (§12).

---

## 15. Leakage prevention

Frozen before any Llama LongHealth output: question sets (existing split manifest only), BM25 ranking rule, budget packs rule, scoring, complexity rubric, exclusions (Task 2/3; Granite; Qwen; Groq; no-context arm).

No prompt, BM25, budget, or scoring change after comparative answers except a documented technical amendment before Stage C.

---

## 16. Governance

`scientific_execution_authorized: false` and `execute_inference: false` until explicit human authorization. Opening LongHealth or running the sweep without that file set is a protocol violation. Historical Stage-1 runs must not be modified.

---

## 17. What this freeze does not do

It does not authorize Stage B/C, open Task 2/3, implement a deployable selector, claim energy, or treat Qwen Stage-1 numbers as the compliant curve.
