# Dataset decision log

## 2026-10-18 — Cross-dataset synthesis without a new dataset

No new dataset was opened. LongHealth and EHRNoteQA stay separate. The confirmation result stands inside EHRNoteQA. The LongHealth maximum-context point estimate matches 2,048 tokens. Manuscript completion is the next focus.

## 2026-10-18 — EHRNoteQA Stage E2 closed

Confirmation scoring is complete for 770 patients. The frozen 3B and 8B contrast meets the common-benefit rule. The result stays inside EHRNoteQA. Stage E2 is closed, and no further run is authorized.

## 2026-10-16 — EHRNoteQA Stage E1 closed

Development scoring is complete for 192 patients. Confirmation remains untouched. The result is descriptive and does not authorize Stage E2.

## 2026-10-16 — EHRNoteQA context-amount protocol frozen

The metadata pass stands. The frozen design is a context-amount and model-scale study, not a contradiction or staleness study. Development is 192 patients. Confirmation is 770 and remains untouched. Stage E1 is not authorized.

## 2026-10-15 — EHRNoteQA metadata gate, pass

EHRNoteQA v1.0.1 is usable for a clinical-note context-amount protocol. Linkage to MIMIC-IV-Note v2.2 discharge summaries is complete for all 962 items. The source page’s 4K and 8K labels are not the measured lengths: the longest linked pack is 5,791 tokens, and 8,192 tokens is never reached. A budget is not frozen. Contradiction and staleness labels are absent, so those analyses are not supported. No inference was run. The next dataset step is a protocol, not a model run.

Aggregates: `docs/planning/ehrnoteqa_metadata_gate_real_aggregates.json`.

## 2026-10-03 — PubMedQA contradiction path closed

PubMedQA stays a reviewed secondary biomedical dataset. The controlled contradiction design is closed as `pubmedqa_matched_control_feasibility_failed_execution_closed`. The abstracts are too short for a 4K or 8K budget study, and the matched-control gate produced 66 Tier A pairs against a minimum of 250. No model was run. The confirmation split was not opened. This does not authorize another dataset experiment. The next dataset step remains EHRNoteQA after PhysioNet approval.

## 2026-09-27 — Explanation and generalization data plan

EHRNoteQA stays the only conditionally viable external candidate. Official version 1.0.1 confirms 962 patients, 962 five-choice questions, and no evidence-span field in the listed schema. The same page gives two length descriptions (up to 3,000 and 3,000–7,000 tokens in the methods section; 4k and 8k in a later sentence). Budgets are not frozen. MedAlign, emrQA, and RadQA remain not viable. No download and no agreement.

Access checklist: `docs/planning/EHRNOTEQA_ACCESS_READINESS.md`.

## 2026-09-27 — External confirmation set

LongHealth remains the exploratory dataset. It is not an untouched confirmation population. Official Tasks 2 and 3 stay closed.

Metadata-only review of EHRNoteQA, MedAlign, emrQA, and RadQA is recorded in `docs/planning/EXTERNAL_VALIDATION_DATASET_FEASIBILITY.md`. EHRNoteQA is conditionally viable and is not approved for download. The other reviewed sets are not viable for the open claims.

No data-use agreement was signed. No patient file was downloaded.

## Earlier dataset decision

The project selected fictional LongHealth for local multiple-choice experiments under `docs/DATA_GOVERNANCE.md`. That selection still stands for the completed exploratory runs. It does not extend to a new confirmation claim.
