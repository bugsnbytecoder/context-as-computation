# Explanation and Generalization Research Protocol

**Document ID:** explanation_generalization_protocol_draft  
**Version:** 1  
**Status:** `draft_not_authorized`  
**Date:** 2026-09-27  
**Starting commit:** `415fe388d34fdb6fc26b8f23629466d199b3f7a3`  
**Machine config:** `configs/explanation_generalization_protocol_draft_v1.json`

This document is a plan. It does not authorize a download, a model load, an annotation, or inference. Every execution flag in the companion JSON is false.

Operational status on 2026-09-30: native chat-template fairness is frozen. The 50-card candidate-span oracle is closed as a failure. A 20-item exploratory explanation pilot is also complete and closed. A synthetic nonclinical mechanism benchmark is complete and closed. None of these results authorizes this protocol.

## Professor direction

Recorded as the current highest-priority direction from Dr. Yunhe Feng on 2026-09-27:

> I think it is more important to focus on the explanation and generalization. For example, how to explain the long context may lead to bad performance. Can we observe the similar patterns across models and datasets?

Two goals follow from that sentence.

1. **Explanation.** Identify which properties of longer context may be associated with lower performance, using controlled changes rather than post-hoc codes.
2. **Generalization.** Determine whether the same context-performance behavior appears across model sizes and on an independent dataset.

The sentence is not a finding that long context causes bad performance, and it is not permission to download a credentialed dataset or to run a model.

## What the saved results already show

These points were checked against the sanitized aggregates and closeout documents. They are descriptive.

- Llama 3.2 3B, questions 0–9, 200 items: accuracy rises from 0.650 at 512 tokens to 0.725 at 2048 and 0.730 at 4096, falls to 0.695 at 8192, and returns to 0.725 at maximum available context. The 8192 dip versus 4096 has a diagnostic interval that excludes zero on this reused set. Source: `docs/planning/rq3_model_scale_sanitized_aggregates.json` and `docs/planning/RQ3_MODEL_SCALE.md`.
- Stage B and Stage C, reported separately, also have lower point estimates at 8192 than at 4096. Their frozen harm rule was not met. Source: stage aggregate files.
- Llama 3.2 1B on the same 0–9 items peaks at 0.405 at 1024 tokens and is 0.280 at maximum available context. Once documents are present, 1B is less accurate than 3B. It is also faster and uses less peak memory on the timing subset.
- The 4096-to-8192 change is not universal. Quality-aware correction on questions 10–19: 15 correct-to-incorrect and 12 incorrect-to-correct for original BM25. Pooled exploratory 0–9 flip count for 4096-to-8192 correct-to-incorrect is 17.
- Reviewed cards on 44 flips suggested irrelevant added text, lexical overlap with a wrong choice, and dispersed or competing information. Those are associations. They are not causes.
- The quality-aware reranker did not beat BM25 at 8192 tokens on questions 10–19.
- All 20 LongHealth patients and all 400 questions have been used. LongHealth cannot confirm a new population.
- The central hypothesis remains unsupported. RQ1 is partial. RQ2 is contradicted for the tested reranker. RQ3 is exploratory. RQ4 is unfinished.

## Track A — controlled explanation

### Objective

Separate the effect of adding tokens from the effect of changing what those tokens contain. An association observed after the fact is not a cause. A factor is a candidate cause only if a paired variant changes that factor, holds the others fixed, and the gold answer stays the same.

### Oracle-evidence prerequisite

The Research Journey Plan requires an oracle-context check before a strong claim about retrieval or reasoning. This draft defines the conditions. It does not run them.

Planned conditions, only after evidence is independently verified as sufficient:

| Condition | Purpose |
|---|---|
| 1B, no context | Format and prior-knowledge floor |
| 1B, verified oracle evidence | What the small model does when the needed evidence is present |
| 1B, full or long context | What extra material does to the small model |
| 3B, no context | Same floor for 3B |
| 3B, verified oracle evidence | Same oracle check for 3B |
| 3B, full or long context | Extra material for 3B |
| Selected larger model, verified oracle evidence | Whether gold evidence narrows the gap |
| Selected larger model, full or long context | Whether the larger model is less sensitive to extra material |

No pack may be called oracle until a reviewer who is not the context builder confirms that the pack is sufficient to select the gold choice and that it does not contain a competing answer. Annotated spans that have not passed that check remain candidate evidence.

### What LongHealth records already contain

From the Stage-1 protocol and synthesis, without opening the benchmark in this task:

- Supporting-document identifiers exist. The benchmark JSON has an answer-location field, and Stage 1 reported gold-document inclusion.
- Exact evidence spans exist as CSV exclusive offsets. Stage 1 used those offsets to build a padded span pack. JSON fractional spans were an agreement check, not a second construction path.
- Evidence dates are not a verified structured field in the project records. Temporal experiments cannot use a date that has not been checked.
- Coarse supporting-document counts were reported in Stage 1. Document inclusion is not the same as exact-span coverage.
- Human verification that a span is sufficient was not done by this project. The Stage-1 synthesis also reports JSON/CSV disagreement on development annotations, and the padded span pack did not beat the long 3B context. Narrow spans are therefore not established as sufficient.

**Oracle status: blocked.**

The required human work, under a later written authorization, is:

1. Draw about 30 to 50 items with a frozen seed before looking at model errors.
2. A reviewer confirms the gold choice, the supporting document, and the span.
3. The reviewer states whether that span alone is enough to choose the gold answer.
4. The reviewer records whether a date is present and whether a later statement supersedes an earlier one.
5. Items that fail sufficiency, or whose gold answer would change when material is added, are excluded from corruption variants.
6. This task does not open or annotate those items.

### Base examples

Every corruption starts from a base item that has a fixed question, a fixed gold choice, verified sufficient evidence, a patient identifier, a clean context, and extra note material that can be added without changing the correct answer. Dates are required only for the staleness factor. The correct choice must be unchanged in every derived condition. About 30 to 50 manually reviewed items are the benchmark-validation set. A larger run waits for a stop/go decision.

### Operational definitions

Intensities are none, low, medium, and high. They are defined before any model output from this protocol is seen. Proposed measurable cutoffs, to be frozen only in a later authorization:

| Intensity | Added or altered share of the non-evidence tokens | Other count |
|---|---|---|
| none | 0 | no added unit |
| low | about 10 percent | 1 unit |
| medium | about 25 percent | 2 units |
| high | about 50 percent | 3 or more units |

The exact percents above are planning defaults. They are not tuned to accuracy. A later freeze must copy them unchanged or replace them before execution, not after.

#### Length only

Add filler until the token budget increases, while the verified evidence and the type of filler stay as constant as possible. Filler must be existing approved text that does not state a new fact about the question. If the added text changes relevance, redundancy, or contradiction, the condition is not length-only. Length is not interpretable by itself when composition also changes.

#### Irrelevance

Add material that does not answer the question and does not restate the target evidence. Prefer a reproducible rule over existing approved text, such as a passage from the same corpus whose lexical overlap with the question and the gold evidence is below a threshold fixed in advance. Do not generate a new clinical statement.

#### Redundancy

Repeat evidence that is already in the clean context. Repetition is exact string repetition at chunk level for the primary definition. Sentence-level and semantic near-repeats are secondary and must be labeled separately. The token budget is matched to the length-only condition so repetition is not confounded with length.

#### Staleness

**Blocked** until the human review confirms a date on the superseded statement, a later date on the statement that supports the gold answer, and an unchanged gold choice. Do not invent an old value.

#### Contradiction

Add a claim that conflicts with the verified evidence and is relevant to the question. Use only a contradiction that already occurs in the source notes, or a transformation that a reviewer audits before any model sees it. Do not invent a clinical claim in this draft. If the human review finds no natural contradiction, this factor stays blocked.

#### Evidence position

Place the same evidence at the beginning, middle, or end. Total tokens and all other text stay fixed. The only change is token distance from the start of the context to the evidence.

#### Evidence dispersion

Keep the same evidence text and the same total token count. Concentrated means the evidence sits in one contiguous region. Dispersed means the same evidence units are split across at least two regions or notes. The number of source regions is the intensity measure.

#### Lexical lure

Add or move text that overlaps a wrong answer choice and is not supported by the question plus the verified evidence. Overlap is a predeclared token-overlap score. Gold choice text may be used only to build this diagnostic pack. It must be marked oracle-only and must not enter a deployable retrieval rule.

### Factor isolation

For each contrast:

- Change one factor.
- Hold the question, gold choice, prompt, model, decoding, and token budget fixed.
- Keep the verified evidence in the context unless the contrast is explicitly an evidence-removal check.
- Build every variant from the same base item and compare them as pairs.
- Shuffle order with a frozen seed.
- The context builder must not copy the letter of the gold answer into the context.
- A length-matched control is required for every composition factor. If the control cannot be built, the factor is blocked rather than described as controlled.

### Outcomes

Primary outcome: paired change in factual multiple-choice accuracy, failure counted as unsuccessful.

Secondary outcomes: correct-to-incorrect flips, incorrect-to-correct flips, invalid parses, evidence recall and precision when gold spans exist, position sensitivity, end-to-end latency, peak memory, prompt-token processing rate, and the model-by-corruption interaction.

The existing A–E parser does not measure hallucination. An unsupported-claim task would need its own frozen response format, a support field, a predefined judge, and human review. That task is not authorized by this draft.

### Statistics, specified before inference

- Paired item contrasts.
- Patient-clustered intervals when a patient contributes more than one item. EHRNoteQA has one question per patient, so a cluster interval there equals an item interval and must be labeled that way.
- Report the paired difference and a 95 percent interval, not a significance star alone.
- Multiplicity: one primary family per track, Holm within that family. Other contrasts are secondary.
- Prespecified contrasts: each isolatable factor versus its length-matched control, and length-only versus clean.
- Model-by-corruption interaction: difference of paired effects across models.
- Dataset-by-corruption interaction only if the same factor is built on both datasets.
- Exploratory LongHealth curves stay outside the confirmatory family.
- This draft does not estimate power from the observed 1B or 3B effects and then call the study prospectively powered. A later sample-size note may use those effects only if it is labeled a planning sensitivity analysis.

## Track B — generalization across models

The 1B-versus-3B comparison is exploratory. The curves are not the same: 1B peaks early and declines; 3B stays high after about 2K–4K, dips at 8K, and partly recovers. A 3B model is not the substantially larger comparison required by the original hypothesis.

### Model set for a future study

- Llama 3.2 1B Instruct, already pinned.
- Llama 3.2 3B Instruct, already pinned.
- One larger compliant model in the 7B–8B class, selected only after a separate feasibility authorization.

The shortlist is `docs/planning/LARGER_MODEL_FEASIBILITY_SHORTLIST.md`. The draft recommendation is official `meta-llama/Llama-3.1-8B-Instruct` as primary and official `ibm-granite/granite-3.3-8b-instruct` as fallback. Neither may be downloaded under this document.

### Cross-model hypotheses

These are hypotheses, not results.

1. The accuracy drop associated with longer context is larger for the 1B model than for the 3B model, and larger for the 3B model than for the 8B-class model.
2. Sensitivity to a prespecified corruption declines as model size increases.
3. Verified oracle evidence reduces the accuracy gap between the smaller model and the larger model.
4. A compact clean context lets the 1B or 3B model move closer to the larger model’s long-context accuracy.

### Gap-closed definition

Do not say comparable, and do not calculate this quantity from the current incomplete comparison.

Let A(m, c) be accuracy of model m on context c. Let S be a small model, L the larger model, C a compact context, and N a naive or long context. When A(L, N) is greater than A(S, N):

gap closed = (A(S, C) − A(S, N)) / (A(L, N) − A(S, N))

Non-inferiority is a separate statement: A(S, C) − A(L, N) is above a margin that must be frozen before outcomes are seen. Stage-1 used engineering margins of 5 and 10 percentage points and did not declare non-inferiority. Those numbers are historical. This draft does **not** freeze a new margin. The margin has to be chosen in the authorization that allows execution.

## Track B — generalization across datasets

EHRNoteQA remains the only conditionally viable external candidate. MedAlign, emrQA, and RadQA stay not viable. No new dataset found in this pass meets the mandatory list. Details and the access checklist are in `docs/planning/EHRNOTEQA_ACCESS_READINESS.md`. The post-access gate is in `docs/planning/EHRNOTEQA_POST_ACCESS_METADATA_GATE.md`.

A similar pattern across datasets means the prespecified contrast has the same direction, with intervals reported, for:

- accuracy change as context goes from the short budget to the long budget;
- the balance of correct-to-incorrect and incorrect-to-correct flips;
- the model-by-context interaction;
- a corruption effect that was actually constructed on both datasets;
- the accuracy-versus-latency tradeoff.

Identical percentages are not required. LongHealth results stay exploratory and are not refit after the external outcomes are known.

EHRNoteQA is built from discharge summaries, one question per patient, with one to three summaries. It can support a new-patient multiple-choice check of length and model size. It cannot, by itself, recreate LongHealth’s many-note retrieval design, and it has no evidence-span field in the published JSON schema. Staleness, contradiction, and dispersion across many notes are not available unless the post-access gate finds the needed labels.

### Budget rule

Do not freeze 8192 tokens for EHRNoteQA before length metadata exist. Three options:

1. Shared budgets only where both datasets can supply them.
2. Dataset-specific budgets at prespecified quantiles of input length.
3. A short-versus-long contrast scaled inside each dataset.

Option 2 is the recommended procedure once metadata exist, because the published EHRNoteQA bands may not support a shared 8192-token condition. The final numbers stay unfrozen until the metadata gate runs.

## Integrated sequence

| Stage | What it decides | Clinical inference |
|---|---|---|
| 1. Access and feasibility | Credentialing if Nirman chooses; EHRNoteQA metadata gate; synthetic larger-model gate | No |
| 2. Oracle and benchmark validation | Human review of about 30–50 items; oracle pilot only under a new authorization | Only if separately authorized |
| 3. Explanation pilot | Frozen factors on the validated subset; stop/go | Only if separately authorized |
| 4. Cross-model experiment | Same items and contexts on 1B, 3B, and the selected larger model | Only if separately authorized |
| 5. Cross-dataset generalization | Prespecified pattern on the independent set; LongHealth unchanged | Only if separately authorized |
| 6. RQ2 and RQ4 follow-up | A new selector or a dynamic budget only if a mechanism was supported | Not designed yet |

Stage 6 does not repeat the failed coarse reranker. No selector is built until a factor survives the controlled contrast.

### Stopping rules

- Stop Stage 1 if credentialing is declined or if the metadata gate shows that the notes cannot support even a short-versus-long contrast.
- Stop the oracle track if fewer than 30 items have reviewer-confirmed sufficient evidence.
- Stop expansion if the length-matched control cannot be built for the factor under study.
- Do not change the external analysis after external outcomes are seen.
- A failed factor stays a negative or blocked result.

## Decision gates after this draft

Planning does not change a failed or incomplete result.

- Gate 3, oracle feasibility: still partial. The Qwen span pack exists. A verified Llama oracle is blocked.
- Gate 4, context-failure pattern: still partial. This draft defines the missing controlled factors.
- Gate 5, proposed selector: still contradicted for the tested reranker. No new selector is proposed.
- Gate 6, scale substitution: still not completed.
- Gate 7, reproducibility and ethics: still partial. The access rules for a future credentialed set are now written. Nothing has been downloaded.

## Authorization

False for this document: scientific execution, inference, LongHealth access, EHRNoteQA download, model download, model load, annotation, corruption generation, retrieval experiments, Task 2, and Task 3.
