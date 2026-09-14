# Stage-1 Task-1 Reserved Protocol

**Version:** 1.1 (Amendment 1)  
**Status:** Frozen for Nirman’s review. Not authorized for reserved-patient execution.  
**Protocol ID:** `stage1_task1_reserved_protocol`  
**Date:** 2026-09-14  
**Project:** Context as Computation: Compression-Aware Clinical Note Selection for Edge-Deployed Small Language Models  
**Machine-readable twin:** `configs/stage1_task1_reserved_protocol.json`  
**Amendment record:** `docs/protocols/STAGE1_TASK1_RESERVED_PROTOCOL_AMENDMENT_1.md`

v1.0 hashes (historical, do not rewrite):

- Document SHA-256: `3345e0c1f52c2944c1fbcea6d6aec7258e61902f4113c05787ed67096aaa8697`
- Configuration SHA-256: `26489f4ffc5cd9d3188795c1cd49ba385365a785e5a8296fd3cb5eea671fb554`

This document freezes the final LongHealth Task-1 reserved-patient evaluation. It contains no benchmark examples and no clinical note text.

Readers are locally executed on constrained Apple-silicon hardware. Permitted hardware claims are limited to the measured MacBook Air configuration. Do not describe the models as generally “edge-deployed.”

Do not load reserved questions, generate reserved contexts, run retrieval, or run inference until Nirman explicitly approves this frozen protocol **and** a separate execution-authorization file is flipped. Do not amend this protocol solely to authorize execution.

---

## 1. Study purpose

Estimate whether a frozen 2,048-token BM25 neighborhood-1 selector can keep Task-1 multiple-choice accuracy close to a 16,384-token same-patient long context on held-out LongHealth patients, using Qwen2.5 readers locally executed on constrained Apple-silicon hardware, while also reporting tokens, latency, memory, and evidence-coverage diagnostics.

This is a confirmatory reserved-set evaluation of selectors already frozen on development patients. It is not a new selector search.

---

## 2. Dataset and immutable revision

- Adapter: LongHealth Task 1 (fictional restricted notes; not training data).
- Path: `inspection/LongHealth/data/benchmark_v5.json` (gitignored).
- Immutable dataset revision: `479922279ce8fa528fe2cd87d854c6a2f8365d21`.
- Split manifest: `data/manifests/dev_reserved_split.json` (patient IDs only; no note text).
- Canonical CSV evidence intervals: `inspection/LongHealth/data/answer_locations.csv` (document-relative exclusive offsets). Used after selection for coverage. Used as the sole span source for diagnostic padded-span-oracle **construction**.
- JSON `answer_location` fractional spans label CSV/JSON agreement, disagreement, or annotation unavailable. They do not rebuild oracle contexts.

Do not publish examples. Do not use LongHealth as training data.

---

## 3. Development / reserved separation

Development patients (excluded from this evaluation):

- `patient_02`, `patient_04`, `patient_07`, `patient_14`

Reserved patients (evaluation population after approval):

- `patient_01`, `patient_03`, `patient_05`, `patient_06`, `patient_08`, `patient_09`, `patient_10`, `patient_11`, `patient_12`, `patient_13`, `patient_15`, `patient_16`, `patient_17`, `patient_18`, `patient_19`, `patient_20`

Frozen question indices for Task 1, taken from the split manifest without inspecting item text: `[0, 1, 2, 3, 4, 5, 6, 7, 8, 9]`.

Development items must not enter the reserved analysis. Reserved items must not have been used for selector development, packing-rule changes, prompt edits, or threshold setting.

---

## 4. Eligibility and exclusion rules

Include a reserved item if and only if:

1. The patient ID is in the reserved list.
2. The question index is in the frozen Task-1 index list.
3. The item is mechanically loadable under the frozen dataset revision.

Exclude:

- All development-patient items.
- Non-Task-1 items.
- Items that fail schema validation.
- Any item whose patient ID is unknown to the frozen split.

If an expected reserved index is missing, log a protocol deviation, omit that item, and do not substitute another question index or another patient. Omitted missing-index items are protocol deviations, not silent OOM drops.

---

## 5. Exact models and revisions

Primary reader:

- Repository: `mlx-community/Qwen2.5-3B-Instruct-4bit`
- Revision: `4f83f8f146fdf28b512a06562b671d7af4fab457`
- Quantization: MLX 4-bit
- Backend: local MLX only
- Tokenizer: the tokenizer shipped with that revision (Qwen2.5 Instruct; development check: vocab size 151665)

Scale-comparison reader:

- Repository: `mlx-community/Qwen2.5-1.5B-Instruct-4bit`
- Revision: `8b403126fc14f14cfc99bb4cfa72ecbc129ea677`
- Quantization: MLX 4-bit
- Backend: local MLX only
- Tokenizer: the tokenizer shipped with that revision (same vocab fingerprint as the 3B reader in development)

No other model, revision, quantization, or remote API is permitted under this protocol.

---

## 6. Exact selectors

Candidate selector: `bm25_neighbor_1_2048`

- Question-text-only Okapi BM25 (`k1=1.5`, `b=0.75`).
- Chunks of 256 tokens with overlap 32.
- Same-document previous and next neighbors of width 1.
- Pack to a 2,048 document-token budget, then reorder to repository order.
- No gold documents, labels, options, spans, or correctness in the query or packing rule.

Baseline selector: `bm25_2048`

- Same BM25 ranking, chunking, and 2,048-token pack without neighborhood expansion.

Long-context comparator: `long_same_patient_16k`

- Concatenate same-patient documents in repository (file/index) order.
- Take the first 16,384 document tokens using the frozen reader tokenizer and the same separator accounting as packing.
- Do not claim the order is chronological.
- Do not describe this condition as “recent context.”

Diagnostic oracle (not a deployable method): `span_oracle_padded`

- Construct padded gold-span context from **CSV document-relative exclusive offsets** (`span_pad_tokens=64`).
- JSON fractional spans are not used to build the context.
- Report all mechanically valid annotations and, separately, the CSV/JSON agreement subset on the **same** predictions and the **same** constructed contexts. The agreement subset is a filter, not a newly optimized oracle.
- Do not describe this condition as a practical or deployable selector.

---

## 7. Prompt and parser

- Prompt template: `oracle_gate1_fixed_v1`
- Parser: existing fixed A–E letter parser
- Output restriction: a single choice among A–E
- No prompt wording change after this freeze
- No parser change after reserved outputs are seen

---

## 8. Token budgets and token accounting

- Practical and baseline **document** budget: 2,048 tokens counted with the condition’s reader tokenizer.
- Document separators (`DOC_SEPARATOR`) **count** toward the document budget when they are inserted between packed chunks or concatenated documents.
- The question, answer choices, system prompt, chat template tokens, and generation `max_tokens` allowance are **outside** the document budget. Report them as total prompt tokens (and generation tokens) separately from document tokens.
- Long same-patient **document** budget: 16,384 tokens, same tokenizer and separator rule.
- Chunk size: 256 tokens. Chunk overlap: 32 tokens. Span-oracle pad: 64 tokens.
- Packing uses sequential fit: if the next candidate chunk (plus separator if needed) would exceed the frozen document budget, **stop**. Do not skip to a later smaller chunk. Do not exceed the frozen budget.
- Do not change budgets after seeing reserved results.

---

## 9. Decoding configuration

- Temperature: 0.0
- Sampling: off
- Decoding: greedy
- `max_tokens`: 64
- Random seed for analysis and any required MLX seed: `20260912`
- Three warm-up generations per loaded model are excluded from formal latency. Warm-ups must use a synthetic fixture or an already completed development artifact. They must not require reserved content before authorization.
- Formal accuracy uses one greedy decode per item per condition

---

## 10. Experimental matrix

Primary 3B conditions:

1. 3B + BM25 neighborhood-1 at 2,048 tokens
2. 3B + ordinary BM25 at 2,048 tokens
3. 3B + long same-patient context at 16,384 tokens

Scale-comparison conditions:

4. 1.5B + BM25 neighborhood-1 at 2,048 tokens
5. 1.5B + ordinary BM25 at 2,048 tokens

Diagnostic oracle conditions:

6. 3B + padded span oracle
7. 1.5B + padded span oracle

Prohibited in this study: random context, repository-head truncation, dense BGE retrieval, capped-neighbor packing, anchor-preserving neighborhood, CLEAR, QCCS, 7B, Groq, Llama, any other neighborhood width, and any other budget.

---

## 11. Primary and secondary outcomes

Primary outcome:

- Task-1 multiple-choice accuracy (valid parsed letter equals gold letter), using the conservative denominator in Section 14.

Secondary outcomes:

- Valid-output rate
- Invalid-output rate
- Ambiguous-output rate
- Supporting-document inclusion
- CSV exact-span coverage
- JSON exact-span coverage
- CSV/JSON agreement-subset exact coverage
- `answer_without_gold_document_rate`: number of produced answers whose selected context contains no gold supporting-document ID, divided by all eligible items. Report correct and incorrect answers separately inside this category. This is a **document-coverage proxy**, not a direct factual-support or hallucination measurement.
- Document tokens and total prompt tokens (separate)
- `budget_utilization_2048` = selected document tokens / 2048
- `budget_utilization_16384` = long-context document tokens actually presented / 16384
- `compression_ratio_vs_actual_long` = selected document tokens / actual long-context document tokens presented for the same item
- `token_reduction_vs_actual_long` = 1 − compression_ratio_vs_actual_long
- Do not use 16,384 as the only compression denominator when the available long context is shorter.
- Selection latency, generation latency, end-to-end latency
- Peak Metal memory
- Process maximum RSS

---

## 12. Statistical-analysis plan

Questions from one patient are not independent. Patient is the clustering unit.

Descriptive:

- Item-level accuracy with Wilson 95% intervals.
- Per-patient accuracy.

Primary uncertainty:

- Patient-clustered bootstrap percentile 95% intervals for accuracy and for paired accuracy differences.
- Resample reserved patients with replacement; include all eligible Task-1 items from each sampled patient.
- Fixed seed `20260912`.
- At least 10,000 bootstrap replicates.

Precision with 16 patient clusters (no reserved outcomes used):

- Sixteen clusters is a small number for a clustered bootstrap. Interval width will be large, the effective sample size is closer to 16 patients than to 160 items, and a −5 pp non-inferiority margin may be undetectable even if the point estimate is near zero. This is a design limitation, not a result. Do not change either margin after seeing reserved data.

Primary hypothesis (3B neighborhood-1 minus 3B long 16K):

- Strict non-inferiority margin: −5 percentage points.
- Sensitivity margin: −10 percentage points.
- These are prespecified **engineering accuracy-retention thresholds** for a fictional MCQ benchmark. They are not clinically validated safety margins. Passing them does not establish clinical equivalence or clinical safety.
- Declare non-inferiority only if the clustered-bootstrap 95% interval’s lower bound lies above the prespecified margin.
- Do not declare non-inferiority from a point estimate alone.

Secondary comparisons (item-level McNemar exact tests are secondary; clustered bootstrap differences are the uncertainty of record):

1. 3B neighborhood versus 3B BM25
2. 1.5B neighborhood versus 1.5B BM25
3. 1.5B neighborhood versus 3B long context
4. 1.5B versus 3B under identical BM25 contexts
5. 1.5B versus 3B under identical neighborhood contexts
6. Practical selectors versus span-oracle diagnostics (3B neighborhood vs 3B span oracle; 1.5B neighborhood vs 1.5B span oracle), labeled diagnostic

Multiple-testing:

- Holm correction applies to the family of secondary comparisons listed above.
- The primary non-inferiority test is specified separately and is not folded into the Holm family.
- Report effect sizes in percentage points.
- Do not claim statistical significance from raw accuracy differences without the prespecified interval and, for secondaries, the Holm-adjusted procedure.

Paired counts (both correct, A-only, B-only, neither) must be reported for every paired comparison.

---

## 13. Efficiency-measurement plan

Efficiency subset, chosen without opening reserved content:

- One Task-1 item per reserved patient.
- The item is the frozen question index `0` from `question_numbers`.
- Do not replace index `0` using answer text, note text, difficulty, or coverage.

Mandatory timed conditions (none optional):

1. 3B neighborhood-1 2048
2. 3B BM25 2048
3. 3B long same-patient 16K
4. 1.5B neighborhood-1 2048

Timing protocol:

- Three warm-up generations excluded from formal timing. Warm-ups use a synthetic fixture or a completed development artifact, not unauthorized reserved content.
- Five measured repeats per subset item per timed condition.
- Identical selected context and prompt on every repeat.
- Report mean and median of the five repeats.
- Record selection time, generation time, end-to-end time, and input tokens.
- Record time to first token only if the installed MLX streaming path provides it reliably; otherwise record it as unavailable and do not impute.
- Record peak Metal memory and process maximum RSS.

Energy is optional. Do not claim energy or joules unless an approved, reliable measurement method is added in a later protocol amendment.

---

## 14. Technical-failure and OOM policy

- A technical error may be rerun only with the identical configuration.
- Log the original failure and the rerun; do not silently replace the failure record.
- **Primary accuracy denominator:** all eligible reserved items remain in the denominator.
- An item-level out-of-memory or generation failure counts as **unsuccessful** in the conservative primary accuracy analysis.
- Report OOM counts and other technical failures separately.
- Complete-case accuracy (excluding OOM/technical items) may appear only as a **secondary sensitivity** analysis.
- If an entire condition cannot run because the model cannot load, report **no accuracy estimate** for that condition and classify it as a hardware-feasibility failure.
- Never silently remove OOM items from the primary denominator.
- Parser failures remain incorrect/invalid unless a verified software malfunction is documented before changing code, in which case the study is paused for a protocol amendment.
- No prompt correction after reserved outputs are seen.
- No selector, budget, chunk, overlap, or BM25-parameter change.
- No model substitution without declaring a new study.

---

## 15. Missing-output policy

- Empty, non-A–E, or multi-letter outputs are invalid or ambiguous under the frozen parser and count as incorrect for accuracy.
- They remain in the valid-output and invalid/ambiguous secondary rates.
- Do not impute letters.
- Do not drop items because the model abstained.
- Item-level OOM follows Section 14 (unsuccessful in the primary analysis, retained in the denominator).

---

## 16. Reproducibility requirements

- Pin dataset, model, and prompt revisions listed here.
- Store config hash, git commit, hardware snapshot, and checksums in an immutable run directory.
- Do not overwrite completed runs.
- Predictions and selected contexts remain gitignored.
- Question order is the reserved-patient sort order from the split manifest, then increasing question index.
- Analysis seed `20260912` and ≥10,000 clustered bootstrap replicates.
- Execution authorization lives in `configs/stage1_task1_reserved_execution.json`, not in this protocol document.

---

## 17. Rules preventing additional tuning

- No further selector development on the 40 development questions.
- No packing-rule, budget, prompt, or parser change after reserved outputs exist.
- No threshold, margin, or hypothesis change after unblinding reserved accuracy.
- Development metrics may be cited only as historical context, not as a reason to alter this matrix.
- Capped-neighbor and anchor-preserving packing are closed development attempts and are excluded.
- Do not edit this protocol solely to set `reserved_evaluation_authorized`.

---

## 18. Permitted claims

After a completed reserved run that follows this protocol, permitted claims are limited to:

- Descriptive reserved Task-1 accuracy, coverage, and efficiency under the frozen conditions, on the measured MacBook Air Apple-silicon configuration.
- Clustered-bootstrap intervals and, when the interval rule is met, non-inferiority of 3B neighborhood-1 versus 3B long 16K at the prespecified **engineering** margin on this fictional MCQ benchmark.
- Holm-adjusted secondary comparisons as specified.
- Hardware feasibility (including OOM) on that measured setup.
- The statement that span-oracle conditions are diagnostic upper bounds on evidence packing, not deployable methods.
- Compression claims only when `compression_ratio_vs_actual_long` and related budget-utilization metrics are reported as defined.

---

## 19. Prohibited claims

Do not claim:

- Generalization beyond LongHealth Task 1 or beyond these 16 reserved patients.
- Clinical utility, clinical safety, clinical equivalence, or deployment readiness.
- That the models are generally edge-deployed beyond the measured local MacBook Air configuration.
- That neighborhood-1 is optimal among all possible selectors.
- That span oracle is a practical retrieval system.
- That `answer_without_gold_document_rate` measures hallucination or factual support.
- Statistical significance from an unadjusted raw percentage-point gap.
- Energy savings without measured energy.
- Equivalence or non-inferiority if the clustered-bootstrap lower bound is at or below the margin.
- Compression against 16,384 tokens when the actual long context for an item is shorter, without also reporting the actual-long denominator.

---

## 20. Stop conditions

Stop and do not continue to Task 2, Task 3, paper writing, or another selector if any of the following occur before approval:

- Reserved data are loaded without written approval and a true execution-authorization file.
- A selector, prompt, parser, budget, or model is changed.
- Groq or another remote model is called.
- Development patients are reused for tuning.

After approval, stop the reserved evaluation and pause for a protocol amendment if:

- Dataset or model revision cannot be verified.
- Reserved/development leakage is detected.
- A software defect requires a prompt or parser change.
- Hardware cannot load a primary 3B condition (report feasibility; do not invent accuracy).

This protocol does not authorize execution. Execution requires Nirman’s explicit approval of version 1.1 **and** a separate authorization record.
