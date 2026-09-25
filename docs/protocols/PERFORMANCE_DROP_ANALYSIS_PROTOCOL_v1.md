# Performance-Drop Diagnostic Analysis Protocol v1

**Protocol ID:** `performance_drop_analysis_protocol`  
**Version:** 1.0  
**Status:** `frozen_pending_analysis_authorization`  
**Date frozen:** 2026-09-16  
**Professor direction:** “I like your idea about investigating why the performance drop. It will give you more signals on how to retrieve high quality data.”  
**Parent experiment:** Context-Budget Sweep Protocol v1.1 (immutable). This document does **not** amend v1.1 scientific execution rules.  
**Machine-readable twin:** `configs/performance_drop_analysis_protocol_v1.json`  
**Annotation codebook:** `docs/protocols/PERFORMANCE_DROP_ANNOTATION_CODEBOOK_v1.md`  
**Execution gate (defaults false):** `configs/performance_drop_analysis_execution.json`

This protocol freezes **analysis rules** for already-generated outputs. It is **not** authorization to open protected Stage B/C artifacts, open LongHealth, load a model, or run inference.

---

## 1. Completed experiment (benchmark language)

The completed work is **a custom nested-BM25 context-budget experiment based on LongHealth’s same-patient Task 1 setting, using question indices 0–9 from each of 20 patients.**

It is **not** the complete official LongHealth Task 1 benchmark. Question indices 10–19 are **not** LongHealth Task 2 or Task 3. LongHealth Tasks 2 and 3 are different document-context settings and remain unopened and unauthorized.

| Attribute | Frozen identity |
|---|---|
| Reader | `meta-llama/Llama-3.2-3B-Instruct` revision `0cb88a4f764b7a12671c53f0838cd831a0843b95` |
| Retrieval | question-stem-only nested Okapi BM25; options excluded |
| Requested document-context budgets | 0, 512, 1024, 2048, 4096, 8192, 16384 / max-available |
| Stage B | 4 patients, 40 selected questions (indices 0–9) |
| Stage C | 16 additional patients, 160 selected questions (indices 0–9) |
| Combined available rows | 20 patients, 200 selected questions |
| Nesting | exact Llama document token-id prefixes (v1.1) |
| Technical inference failures | none reported |

Stage B and Stage C were analyzed separately. No formal pooled 20-patient analysis was performed under v1.1. No prespecified harm threshold, plateau, or strict −5 pp 16K-equivalence criterion was met. The largest repeated descriptive decline was 4096→8192 (Stage B 82.5%→77.5%; Stage C 70.625%→67.5%), with partial or full recovery at maximum-available.

---

## 2. Purpose and research connection

Investigate why some answers changed from correct to incorrect when more BM25-retrieved same-patient context was added, and identify **candidate signals** for retrieving higher-quality information in a **future** retrieval method.

Supports:

- **RQ1:** When and why can additional context hurt a small model?
- **RQ2:** What signals can help retrieve a smaller amount of higher-quality context under token, latency, and memory limits?
- **Professor-directed question:** Is more relevant information always better, and how can we identify the appropriate amount for different questions?

This analysis **must not** claim to answer **RQ3** (model scale).

---

## 3. Analysis population and Stage identities

Future analysis is frozen to the **existing 200 selected questions** and their **already-generated deterministic outputs**.

Every table and narrative must preserve **Stage B** and **Stage C** identities.

Planned views:

1. Stage B separately (required).
2. Stage C separately (required).
3. A **pooled 20-patient descriptive view**, **explicitly approved by this protocol**, labelled **exploratory and descriptive only**. It is **not** a new confirmation set, independent replication, or generalizable result. Pooled rows must retain a `stage` field (`B` or `C`).

Do not add new questions, patients, budgets, models, or prompts.

---

## 4. Primary transition

**Primary performance-drop transition:** requested **4096 → 8192** document-context tokens.

**Primary cases:** questions that were **correct at 4096** and **incorrect or invalid at 8192**.

**Prespecified comparison groups** (defined before any protected-record review):

| Group | 4096 | 8192 |
|---|---|---|
| Primary drop | correct | incorrect or invalid |
| Reverse | incorrect or invalid | correct |
| Stable correct | correct | correct |
| Stable unsuccessful | not correct | not correct |

“Not correct” includes incorrect valid letters, invalid/malformed/abstaining parses, and technical failures. Completed runs reported zero technical failures; the definition remains frozen.

Questions from the **same patient are not independent**. Patient is the clustering unit.

---

## 5. Secondary transitions

Descriptive analysis is allowed for all **adjacent nonzero** context transitions:

`512→1024`, `1024→2048`, `2048→4096`, `4096→8192`, `8192→maximum available` (requested 16384 label).

**P_0 is separate.** It contains no patient evidence and produced many invalid or abstaining answers. P_0 must not dominate the performance-drop analysis. Do not pool P_0 flips into the primary 4096→8192 codebook counts.

---

## 6. Exact outcome definitions

Use existing frozen parser outputs (`fixed_a_e`) and frozen gold letters. Do **not** reinterpret model responses manually unless a later **versioned amendment** adds a separate blinded adjudication rule.

Let `correct(k)` be the frozen item-level success flag at requested budget `k` (failure-as-unsuccessful). Let `valid(k)` be frozen `valid_ae`.

| Name | Definition |
|---|---|
| Correct→incorrect flip | `correct(k)=true` and `correct(m)=false` for adjacent requested budgets `k < m` |
| Incorrect→correct flip | `correct(k)=false` and `correct(m)=true` |
| Stable correct | `correct(k)=true` and `correct(m)=true` |
| Stable incorrect | `correct(k)=false` and `correct(m)=false` |
| Valid→invalid | `valid(k)=true` and `valid(m)=false` |
| Invalid→valid | `valid(k)=false` and `valid(m)=true` |
| Other parser-status change | `parse_status(k) ≠ parse_status(m)` and not covered above |

Primary cases are the subset of correct→incorrect flips at 4096→8192, including those driven by valid→invalid.

---

## 7. Added-context unit

For every adjacent transition `k → m`, the exposure is **only the newly appended document-context token interval** after the smaller pack’s effective length through the larger pack’s effective length, clipped to actual available tokens.

Example: for 4096→8192, analyze information added **after token 4096 through token 8192** (or through the record’s max effective length if shorter). Do **not** compare two unrelated context packs. The smaller pack remains the **exact token prefix** of the larger pack, as guaranteed by protocol v1.1.

If effective length does not increase (`m` requested but streams identical), record **no added interval** and do not code content explanations for that item-transition.

---

## 8. Candidate explanations

See the frozen codebook. Categories are **possible explanations or associations, not proven causes**. Each human label includes **uncertain**.

---

## 9. Retrieval features

### 9.1 Deployable retrieval signals (available before generation)

- BM25 score and score drop between ranked chunks in the added interval
- Query-term coverage
- Query-term density
- Redundancy or similarity to previously selected text
- Number of new source notes
- Unique-token yield after overlap removal
- Temporal spread when dates are available
- Amount of repeated entities, numbers, medications, or procedures
- Concentrated versus distributed retrieval
- Marginal information added per extra token
- Effective document-context length

### 9.2 Oracle diagnostic features (unavailable in real deployment)

- Gold answer location
- Whether the added interval contains gold-supporting evidence
- Distance between gold evidence and the question
- Gold-answer or answer-option overlap

Oracle features may help explain completed results. They **must never** be proposed as deployable retrieval signals.

Do not search many unplanned features and then present the strongest association as a confirmed result. Additional post-freeze features require a **versioned amendment** and must be labelled exploratory.

---

## 10. Human review

The local agent may later prepare **protected evidence cards**. It must **not** make final clinical or qualitative judgments automatically.

Frozen workflow:

1. This rubric is finalized **before** protected examples are opened.
2. Nirman reviews the evidence cards.
3. Model answers, correctness labels, and budget identities are hidden from the human reviewer where practical.
4. Each label includes an **uncertain** option.
5. No raw clinical note text, questions, choices, prompts, or completions are committed.
6. Only sanitized identifiers, feature values, category labels, and aggregate counts may be committed.

---

## 11. Statistical and reporting plan

Exploratory and descriptive only.

Report:

- Exact flip counts and percentages for every allowed transition
- Stage B and Stage C separately
- Patient-level distribution of flips
- Diagnostic patient-clustered intervals where appropriate, with small-sample warnings
- Feature summaries for correct→incorrect cases versus the frozen comparison groups
- Small sample sizes for every category
- Missing or unavailable features
- Uncertain human labels
- Optional pooled 20-patient descriptive view, explicitly labelled exploratory

**Forbidden claim language:** causation, statistical confirmation, clinical validity, superiority, generalization, proven, optimal, confirmatory.

---

## 12. Relationship to a future retrieval method

The analysis may identify **candidate** signals for a future stopping rule or quality-aware retriever, for example:

- Stop adding context when marginal BM25 scores fall sharply
- Penalize redundant additions
- Prefer evidence concentrated in fewer notes
- Detect competing dates or values
- Adjust the context budget based on estimated question complexity

This protocol **does not** implement, train, tune, or evaluate a new retrieval method.

Any future retrieval method must be specified in a **separate protocol** and evaluated on data **not used** to discover or tune its rules. Do **not** assume LongHealth Task 2 is a valid confirmation set; it uses a different mixed-patient document setting. Its role must be scientifically justified later.

---

## 13. Governance

`performance_drop_analysis_authorized: false`  
`open_protected_stage_b_c_artifacts: false`  
`open_longhealth: false`  
`execute_inference: false`  
`load_model: false`  
`tasks_2_3_authorized: false`  
`authorized_by: null`  
`performance_drop_protocol_status: frozen_pending_analysis_authorization`

Parent Context-Budget Sweep Protocol v1.1 files and hashes are unchanged. Completed Stage B/C sanitized aggregates and historical authorization records are unchanged except for adding these new closed analysis flags.

---

## 14. Security

Do not commit or report: LongHealth records or paths; questions or choices; gold answers; raw prompts or completions; retrieved context streams; protected Stage B/C per-item outputs; model weights or caches; `.env` or `HF_TOKEN`.
