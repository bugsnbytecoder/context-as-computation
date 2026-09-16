# Stage B Task-1 development-40 nested-BM25 context-budget sweep

**Status:** completed; execution authorization consumed and closed; pending human interpretation  
**Protocol:** Context-Budget Sweep Protocol v1.1 (freeze commit `60e9177`)  
**Authorization:** historical Stage B authorization by Nirman Khadka; live execution flags are now false  
**Approved Stage A commit:** `4618150`  
**Starting commit:** `4618150f3d25c9c0703533158d5f289ee2300e6d`  
**Execution closeout commit:** `9d3ba8e39d194c39155de855160f4469153dafa8`  
**Scope:** LongHealth Task 1, 40 development questions, patients `patient_02`, `patient_04`, `patient_07`, `patient_14`. Stage C and Tasks 2/3 were not opened.

This is an exploratory, descriptive development run. It is not confirmatory research and cannot support clinical claims.

## Execution

- Reader: `meta-llama/Llama-3.2-3B-Instruct` revision `0cb88a4f764b7a12671c53f0838cd831a0843b95`
- Local MLX 4-bit affine group-64 artifact; `HF_HUB_OFFLINE=1`
- Prompt `llama32_3b_mcq_v1`; greedy; max 64 output tokens; parser `fixed_a_e`
- Accuracy: 280 unique generations (40 × 7; no identical-prompt collapse)
- Timing: 224 calls (4 × question index 0 × 7 budgets × 8); 3 discarded warm-ups and 5 measured; no KV-cache reuse
- Technical failures / retries: 0
- Truncation: `no_silent_truncation_verified: true` on unique accuracy executions
- P_0 document tokens: 0 on all 40 items
- Requested 16384 label retained. Mean effective document tokens: 11381.45; maximum effective document tokens: 12379. Records were shorter than 16,384 unique document tokens. Narrative wording: the requested 16K condition, representing the maximum available nested context for these records.

Sanitized aggregates: `docs/planning/stage_b_sanitized_aggregates.json`. Protected prompts, notes, and completions remain gitignored.

## Descriptive results (not confirmatory)

Accuracy (failure-as-unsuccessful; n=40): P_0 2.5% (1/40; 5 valid, 35 invalid); 512 72.5%; 1024 75.0%; 2048 80.0%; 4096 82.5%; 8192 77.5%; requested 16384 / max-available 80.0%.

Four-patient clustered intervals are unstable and descriptive only.

Primary smallest 16K-equivalent (−5 pp, k and all larger): **No tested budget met the frozen 16K-equivalence criterion.** Not clinical sufficiency.

Sensitivity −10 pp (labelled separately): smallest qualified requested budget **2048**.

Exploratory empirical best point estimate: **4096**. This is not the new reference.

Adjacent harm threshold: not met (no Stage B harm signal wording). The 4096→8192 change is a descriptive adjacent decline of 5.0 percentage points. It is not a plateau, not a harm finding, and is not statistically established because its diagnostic clustered interval includes zero.

**No plateau was identified under the frozen protocol definition.** Plateau/saturation designation depends on the frozen 16K-equivalence requirement; no tested budget met that criterion.

Complexity strata are exploratory descriptive summaries only. All four-patient results are descriptive and unstable.

## Interpretation

- Retrieval substantially improved performance compared with zero context.
- Accuracy did not increase monotonically as more BM25 context was added.
- The highest observed accuracy occurred at the requested 4096-token condition.
- The requested maximum-context condition had the same point accuracy as 2048 while requiring substantially more time and memory.
- These observations are consistent with the professor's idea that selecting an appropriate amount of information may matter.
- The development run cannot establish an optimal context amount, confirm harm, or support clinical or broader claims.

## Governance closeout

Live execution state: Stage B consumed and closed. `scientific_execution_authorized`, `execute_inference`, `execute_longhealth_inference`, `stage_b_longhealth_authorized`, and `stage_a_synthetic_authorized` are false. Stage C and Tasks 2/3 remain unauthorized. Immutable history retains that Nirman Khadka authorized Stage B, the authorization scope, the execution commit, timestamps, and the completed run identity.

## Zotero

Local Zotero note content updated. Live Zotero API synchronization is pending because of HTTP 401. Scientific results are unaffected. The synchronization issue is administrative and is not a reason to rerun Stage B.

## Security

No protected item text is in this file, the workbook, or Zotero. Weights, `.env`, LongHealth files, packs, and raw outputs were not committed.
