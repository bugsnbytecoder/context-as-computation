# Stage-1 Scientific Synthesis

**Document:** `STAGE1_SCIENTIFIC_SYNTHESIS_v1`  
**Date:** 2026-09-14  
**Project:** Context as Computation  
**Status:** Confirmatory Stage-1 Task-1 record. Not a paper draft.

**Source of truth**

| Record | Value |
|---|---|
| Reserved run | `stage1_task1_reserved_evaluation_v1_1` |
| Closeout commit | `6493756` |
| Integrity-audit commit | `437b63c` |
| Result note | Zotero `K9QKURDX` |
| Audit note | Zotero `IGPXZGVW` |
| Synthesis note | Zotero `JW68IUUH` |
| Protocol | v1.1; document hash `4967e4ee…99fec`; config hash `1d9d5798…36f6fb` |
| Coverage | Use the **corrected** independent reconstruction, not the original 0% flags |

This note consolidates verified Stage-1 findings for Nirman and for a briefing to Dr. Yunhe Feng. It does not start Task 2, Task 3, Stage 2, Groq, selector retuning, or paper writing.

---

## 1. Research question and hypothesis

**Stage-1 Task-1 question.** On held-out LongHealth Task-1 patients, can a frozen 2,048-token BM25 neighborhood-1 selector keep Qwen2.5-3B multiple-choice accuracy close to a 16,384-token same-patient long context, while reducing tokens, latency, and memory on this MacBook Air?

**Prespecified primary hypothesis (engineering, not clinical).** Let Δ = accuracy(3B neighborhood-1 2048) − accuracy(3B long 16K). Declare non-inferiority only if the patient-clustered bootstrap 95% interval’s **lower bound** lies above −5 percentage points (strict) or, as sensitivity, above −10 percentage points. Point estimates alone do not establish non-inferiority.

**Project-level hypothesis (journey plan; not tested in full here).** Under fixed task and hardware constraints, a 1–3B model with compact high-utility context can approach a stronger long-context baseline while reducing latency and memory. Stage 1 tests a **frozen selector** on **Task 1 only**. It does not test missing-information abstention, distractors, or real EHR data.

---

## 2. Dataset, split, and conditions

LongHealth Task 1, fictional restricted notes, dataset revision `479922279ce8fa528fe2cd87d854c6a2f8365d21`. Development patients (`patient_02`, `04`, `07`, `14`; 40 items) were used only for selector development. Reserved evaluation: 16 patients × question indices 0–9 = **160 items**. Non-Task-1 indices were excluded.

**Readers.** Local MLX 4-bit only: Qwen2.5-3B (`4f83f8f146…b457`) and Qwen2.5-1.5B (`8b403126fc…a677`). Prompt `oracle_gate1_fixed_v1`; greedy T=0; A–E parser. No Groq.

**Accuracy matrix (1,120 item-conditions).** 3B and 1.5B × BM25 2048, neighborhood-1 2048, and padded span oracle; plus 3B long 16K.

**Efficiency subset.** Question index 0; four timed conditions; 3 excluded warm-ups; 5 measured repeats; 320 measured records.

**Development path (not reserved results).** Oracle Gate 1: 23/40. Failure attribution: retrieval, not reader, was the development bottleneck (BM25 exact-span 52.5% vs document inclusion 97.5%; span oracle 28/40). Dense retrieval did not beat BM25. Neighborhood-1 on development: 27/40 and +15 pp exact-span vs BM25. 3B on frozen development contexts: neighborhood 27/40, BM25 24/40, oracle 32/40. Capped-neighbor was the last development selector experiment (3B 26/40) and did **not** replace the frozen Stage-1 candidate `bm25_neighbor_1_2048`.

---

## 3. Main accuracy result

**3B neighborhood-1 at 2,048 tokens achieved 71.25% (114/160) versus 76.875% (123/160) for 3B long 16K.** The difference was **−5.625 pp**, with patient-clustered bootstrap 95% CI **−11.25 to +0.625 pp** (16 clusters, 10,000 replicates, seed 20260912). Paired counts: both correct 105; neighborhood-only 9; long-only 18; neither 28.

**Non-inferiority was not demonstrated at either −5 pp or −10 pp**, because the interval’s lower bound (−11.25 pp) lies below both prespecified engineering margins. This is an engineering result on a fictional MCQ benchmark. It is not clinical equivalence, clinical safety, or a claim about real EHR notes.

Other conservative accuracies (denominator = all 160 eligible items; 0 OOM; 0 technical failures):

| Condition | Correct | Accuracy |
|---|---|---|
| 3B long 16K | 123/160 | 76.875% |
| 3B BM25 2K | 115/160 | 71.875% |
| 3B neighborhood 2K | 114/160 | 71.25% |
| 3B span oracle (diagnostic) | 115/160 | 71.875% |
| 1.5B span oracle (diagnostic) | 113/160 | 70.625% |
| 1.5B neighborhood 2K | 101/160 | 63.125% |
| 1.5B BM25 2K | 97/160 | 60.625% |

**Secondary Holm-adjusted McNemar (item-level tests; clustered intervals remain the uncertainty of record):**

- 3B neighborhood vs 3B BM25: −0.625 pp; p_holm = 1.0; **not significant**.
- 1.5B neighborhood vs 1.5B BM25: +2.5 pp; p_holm = 1.0; **not significant**.
- 1.5B neighborhood vs 3B long: −13.75 pp; p_holm = 0.00658; **significant**.
- 1.5B vs 3B on BM25: −11.25 pp; p_holm = 0.057; **not significant after Holm**.
- 1.5B vs 3B on neighborhood: −8.125 pp; p_holm = 0.266; **not significant**.
- Diagnostic neighborhood vs oracle (3B / 1.5B): p_holm = 1.0 / 0.446; **not significant**.

Sixteen patient clusters make the −5 pp margin hard to confirm even if the point estimate were near zero. That limitation was written into the protocol before unblinding.

---

## 4. Efficiency result

On the frozen efficiency subset, **median end-to-end latency was 12.8 s for 3B neighborhood versus 79.9 s for 3B long context, about a 6.2× speedup.** Peak Metal memory was about **2.42 GB versus 2.88 GB**. 3B BM25 median latency was 10.0 s; 1.5B neighborhood was 7.0 s. Mean document tokens were about 2,000 for neighborhood versus about 13,300 for long 16K. Energy was not measured and is not claimed.

Latency is from question index 0 with five repeats; accuracy is from all 160 items. Do not treat the scatter as a fully paired item-level latency curve.

---

## 5. Corrected evidence coverage

The closeout table showed 0% CSV exact-span coverage for BM25, neighborhood, and long 16K. The integrity audit showed that those values were **uncomputed saved flags** (`csv_exact` was filled only for span-oracle construction). Accuracy and timing were unaffected. **No rerun is required.**

Independent reconstruction of the **same** selected contexts (checksum match 160/160):

| Context | CSV exact-span coverage |
|---|---|
| Long 16K | 100% (160/160) |
| BM25 2K | 58.75% (94/160) |
| Neighborhood 2K | 56.25% (90/160) |
| Span oracle | 100% (160/160) |

Long 16K physically contained the canonical annotated spans. Neighborhood expansion **did not** raise exact-span coverage or accuracy over BM25 on the reserved set (coverage 56.25% vs 58.75%; accuracy 71.25% vs 71.875%; Holm p = 1.0). Development-set neighborhood gains did not replicate.

Padded span-oracle contexts (mean ~232 document tokens) reached 100% exact-span coverage but **did not outperform long 16K** (3B 71.875% vs 76.875%; 24 long-only correct, 16 oracle-only). Narrow gold spans are not equivalent to the information in the full same-patient record. Broader context can contain useful supporting information beyond the annotated interval.

Gold-document inclusion remained high (long/oracle 100%; BM25 94.375%; neighborhood 88.125%). Document inclusion is not exact-span coverage.

---

## 6. Failure attribution (development vs reserved)

On development, missing exact evidence was the primary bottleneck relative to the 1.5B reader. On reserved 3B, BM25 and neighborhood already matched the diagnostic oracle (~72%), while long 16K was higher (~77%). That pattern is consistent with **incomplete annotated-span selection plus residual value in extra context**, not with “the 3B reader cannot use gold spans at all.” It does not license a new selector search on the reserved set.

---

## 7. Research-question mapping

**RQ1 (when additional context becomes harmful).** Stage 1 compared one long and several short packs; it did not run the planned irrelevance, contradiction, or position corruptions. Supported descriptive finding: adding the remaining same-patient tokens (long 16K vs 2K or vs padded oracle) **raised** Task-1 accuracy on this set; we did not observe a net harm from length alone. Unsupported: a general law that long context is harmful or always helpful.

**RQ2 (selecting by utility and cost).** A frozen BM25 neighborhood-1 pack reduced tokens and latency substantially. It did **not** retain 3B accuracy within the frozen NI margins, and neighborhood did not beat BM25. Cost-aware selection is feasible; “smallest sufficient evidence” is not yet achieved for this frozen candidate.

**RQ3 (context quality vs scale).** 1.5B remained below 3B long by 13.75 pp (Holm-significant). 1.5B vs 3B on identical 2K contexts was descriptively lower (about 8–11 pp) but **not** Holm-significant. Context quality did not substitute for the 3B vs 1.5B gap versus long 16K. Oracle vs long shows that “perfect annotated spans” also did not match long context on 3B.

**RQ4 (adapting to device conditions).** Only one machine and one pair of budgets (2,048 vs 16,384) were measured. Neighborhood used less time and slightly less Metal memory than long 16K on this MacBook Air. Adaptive budgets were not tested. Do not describe the models as generally edge-deployed.

---

## 8. Supported vs unsupported claims

**Supported**

- Frozen Stage-1 Task-1 run completed with 1,120/1,120 accuracy pairs and 320/320 timing records.
- 3B neighborhood 71.25% vs 3B long 76.875%; Δ = −5.625 pp; CI −11.25 to +0.625 pp; NI not shown at −5 or −10 pp.
- Median latency 12.8 s vs 79.9 s (~6.2×); peak Metal ~2.42 GB vs ~2.88 GB.
- Corrected exact-span coverage: long 100%, BM25 58.75%, neighborhood 56.25%, oracle 100%.
- 1.5B neighborhood vs 3B long is Holm-significant.
- 3B neighborhood vs 3B BM25 is not Holm-significant.
- Original 0% coverage flags were uncomputed; no accuracy/timing change; no rerun.

**Unsupported / do not claim**

- Clinical validity, EHR generalization, or safety.
- Chronological or recency effects (long context is repository order).
- Neighborhood is better than BM25 on reserved Task 1.
- Span oracle is an upper bound on achievable accuracy (long beat it).
- Energy savings.
- Holm-significant 3B vs 1.5B on matched 2K contexts.
- That additional context is generally harmful (RQ1 corruption battery not run).

---

## 9. Protocol deviations and limitations

Deviations (procedure preserved; completed predictions not rewritten): Task 2/3 indices excluded rather than aborting patients; checkpoint resume ignored `execution_commit` after a later git HEAD; one AC outage then operator-waived AC; `execute-reserved` did not enforce AC.

Limitations: n = 16 patient clusters; fictional LongHealth MCQ; JSON/CSV span disagreement exists in development annotations; span oracle is diagnostic and much shorter than 2K/16K packs; efficiency subset is one question index; hardware is this laptop; Holm family includes diagnostic pairs; coverage for retrieval had to be reconstructed after the fact.

---

## 10. Next-phase options (not started)

**Option A — Task 3 missing-information and abstention (recommended).** LongHealth Task 3 asks whether the note set contains enough information. This matches the remaining factuality/abstention gap in the journey plan and does not reopen selector search on Task 1.

**Option B — Task 2 irrelevant-context / distractor evaluation.** Directly targets RQ1 harm-from-irrelevance. Useful, but it still assumes Task-1 answerability and would not measure abstention.

**Option C — Prepare real-EHR Stage 2 after access approval.** Needed for external validity. Blocked on data access, governance, and a new protocol. Not the next controlled LongHealth experiment.

**Recommendation.** Propose **Option A (Task 3)** to Dr. Feng as the next controlled study. Do not implement it until Nirman and the professor agree. Do not retune the Stage-1 selector to chase reserved Task-1 accuracy.

---

## 11. Professor update (copy for email)

Subject: Stage-1 reserved evaluation complete — next step proposal

Dr. Feng,

Stage 1 of Context as Computation is complete on the reserved LongHealth Task-1 set (16 patients, 160 questions; local Qwen2.5 3B and 1.5B).

The compressed 2,048-token method was much faster than the 16K same-patient context (median 12.8 s vs 79.9 s; about 6× on this laptop). It did not keep 3B accuracy within our frozen engineering margins (71.25% vs 76.875%; clustered 95% CI for the difference −11.25 to +0.625 pp). Neighborhood selection also did not beat simple BM25 on this held-out set.

We are not starting a paper or a new selector. The next study I would like to run is LongHealth Task 3 (missing information / abstention), because the current Task-1 result still leaves open how the model should behave when evidence is incomplete.

Do you agree with that direction, or would you rather go to Task 2 (distractors) or wait for real-EHR access?

Best,  
Nirman

---

## 12. Figures

| File | Content |
|---|---|
| `figures/fig01_accuracy_by_condition` | Reserved accuracy with clustered-bootstrap CIs |
| `figures/fig02_latency_by_condition` | Mean and median end-to-end latency |
| `figures/fig03_accuracy_vs_latency` | Accuracy–latency tradeoff |
| `figures/fig04_exact_span_coverage` | Corrected CSV exact-span coverage |
| `figures/fig05_1p5b_vs_3b` | Matched-context 1.5B vs 3B |

Regenerate with `python docs/results/make_stage1_figures.py` (matplotlib).
