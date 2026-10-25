# Research index

Start here. This page names the project question, the narrow finding, and the one record to cite for each study. It does not replace a protocol or a sanitized aggregate.

Reader-facing names for the main evaluations are LongHealth development evaluation, LongHealth expanded evaluation, EHRNoteQA development, and EHRNoteQA held-out evaluation. The identifiers in the table are the record names used by the protocols and aggregates.

Sanitized results stay in `docs/planning/` because tests and closeout records use those paths. `docs/results/RESULTS_MANIFEST.json` is the machine-readable map. Decision history stays in `docs/RESEARCH_DECISIONS.md`. Reproducibility hashes stay in `docs/manuscript/REPRODUCIBILITY.md` and in the protocol manifests. A second copy of those trees was not created.

## Project question

How much clinical context should a small local model see? Longer prompts cost time and memory, and more text does not always improve the answer. The original hypothesis was that compact high-utility context could make a small model comparable to a larger model reading unfiltered context.

## Final narrow finding

The useful amount of clinical context depends on the task and the model. Full question-linked discharge context improved accuracy for the 3B and 8B models on EHRNoteQA, especially for complex Level 2 questions, while the 1B model and the retrieval-based LongHealth setting did not show the same benefit.

The original central hypothesis remains unsupported. The project did not fail: the confirmation result and the LongHealth contrast are both part of that narrower finding.

## Authorization now

All model inference is closed. No new dataset experiment is authorized. Protected data remain local and gitignored. The next approved activity, after this cleanup, is paper preparation. Live Zotero is not called from this repository.

## Research stages

| Stage | Dataset and population | Models and conditions | Status and result | Evidence | Protocol | Sanitized result | Inference |
|---|---|---|---|---|---|---|---|
| Compliant-model feasibility | Nonclinical prompts only | Llama 3.2 3B selected; Granite fallback | Completed as a model gate, not an accuracy result | descriptive | `docs/planning/COMPLIANT_MODEL_FEASIBILITY_GATE.md` | `docs/planning/feasibility_llama_3_2_3b_instruct_smoke.json` | closed |
| LongHealth synthetic validation | Synthetic fixtures | Runner only | Pass. No LongHealth accuracy | descriptive | `docs/protocols/CONTEXT_BUDGET_SWEEP_PROTOCOL_v1.1.md` | `docs/planning/stage_a_synthetic_validation.json` | closed |
| LongHealth Stage B | 4 patients, 40 items | 3B nested BM25 budgets | Exploratory development curve | exploratory | same protocol | `docs/planning/stage_b_sanitized_aggregates.json` | closed |
| LongHealth Stage C | 16 other patients, 160 items | 3B nested BM25, including 2,048 through the available maximum | 70.625% at 2,048, 4,096, and the maximum; 67.5% at 8,192. No harm rule met | descriptive | same protocol | `docs/planning/stage_c_sanitized_aggregates.json` | closed |
| Performance-drop analysis | Questions 0–9, 200 items | Saved 3B answers, 4,096 to 8,192 | 17 drops and 10 reverse flips. Not a confirmed harm effect | exploratory | `docs/protocols/PERFORMANCE_DROP_ANALYSIS_PROTOCOL_v1.md` | `docs/planning/performance_drop_sanitized_aggregates.json` | closed |
| Qualitative coding | 44 cards from those flips | No new accuracy calls | Codes suggest hypotheses and do not establish causes | exploratory | `docs/protocols/PERFORMANCE_DROP_ANNOTATION_CODEBOOK_v1.md` | `docs/planning/performance_drop_ai_annotation_sanitized_aggregates.json` | closed |
| Quality-aware BM25 | Questions 10–19, 200 items, 20 patients | 3B, matched 8,192-token packs | Combined pack minus BM25 was −0.5 points. The tested method did not improve accuracy | contradicted by the tested method | `docs/protocols/QUALITY_AWARE_BM25_PROTOCOL_v1.md` | `docs/planning/quality_aware_bm25_sanitized_aggregates.json` | closed |
| Model-scale comparison | Questions 0–9, 200 items | 1B new curve, saved 3B curve. No 8B LongHealth curve | 1B stayed substantially less accurate | exploratory | `docs/protocols/RQ3_MODEL_SCALE_PROTOCOL_v1.md` | `docs/planning/rq3_model_scale_sanitized_aggregates.json` | closed |
| Synthetic mechanism benchmark | 60 fictional items | 1B, 3B, 8B | Contradiction and staleness met the frozen rule for 3B and 8B. Not a clinical mechanism | confirmed in the fictional benchmark only | `docs/protocols/SYNTHETIC_MECHANISM_BENCHMARK_v1.md` | `docs/planning/synthetic_mechanism_results.json` | closed |
| Candidate-span review | 50 LongHealth cards | No new model answers | 25 of 50 cards labeled sufficient. Gate failed | feasibility failure | `docs/protocols/CANDIDATE_EVIDENCE_SUFFICIENCY_REVIEW_v1.md` | `docs/planning/evidence_sufficiency_ai_annotation_aggregates.json` | closed |
| Controlled 20-item pilot | 20 usable cards | 1B, 3B, 8B at 4,096 tokens | No reliable common mechanism | exploratory | `docs/protocols/VERIFIED_EVIDENCE_EXPLANATION_PILOT_v1.md` | `docs/planning/verified_evidence_pilot_results.json` | closed |
| PubMedQA feasibility | 401 development candidates; confirmation split not used | None | 66 Tier A pairs versus a minimum of 250. No inference | feasibility failure | `docs/protocols/PUBMEDQA_MECHANISM_PROTOCOL_v1.md` | `docs/planning/pubmedqa_closeout.json` | closed |
| EHRNoteQA metadata gate | 962 questions, 1,659 linked discharge notes | None | Linkage passed. Packs do not reach 8,192 tokens | descriptive | `docs/protocols/EHRNOTEQA_METADATA_GATE_READINESS_v1.md` | `docs/planning/ehrnoteqa_metadata_gate_real_aggregates.json` | closed |
| EHRNoteQA Stage E1 | 192 development patients; 135 changed-context items | 1B, 3B, 8B at 2,048 and full, plus shorter development budgets | 3B +15.6 points and 8B +19.3 points. Descriptive only | descriptive | `docs/protocols/EHRNOTEQA_CONTEXT_AMOUNT_PROTOCOL_v1.md` | `docs/planning/ehrnoteqa_stage_e1_aggregates.json` | closed |
| EHRNoteQA Stage E2 | 770 confirmation patients; primary n=547 | 1B, 3B, 8B at `P_2048` and `P_full` | Common long-context benefit. 3B +11.3 points, 8B +9.1 points, 1B +0.4 points | confirmed within EHRNoteQA | same protocol | `docs/planning/ehrnoteqa_stage_e2_aggregates.json` | closed |
| Cross-dataset synthesis | Saved LongHealth Stage C and EHRNoteQA confirmation. Not pooled | No new calls | Task- and model-dependent context. Level rule is exploratory and saved 1.9% of tokens | exploratory for the rule; different across datasets for the contrast | `docs/planning/CROSS_DATASET_SYNTHESIS_REPORT.md` | `docs/planning/cross_dataset_synthesis_v1.json` | closed |
| Stage-1 Task-1 reserved evaluation | LongHealth Task 1, 16 reserved patients, 160 items | Qwen 3B and 1.5B. Historical family, not the Llama confirmation | Neighborhood 2,048 did not meet the frozen margin against long context | contradicted by the tested method | `docs/protocols/STAGE1_TASK1_RESERVED_PROTOCOL.md` | `docs/results/STAGE1_SCIENTIFIC_SYNTHESIS_v1.md` | closed |

## Evidence categories

- **Confirmed.** EHRNoteQA Stage E2 common benefit for 3B and 8B. Synthetic contradiction and staleness, fictional items only.
- **Replicated within EHRNoteQA.** The positive 3B and 8B direction in development and confirmation.
- **Descriptive.** LongHealth Stage C curve, metadata gate, feasibility smoke checks, Stage E1.
- **Exploratory.** Stage B, flip coding, 1B-versus-3B curve, 20-card pilot, and the post-hoc level rule.
- **Contradicted by the tested method.** Quality-aware BM25. Stage-1 neighborhood non-inferiority. Context substituting for model scale.
- **Feasibility failure.** Span gate. PubMedQA matched-control design.
- **Unsupported.** The original central hypothesis. Clinical validation. A proven cause of the dataset difference. A deployment policy.
- **Not completed.** RQ4 as a prespecified adaptive policy. An 8B LongHealth budget curve.

## Research questions

The paper-preparation wording is `docs/results/RESEARCH_QUESTION_STATUS.md`. The 2026-09-27 requirements matrix remains the historical audit. Its label `contradicted_by_results` for RQ2 means the tested reranker, not every possible selector.

## Where paper writing starts

`docs/manuscript/preparation/README.md`

Do not draft from `docs/planning/CURRENT_EVIDENCE_MATRIX.md`. That file is a 2026-09-30 snapshot. The decision record is `docs/RESEARCH_DECISIONS.md`.
