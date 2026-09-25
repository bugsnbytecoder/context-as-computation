# Performance-Drop Analysis Protocol Amendment 1 (card sampling)

**Amendment ID:** `performance_drop_analysis_protocol_amendment_1`  
**Version:** 1.0-amendment-1  
**Date:** 2026-09-16  
**Status:** `performance_drop_card_amendment_frozen_pending_bounded_card_generation_authorization`  
**Parent protocol:** Performance-Drop Analysis Protocol **v1.0** (immutable)  
**Parent hashes:** document `6b49895e…c05b`; configuration `44faaf57…d59f`; codebook `8957f98e…f00d`; prompt `d2ee84df…2ea3`  
**Machine-readable twin:** `configs/performance_drop_analysis_amendment_1.json`  
**Mode:** Planning only. This amendment does **not** authorize card generation, LongHealth access, human annotation, or inference.

Parent v1.0 files are not modified. Completed computational results are not modified.

---

## Why this amendment exists

Protocol v1.0 froze outcomes, features, and the codebook but did not freeze which item-transitions receive evidence cards, how comparison cases are selected, or the randomization seed. Existing-run computational analysis therefore withheld card content. This amendment freezes those missing rules **before** any protected card text is written.

---

## Relationship to v1.0 (no silent overwrite)

Unchanged: analysis population, primary 4096→8192 definition, comparison group names, added-context unit, deployable vs oracle split, codebook categories, exploratory descriptive statistics, and the ban on a new retriever.

**Blinding supersession (packet 1 only):** the v1.0 codebook’s “show stage / patient cluster id” list is **not rewritten**. For the first 44-card packet, this amendment is stricter: stage, patient identifier, and question index are hidden. That is an amendment rule, not a hash change to the codebook.

**Clustered intervals:** v1.0 did not freeze a flip-rate clustered-bootstrap estimand. This amendment records that those intervals **will not be added** after seeing computational results. Exact counts, percentages, patient-level distributions, and descriptive feature summaries continue.

---

## 1. Primary cases: census

Later cards for **all 17** observed 4096→8192 correct→incorrect or correct→invalid cases. No sampling from these 17.

## 2. Reverse-flip comparison: census

Later cards for **all 10** observed 4096→8192 incorrect-or-invalid→correct cases.

## 3. Stable-correct comparison: one-to-one matched set of 17

One unused stable-correct control per primary drop. Both members were correct at 4096. Select **without replacement**.

Matching order:

1. Same stage  
2. Same patient whenever an unused stable-correct candidate exists  
3. Smallest absolute difference in `n_supporting_documents`  
4. Same `relative_evidence_position` **category** (frozen complexity tertile) when available  
5. Same record-length **or** evidence-mass stratum when already available  
6. Deterministic seeded tie-break (`random.Random(20260916)` after canonical sort of remaining ties)

Do **not** match on: number of newly added source notes; redundancy; date counts; any added-interval feature; outcome at 8192.

If no same-patient candidate exists, use a same-stage candidate and record `same_patient_fallback: true`. Do not reuse a control.

## 4. Stable-unsuccessful

No human-review cards in this first round. Keep numeric summaries as a secondary computational comparison only.

## 5. Total: 44 cards

17 primary + 10 reverse + 17 matched stable-correct. No additional cases after protected content is viewed without another amendment.

## 6. Randomization seed

**`20260916`**

Each seeded procedure starts an independent `random.Random(20260916)` so matching tie-breaks do not shift card-ID permutation.

1. Canonical sort of eligible item keys: `stage|patient_id|question_no|item_id`  
2. Matching uses seed 20260916 for ties only  
3. The 44 selected keys are canonically sorted, then shuffled with a fresh `Random(20260916)`  
4. Neutral IDs `CARD-001` … `CARD-044` in shuffled review order  

IDs must not reveal stage, patient, question index, outcome, or comparison group. The card-to-item mapping is gitignored.

## 7. Future blinded card content

Neutral ID; question stem; A–E choices unmarked; exact 4096 prefix as “Context Block A”; exact newly added 4096→8192 interval as “Context Block B”; existing source-note separators; frozen categories; uncertainty; reviewer notes.

Do not summarize, rewrite, shorten, or use a model to select excerpts. Contexts come from **existing** protected Stage B/C packs, not from rebuilding LongHealth.

Hide during initial annotation: stage, patient identifier, question index, requested budgets, transition group, correctness, model answers, gold answer, gold evidence location, computational feature findings.

## 8. Future bounded question-field access (not authorized here)

Saved packs lack stems and choices. A later authorization may extract, read-only, **only for the 44 selected items**, question indices 0–9:

**Allowed:** `question`, `answer_a`, `answer_b`, `answer_c`, `answer_d`, `answer_e`

**Prohibited:** gold answer; explanation; answer-location; patient note / `texts`; questions 10–19; Tasks 2/3; nonselected items

If the storage format cannot expose allowed fields without loading prohibited fields into the analysis pipeline, later execution must stop.

This amendment does **not** set `extract_question_fields` or `open_longhealth` to true.

## 9. Annotation rules (codebook unchanged)

Verified without changing the codebook: each category is present/absent/uncertain/not_applicable; **multiple `present` labels may co-occur**; reviewers may mark **one primary** category plus optional secondary categories; uncertainty is required; the agent must not prefill labels.

## 10. Security

Protected cards, stems, choices, contexts, mappings, and completed forms remain gitignored. No protected card content is created in this planning task.

## 11. Authorization after this freeze

All execution flags false. Status: `performance_drop_card_amendment_frozen_pending_bounded_card_generation_authorization`.
