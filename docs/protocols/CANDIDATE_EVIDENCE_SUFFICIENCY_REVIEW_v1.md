# Candidate-evidence sufficiency review

**Protocol ID:** candidate_evidence_sufficiency_review_v1  
**Date:** 2026-09-28  
**Status:** `candidate_span_oracle_fail_closed`  
**Config:** `configs/evidence_sufficiency_review_v1.json`

These spans are `dataset_provided_candidate_evidence`. They are not verified sufficient evidence until Nirman finishes the review. This protocol does not authorize inference, retrieval, corruption, or a scientific conclusion.

## Question

When a person sees only the dataset-provided candidate evidence, is that evidence enough to justify the gold answer without outside knowledge or the rest of the record?

## Sample

Seed `20260928`. Algorithm `two_per_patient_then_rarest_stratum`.

The population is the 400 existing five-choice questions, indices 0–19, on the 20 patients already used. Sampling used only record length, number of supporting documents, relative evidence position, and evidence mass. It did not use predictions, correctness, or labels.

Each patient contributes two items first. Ten further items fill the rarest remaining structural groups, with the lowest question number breaking ties. Card order is then shuffled with the same seed. Selection SHA-256 `cc446a0bb1af0d1921eac0ad26f353c19e5ddcee08295b8116a89b38a9e1dce5`. Order SHA-256 `d2e29ef7787a5c5255b3ea8989d978de825365e8f82dc63561cbf0cc9e79b62b`.

Result: 50 items, 20 patients, at least two items each, 28 structural groups represented. Zero cards had an invalid span. One marked block needed no extra characters. 102 blocks include a short deterministic sentence pad. The exact span stays highlighted.

## Display rule

The exact span is marked. Up to 400 characters on each side may be added to reach a sentence boundary (`.` `!` `?` or a newline). The pad is not chosen by a model and is not chosen because the answer looks clearer.

## Annotation result

AI-assisted evidence-sufficiency annotations were reviewed and accepted at the workflow and result level by the research owner. They were not checked card by card by a person, and they are not a clinical validation.

Both passes covered the same 50 cards. Field agreement was 93.33 percent (420 of 450 field judgments). Ten cards disagreed, all on the sufficiency judgment, with seven of those also differing in confidence. Agreed labels were kept. Disagreements were adjudicated without forcing a certain label.

Final labels: 25 sufficient (50 percent), 20 insufficient (40 percent), 5 uncertain (10 percent). Span boundary was good on 24 cards, usable but imperfect on 10, and poor on 16. The oracle gate is **FAIL**, and the full 50-card candidate-span oracle is closed. Fewer than 60 percent of the spans were sufficient, and poor boundaries were common. A descriptive subset of 20 cards had a sufficient label, a good boundary, and complete evidence. That subset was not chosen from model scores. It is not an oracle for the full dataset.

## Closed flags

Inference, scientific execution, corruption, retrieval, general LongHealth access, packet generation, Tasks 2 and 3, external inference, and EHRNoteQA access are false.
