# Stage C Task-1 remaining-160 nested-BM25 context-budget sweep

**Status:** completed, pending human review  
**Protocol:** Context-Budget Sweep Protocol v1.1 (freeze commit `60e9177`)  
**Authorization:** historical Stage C authorization by Nirman Khadka on professor direction to test more patients first; live execution flags are now false  
**Starting commit:** `d6a19642b2f5e6d99792ec6e88b5521408d8b663`  
**Scope:** LongHealth Task 1 only, 160 remaining questions, 16 patients not used in Stage B. Stage B patients `patient_02`, `patient_04`, `patient_07`, `patient_14` were excluded. Tasks 2/3 and Stage D were not opened.

This is an exploratory post-confirmatory development expansion. It is not a new confirmation set and cannot support clinical claims.

## Execution

- Reader: `meta-llama/Llama-3.2-3B-Instruct` revision `0cb88a4f764b7a12671c53f0838cd831a0843b95`
- Local MLX 4-bit affine group-64; MLX 0.32.2; MLX-LM 0.31.3; `HF_HUB_OFFLINE=1`
- Weight blob SHA-256 `model.safetensors` = `69111688464f655efd55cd444df44ecd265ac4c2d27d9d77741c53f141f3c395`
- Prompt `llama32_3b_mcq_v1`; greedy; max 64 output tokens; parser `fixed_a_e`
- Accuracy: 1,120 unique generations (160 × 7; no identical-prompt collapse)
- Timing: 896 calls (16 × question index 0 × 7 budgets × 8); 3 discarded warm-ups and 5 measured; no KV-cache reuse
- Technical failures / retries: 0
- Truncation: `no_silent_truncation_verified: true` on unique accuracy executions
- P_0 document tokens: 0 on all 160 items
- Requested 16384 label retained. Mean effective document tokens: 11346.5875; maximum effective document tokens: 12642. Records were shorter than 16,384 unique document tokens. Narrative wording: the requested 16K condition, representing the maximum available nested context for these records.

Accuracy finished in a first session (~25,995 s). Timing was resumed in a second local session and finished 896/896 (~18,221 s). Combined wall time is about 12.3 hours of inference, plus pack construction.

Sanitized aggregates: `docs/planning/stage_c_sanitized_aggregates.json`. Protected prompts, notes, and completions remain gitignored.

## Descriptive results (not confirmatory)

Accuracy (failure-as-unsuccessful; n=160): P_0 5.0% (8/160; 17 valid, 143 invalid); 512 63.125%; 1024 68.75%; 2048 70.625%; 4096 70.625%; 8192 67.5%; requested 16384 / max-available 70.625%.

Sixteen-patient clustered intervals are exploratory and descriptive only.

Primary smallest 16K-equivalent (−5 pp, k and all larger): **No tested budget met the frozen 16K-equivalence criterion.** Not clinical sufficiency.

Sensitivity −10 pp (labelled separately): smallest qualified requested budget **1024**.

Exploratory empirical best point estimate: **2048**, by the frozen smaller-budget tie-break. 2048, 4096, and requested 16384 share the same 70.625% point estimate. This is not the new reference.

Adjacent harm threshold: not met. The 4096→8192 change is a descriptive adjacent decline of 3.125 percentage points; its diagnostic clustered interval includes zero.

**No plateau was identified under the frozen protocol definition.** Plateau/saturation designation depends on frozen 16K-equivalence; no tested budget met that criterion.

Complexity strata are exploratory descriptive summaries only.

## Timing and memory (question index 0; 80 measured calls per budget)

Mean end-to-end seconds: P_0 1.98; 512 3.60; 1024 5.51; 2048 9.80; 4096 19.24; 8192 41.35; requested 16384 60.99. Mean peak Metal GB rose from about 2.03 at P_0 to about 3.40 at requested 16384.

## Pooled analysis

Not performed. Frozen protocol v1.1 does not authorize a pooled 200-item / 20-patient primary analysis. A versioned analysis decision is required.

## Governance closeout

Live execution state: Stage C consumed and closed. Scientific inference flags are false. Stage B remains closed. Tasks 2/3 remain unauthorized. Immutable history retains that Nirman Khadka authorized Stage C for the remaining 160 Task-1 items.

## Zotero

Local Zotero note content updated. Live Zotero API synchronization is pending because of HTTP 401. Scientific results are unaffected.

## Security

No protected item text is in this file, the workbook, or Zotero. Weights, `.env`, LongHealth files, packs, and raw outputs were not committed.
