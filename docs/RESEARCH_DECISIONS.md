# Research Decision Log

Canonical live copy is also Zotero note `29656DCP`. Do not store secrets here.

## 2026-10-18 — Existing-results synthesis, no new experiment

The closed LongHealth and EHRNoteQA results were compared without pooling observations and without calling a model. EHRNoteQA confirmation remains a common long-context benefit for 3B and 8B. LongHealth Stage C 3B accuracy was the same at 2,048 tokens and at the requested maximum. A post-hoc rule that keeps 2,048 tokens on Level 1 and the full record on Level 2 is exploratory only. It saved 1.9% of document tokens. The central hypothesis stays unsupported. The next focus is manuscript completion. No further experiment is authorized.

## 2026-10-18 — EHRNoteQA Stage E2 confirmation closed

Status `ehrnoteqa_stage_e2_complete_execution_closed`. The 770 confirmation patients were scored with the frozen 1B, 3B, and 8B models at `P_2048` and `P_full` only. On 547 changed-context items, full context minus 2,048 tokens was +11.3 points for 3B and +9.1 points for 8B. Both Holm-corrected intervals lie above zero. The frozen rule is a common long-context benefit. The 1B difference was +0.4 points and its interval crossed zero. The development direction replicated inside EHRNoteQA. The saved LongHealth 3B point difference was zero, so the cross-dataset pattern did not replicate. No further experiment is authorized.

## 2026-10-16 — EHRNoteQA Stage E1 development run closed

Status `ehrnoteqa_stage_e1_complete_execution_closed`. The 192 development patients were scored with the frozen 1B, 3B, and 8B models. Requested labels were 2,880 and unique generations were 2,277. On 135 changed-context items, full context minus 2,048 tokens was +15.6 percentage points for 3B and +19.3 for 8B. These numbers are descriptive. The common-benefit rule was not applied. The 770 confirmation patients were not opened. Stage E2 is not authorized.

## 2026-10-16 — EHRNoteQA context-amount protocol frozen

Status `ehrnoteqa_context_amount_protocol_frozen_pending_stage_e1_authorization`. The design uses 192 development patients and 770 confirmation patients, seed `20261016`, stratified only by level and note count. Confirmation conditions are `P_2048` and `P_full`. There is no 8,192-token arm. Note order is chronological by MIMIC `note_seq`. No model was loaded and no inference ran. Stage E1 is not authorized. Protocol: `docs/protocols/EHRNOTEQA_CONTEXT_AMOUNT_PROTOCOL_v1.md`.

## 2026-10-15 — EHRNoteQA metadata gate, pass

Status `ehrnoteqa_metadata_gate_pass_budgets_unfrozen`. EHRNoteQA v1.0.1 has 962 items and 962 patients. Every item linked to a MIMIC-IV-Note v2.2 discharge summary: 1,659 notes, no unresolved or ambiguous links, and no patient mismatch. Level 1 is 529 and Level 2 is 433. One-note items are 409 and multi-note items are 553. There is no official split and no evidence-span or contradiction label. On the shared local Llama tokenizer, pack length runs from 576 to 5,791 tokens, with a median of 2,356. No pack reaches 8,192 tokens. The candidate quantile grid is 1,954, 2,356, and 4,202 document tokens, and it is not frozen. No weights were loaded and no answers were generated. Authorization flags are closed. Live Zotero API not retried. Report: `docs/planning/EHRNOTEQA_METADATA_GATE_REPORT.md`.

## 2026-10-04 — Internal evidence synthesis draft

An internal manuscript package was written from sanitized records only. It does not claim that the central hypothesis is supported, and it does not treat PubMedQA as a completed model evaluation. No model was loaded and no dataset was opened. LaTeX was checked for structure because a local compiler was not available. Live Zotero API not retried (HTTP 401). Draft: `docs/manuscript/MANUSCRIPT.md`.

## 2026-10-03 — PubMedQA contradiction path closed

Status `pubmedqa_matched_control_feasibility_failed_execution_closed`. The matched-control gate stands as a final feasibility failure for this design. The 250-pair minimum was not lowered. The 66 Tier A pairs were not scored. PubMedQA remains a reviewed secondary dataset and is not a completed cross-dataset model evaluation. No accuracy or mechanism conclusion is drawn, because no model outcome exists. The confirmation split stays untouched. The frozen protocol, amendments, and configuration hashes are unchanged. The next step is the EHRNoteQA metadata gate after PhysioNet approval. No other dataset or model experiment begins before then. Live Zotero API not retried (HTTP 401).

## 2026-10-03 — PubMedQA matched-control gate, fail

Amendment 2 replaced the marble-clock primary control with a matched evidence-consistent added claim before any repaired pair was built. The 401 prior candidates were revalidated. Tier A is 66, Tier B is 0, and Tier C is 335. Raw agreement is 1.0 and Cohen’s kappa is 1.0. The earlier 0.568 agreement remains on the record. The frozen minimum was 250 Tier A pairs, so the decision is fail. Confirmation text stayed unopened. No weights were loaded and no answers were generated. Inference stays closed. Live Zotero API not retried (HTTP 401).

## 2026-10-03 — PubMedQA development contradiction blocks, pass

Amendment 1 froze the construction rubric and the 400-item feasibility threshold before development text was opened. The shared neutral pad was reused. Of 500 development items, 401 have a valid 128-token contradiction block. Ninety-nine failed, mostly because no clean results sentence was available. Confirmation items stayed sealed. No weights were loaded and no answers were generated. Status remains closed for inference. Live Zotero API not retried (HTTP 401).

## 2026-10-02 — PubMedQA compatibility gate, conditional pass

Public PQA-L, 1,000 expert items, was inspected with tokenizers only. Document length peaks at 702 tokens, so a 4K or 8K budget curve is not available. A fixed 128-token manipulation protocol is frozen and inference stays closed. Staleness is excluded. The published 500-item test set is the untouched confirmation pool. Live Zotero API not retried (HTTP 401).

## 2026-10-02 — EHRNoteQA metadata gate ready on synthetic fixtures

PhysioNet credentialing is still pending. A fail-closed metadata gate now runs only on invented nonclinical fixtures. All credentialed-data flags stay false. No note text, question text, or identifier is written to the public report. Context budgets stay unfrozen. No model weights were loaded. Live Zotero API not retried (HTTP 401).

## 2026-09-30 — Generalization audit, design only

No inference and no download. HALO’s published evaluation used three answer models on one dataset, MedMCQA, with 21 subject groups inside that dataset. This project has no effective selector. The quality-aware reranker remains a negative result. Contradiction and staleness are supported only on the closed synthetic benchmark, for the 3B and 8B models. PhysioNet credentialing for EHRNoteQA and MIMIC-IV-Note was still open. PubMedQA was the public transfer set. Neither study was started in this decision. Live Zotero API not retried (HTTP 401).

## 2026-09-30 — Synthetic mechanism benchmark closed

Sixty fictional items and 1,920 greedy calls on local Llama 3.2 1B, Llama 3.2 3B, and Llama 3.1 8B finished under the frozen rule. Contradiction and staleness are supported in the 3B and 8B models. Length from 8,192 to 1,024 tokens has no reliable signal. The other contrasts are exploratory. This does not explain the closed LongHealth pilot and does not authorize a selector or a new dataset. Status `synthetic_mechanism_complete_execution_closed`. Results: `docs/planning/synthetic_mechanism_results.json`. Live Zotero API not retried (HTTP 401).

## 2026-09-28 — Verified-evidence explanation pilot

The 50-card candidate-span oracle stays closed as FAIL. A frozen 20-card usable subset was used for one exploratory pilot at 4,096 document tokens. Staleness and contradiction were blocked. Three local Llama models each received one greedy call per validated item-condition. No manipulation met every prespecified signal criterion after item-level inspection. Redundancy pointed the same way for the 3B and 8B models, but the shared gain was one item and the descriptive intervals included zero. This is not clinical validation and not a dataset-level generalization test. Execution is closed. Live Zotero API not retried (HTTP 401).

## 2026-09-28 — Candidate-span sufficiency gate failed

The frozen 50-card packet received two AI-assisted annotation passes and an adjudication. These are workflow-level annotations, not card-by-card human review and not clinical validation. Final result: 25 sufficient (50 percent), 20 insufficient (40 percent), 5 uncertain (10 percent). Poor span boundaries: 16 of 50. Oracle decision `FAIL`. The source mapping was opened only after the final labels were frozen. No question-answering inference was run. Status `evidence_sufficiency_ai_annotation_complete_pending_owner_decision`. Live Zotero API not retried (HTTP 401).

## 2026-09-28 — Native template fairness frozen; evidence packet ready

Llama 3.2 1B, Llama 3.2 3B, and Llama 3.1 8B will each use their official chat template. The changing date is pinned to `26 Jul 2024`, and tools stay off. The audited renders matched. Decision `native_template_fairness_frozen`. A 50-card LongHealth candidate-evidence packet was then built with seed `20260928` for Nirman’s sufficiency review. Status `evidence_sufficiency_packet_ready_pending_nirman_review`. The spans are not called verified sufficient evidence. No inference was run. Live Zotero API not retried (HTTP 401).

## 2026-09-28 — Llama 3.1 8B synthetic feasibility conditional pass

Official `meta-llama/Llama-3.1-8B-Instruct` revision `0e9e39f249a16976918f6564b8830bc894c89659` was downloaded after the Llama 3.1 Community License was accepted and converted locally to MLX 4-bit affine group 64. Synthetic 1K, 4K, and 8K calls completed. Peak Metal memory at 8K was 5.7072 GB. No silent truncation. Tokenizer class `token_ids_compatible_but_files_differ`. Optional 16K smoke completed at 6.6838 GB peak. Status `conditional_pass`. The 18 missing synthetic explanation calls were then run. The earlier 36 Llama 3.2 calls were kept. Three-model runner status remains `conditional_pass` because the chat template differs. No scientific conclusion. Clinical access remains false. Live Zotero API not retried (HTTP 401).

## 2026-09-28 — Synthetic explanation runner conditional pass

The Llama 3.1 8B gate is `fail_terminal` for unattended continuation: a retry of revision `0e9e39f249a16976918f6564b8830bc894c89659` still returned HTTP 403. No fallback was downloaded. The synthetic runner used local Llama 3.2 1B and 3B only. Eighteen fictional fixtures passed factor isolation. Thirty-six greedy calls finished with matching document-token counts and no silent truncation. Resume did not overwrite verified calls. Status `conditional_pass`. This is an operational check, not a scientific result. Clinical access remains false. Report: `docs/planning/SYNTHETIC_EXPLANATION_RUNNER_VALIDATION.md`. Live Zotero API not retried (HTTP 401).

## 2026-09-28 — Llama 3.1 8B file download refused

Battery power is no longer a stop for this gate. A resumed download of `meta-llama/Llama-3.1-8B-Instruct` revision `0e9e39f249a16976918f6564b8830bc894c89659` was refused with HTTP 403 gated-repository access. Metadata for the revision remains readable. Weights were not downloaded. Conversion and synthetic runs were not started. Status `stopped_file_access_denied`. The Llama 3.1 Community License had not been accepted on the official model page. Token not logged. No fallback model was used.

## 2026-09-27 — Llama 3.1 8B synthetic feasibility stopped before download

Official metadata access succeeded for `meta-llama/Llama-3.1-8B-Instruct` revision `0e9e39f249a16976918f6564b8830bc894c89659` (gated manual; 8,030,261,248 parameters). The Mac was on battery power, so the official snapshot was not downloaded and no synthetic generation was run. Status `stopped_before_download_not_on_ac_power`. Not a model rejection. Clinical inference remains unauthorized. Token not logged. Report: `docs/planning/LLAMA31_8B_SYNTHETIC_FEASIBILITY_GATE.md`.

## 2026-09-27 — Professor-directed explanation and generalization plan

Dr. Yunhe Feng’s current highest-priority direction, recorded this date: “I think it is more important to focus on the explanation and generalization. For example, how to explain the long context may lead to bad performance. Can we observe the similar patterns across models and datasets?” This is a plan, not a result and not an authorization. The oracle pilot is blocked until evidence sufficiency is reviewed. The draft larger-model pair is official Llama 3.1 8B Instruct, with Granite 3.3 8B Instruct as fallback. Neither was downloaded. EHRNoteQA remains conditionally viable; its official page contains two conflicting length labels, so 8192 tokens is not frozen. Status `explanation_generalization_draft_not_authorized`. Protocol: `docs/protocols/EXPLANATION_AND_GENERALIZATION_PROTOCOL_DRAFT_v1.md`. Live Zotero API not retried (HTTP 401).

## 2026-09-27 — Requirements audit and external-dataset feasibility

No new inference. The failed untouched-population gate is preserved. The central hypothesis is not supported: the completed Llama sweeps do not contain a predefined comparability test, a substantially larger model, a successful compression-aware selector, or an untouched confirmation population. RQ1 is partial (context-length curves only). RQ2 is negative for the tested reranker. RQ3 is exploratory and not confirmatory. RQ4 is not tested. EHRNoteQA is the only conditionally viable external candidate found; access is credentialed and is not authorized by this decision. Status `requirements_audit_recorded_no_new_experiment`. Reports: `docs/planning/PROJECT_REQUIREMENTS_AND_EVIDENCE_AUDIT.md`, `docs/planning/EXTERNAL_VALIDATION_DATASET_FEASIBILITY.md`. Live Zotero API not retried (HTTP 401).

## 2026-09-27 — Untouched-population confirmation stopped at the compatibility gate

Metadata-only inspection. LongHealth has the same 20 patients and 400 five-choice questions already known to this project. Indices 0–9 and 10–19 were both previously scored. Official Task 2 reuses those questions with randomly sampled notes from other patients and an alternating unanswerable option; it is not an untouched population. No protocol freeze, no inference, no model load. Status `untouched_population_gate_stopped`. Report: `docs/planning/UNTOUCHED_POPULATION_COMPATIBILITY_GATE.md`. Live Zotero API not retried (HTTP 401).

## 2026-09-25 — RQ3 same-family scale comparison closed

Exploratory only, not confirmatory. Official Llama 3.2 1B Instruct `9213176726f574b556790deb65791e0c5aa438b6` (1,235,814,400 parameters), local MLX 4-bit affine group 64, compared with saved Llama 3.2 3B Instruct `0cb88a4f764b7a12671c53f0838cd831a0843b95`. Tokenizer vocab IDs and chat template matched. Questions 0–9 and 10–19 were already used. On questions 0–9 the 1B descriptive peak is 1024 tokens (0.405) and accuracy then falls to 0.280 at maximum available context. The saved 3B curve stays near 0.70–0.73 after 1024 tokens, with a descriptive peak at 4096 (0.730). The 1B model does not benefit from more context than the 3B model. Gain from 512 to maximum available, 1B minus 3B: −0.145 (diagnostic 95% interval −0.245 to −0.040). Technical failures: 0. Quality-aware reranker was not rerun. Tasks 2 and 3 were not opened. No cloud inference. Status `rq3_model_scale_closed`. Aggregates: `docs/planning/rq3_model_scale_sanitized_aggregates.json`.

## 2026-09-25 — Quality-aware BM25 4K-versus-8K correction

Saved held-out predictions only. Original BM25 8192 minus 4096: −0.015 (95% interval −0.06 to 0.025, p = 0.6136, seed `20260922`, 10,000 repetitions). Correct→incorrect 15, incorrect→correct 12. The combined reranker contrast remains −0.005 and is not a success. Status `quality_aware_bm25_heldout_closed`.

## 2026-09-21 — 44-card qualitative coding complete

Initial qualitative labels were generated using an automated model-assisted workflow under the predefined codebook and subsequently reviewed. These labels are exploratory and were not clinician validated. 44/44 final reviewed labels. Status `performance_drop_ai_annotation_approved_exploratory_use_closed`. Counts: `docs/planning/performance_drop_ai_annotation_sanitized_aggregates.json`. Method: Amendment 2. Live Zotero API not retried (HTTP 401).

## 2026-09-16 — Local interactive blinded annotation interface

Human-review authorization by Nirman Khadka for the 44-card blinded packet only. A local `127.0.0.1` interface displays cards and autosaves Nirman’s selections; it does not generate or prefill labels. Ingestion remains unauthorized. Development used synthetic fixtures only. The real packet was not opened during interface development. An accidental upload of the blinded review packet is recorded as a deviation: no hidden identity file, group identities, model answers, gold answers, or completed labels were included. ChatGPT did not provide labels. The reviewer remained blinded. Status `performance_drop_human_annotation_authorized_pending_nirman`. Live Zotero API not retried (HTTP 401). Launch: `python scripts/run_performance_drop_review.py`.

## 2026-09-16 — Bounded performance-drop 44-card packet generation

Single-use authorization by Nirman Khadka. Generated a gitignored blinded 44-card HTML packet plus blank CSV form and a separate mapping file. Census: 17 primary 4096→8192 correct→incorrect, 10 reverse flips, 17 same-patient stable-correct matches (0 fallbacks), 0 stable-unsuccessful cards. Seed `20260916`. Field-isolated extraction of six question fields succeeded. No annotation, no prefilled labels, no model, no inference. Authorization consumed. Status `performance_drop_cards_generated_pending_nirman_review`. Live Zotero API not retried (HTTP 401). Counts: `docs/planning/performance_drop_card_generation_counts.json`.

## 2026-09-16 — Performance-drop evidence-card sampling amendment 1

Planning only. Parent protocol v1.0 hashes unchanged. First packet frozen at 44 cards: 17 primary 4096→8192 correct→incorrect (census), 10 reverse flips (census), 17 one-to-one matched stable-correct controls without replacement (same stage, same patient when available, then `n_supporting_documents`, tertiles, seed `20260916`). Stable-unsuccessful cases not carded. Clustered flip-rate intervals will not be added. Question-field extraction not authorized. No protected cards created. Status `performance_drop_card_amendment_frozen_pending_bounded_card_generation_authorization`. Live Zotero API not retried (HTTP 401). Doc: `docs/protocols/PERFORMANCE_DROP_ANALYSIS_PROTOCOL_AMENDMENT_1.md`.

## 2026-09-16 — Existing-run performance-drop diagnostic analysis (computational)

Single-use authorization by Nirman Khadka. Existing Stage B/C artifacts only. 200 selected questions / 20 patients. Primary 4096→8192 correct→incorrect: Stage B 3/40, Stage C 14/160, pooled exploratory 17/200. Prefix nesting held. P_0 separate. BM25 scores, query-term features, and gold-span oracle features unavailable in saved artifacts (LongHealth not opened). Blinded evidence-card content withheld: protocol v1.0 does not specify card selection or comparison sampling. Authorization consumed and closed. Status `performance_drop_computational_analysis_complete_pending_human_annotation`. No inference. No Tasks 2/3. Live Zotero API not retried (HTTP 401). Aggregates: `docs/planning/performance_drop_sanitized_aggregates.json`.

## 2026-09-16 — Professor-directed performance-drop analysis protocol freeze v1

Planning only. Frozen analysis protocol for why some answers changed from correct to incorrect when more nested BM25 same-patient context was added. Population: existing 200 selected questions / 20 patients from a custom nested-BM25 context-budget experiment based on LongHealth’s same-patient Task 1 setting (question indices 0–9). Not the complete official LongHealth Task 1 benchmark. Stage B and Stage C identities preserved; pooled 20-patient view explicitly approved as exploratory/descriptive only. Primary transition 4096→8192. Added-context unit is the newly appended nested prefix interval. Annotation codebook and deployable vs oracle features frozen. Human review by Nirman after a later written authorization. Status `frozen_pending_analysis_authorization`. All analysis and inference flags false. Parent protocol v1.1 hashes unchanged. No analysis run. No LongHealth, model, or Tasks 2/3 access. Live Zotero API not retried (HTTP 401 administrative). Docs: `docs/protocols/PERFORMANCE_DROP_ANALYSIS_PROTOCOL_v1.md`.

## 2026-09-16 — Stage C Task-1 remaining-160 expanded-patient nested-BM25 sweep

Stage C only, protocol v1.1, professor direction to test more patients first. Local Llama 3.2 3B Instruct MLX 4-bit. 160 Task-1 remaining items, 16 reserved patients; Stage B patients excluded. 1,120 unique accuracy + 896 timing calls; 0 technical failures. P_0 5.0%; 512 63.125%; 1024 68.75%; 2048 70.625%; 4096 70.625%; 8192 67.5%; requested 16384 / max-available 70.625%. No tested budget met the frozen 16K-equivalence criterion. No plateau was identified under the frozen protocol definition. −10 pp sensitivity (separate): 1024. Harm threshold not met. Exploratory empirical best (tie-break): 2048. Pooled 200-item analysis not performed (not in frozen protocol). Live Stage C authorization consumed and closed. Tasks 2/3 remain unauthorized. Log: `docs/planning/STAGE_C_EXPANDED_PATIENT_SWEEP.md`. Aggregates: `docs/planning/stage_c_sanitized_aggregates.json`. Zotero `M233537V` (local note updated; live API pending HTTP 401).

## 2026-09-14 — Stage B result closeout and frozen-analysis correction

Human review accepted the Stage B development-40 run as an operationally valid descriptive development run. No new inference. No additional LongHealth items. Live execution authorization is consumed and closed. Primary plateau result corrected to: No plateau was identified under the frozen protocol definition. The 4096→8192 change remains a descriptive adjacent decline of 5.0 percentage points (not a plateau; harm threshold not met; diagnostic clustered interval includes zero). Requested 16384 remains the frozen budget label; narrative wording is the requested 16K condition, representing the maximum available nested context for these records (mean effective document tokens 11381.45; max 12379). Frozen accuracies unchanged. Local Zotero note content updated; live API sync pending HTTP 401. Stage C and Tasks 2/3 remain unauthorized.

## 2026-09-14 — Stage B Task-1 development-40 nested-BM25 context-budget sweep

Stage B only, protocol v1.1. Local Llama 3.2 3B Instruct MLX 4-bit. 40 Task-1 development items, four designated patients. 280 accuracy + 224 timing calls. P_0 2.5%; 512 72.5%; 1024 75.0%; 2048 80.0%; 4096 82.5%; 8192 77.5%; requested 16384 / max-available 80.0%. No tested budget met the frozen 16K-equivalence criterion. No plateau was identified under the frozen protocol definition. −10 pp sensitivity (separate): 2048. Harm threshold not met. Descriptive/exploratory only. Stage C and Tasks 2/3 remain unauthorized. Log: `docs/planning/STAGE_B_DEVELOPMENT_SWEEP.md`. Aggregates: `docs/planning/stage_b_sanitized_aggregates.json`. Zotero `M233537V` (local note updated; live API pending HTTP 401).

## 2026-09-14 — Stage A synthetic runner-on-hardware validation

Protocol v1.1 accepted. Stage A authorized for synthetic fixtures only. Pinned Llama 3.2 3B Instruct `0cb88a4f764b7a12671c53f0838cd831a0843b95` MLX 4-bit ran all seven document budgets including P_0. Nesting, token accounting, identical-prompt collapse, checkpoints, and timing instrumentation validated. No LongHealth. No Stage B. Scientific flags remain false. Log: `docs/planning/STAGE_A_VALIDATION_LOG.md`. Zotero `M233537V`.

## 2026-09-14 — Context-budget sweep protocol v1.1 amendment (pre-execution)

Human review of v1 required corrections before any runner validation. v1 files and hashes remain immutable. v1.1 adds a P_0 zero-document baseline; renames the engineering measure to smallest 16K-equivalent budget (not clinical sufficiency); restricts Stage B to descriptive/engineering language; counts all in-field retrieved text toward the document budget; freezes identical-prompt collapse; blinds complexity labels; states BM25 stem-only query exclusions; and records full SHA-256 of tokenizer/config/manifest artifacts. Status remains `protocol_frozen_pending_execution_approval`. Stage A is not authorized. LongHealth not opened. Docs: `docs/protocols/CONTEXT_BUDGET_SWEEP_PROTOCOL_v1.1.md`, amendment `docs/protocols/CONTEXT_BUDGET_SWEEP_PROTOCOL_AMENDMENT_1.md`. Zotero `M233537V`.

## 2026-09-14 — Professor-directed context-budget sweep protocol freeze v1

Frozen nested-BM25 amount-sweep protocol for Llama 3.2 3B Instruct (`0cb88a4f764b7a12671c53f0838cd831a0843b95`, local MLX 4-bit). Status `protocol_frozen_pending_execution_approval`. Document-context grid 512–16384 with exact token-prefix nesting. Development 40 is Stage B exploratory; previous reserved 160 is optional Stage C post-confirmatory only; Task 2 remains future confirmation and was not opened. Scientific execution remains unauthorized. No LongHealth access, no inference. Docs: `docs/protocols/CONTEXT_BUDGET_SWEEP_PROTOCOL_v1.md`. Zotero `M233537V`.

## 2026-09-14 — Llama 3.2 3B Instruct feasibility retry (preferred primary)

Authenticated Hub access succeeded for `meta-llama/Llama-3.2-3B-Instruct` (gated=manual; license/token valid for this account). Immutable revision `0cb88a4f764b7a12671c53f0838cd831a0843b95`. Official 128K Instruct snapshot converted locally to MLX 4-bit (affine, group 64). Synthetic 512/2K/8K/16K A–E tests valid; 16K prompt 16493 tokens with matching generator count; no silent truncation; peak Metal ~3.87 GB. Selected as primary. Granite 3.3 2B remains fallback. Not scientific approval. Budget-sweep protocol not frozen. LongHealth not opened. Token not logged. Zotero `URTEA4FR`.

## 2026-09-14 — Compliant replacement model feasibility gate

Historical first pass (no token): Llama 3.2 3B Instruct was gated (`gated=manual`) and weights were not downloaded. IBM Granite 3.3 2B Instruct revision `707f574c62054322f6b5b04b6d075f0a8f05e0f0` was converted locally to MLX 4-bit; synthetic 16K prompt 16474 tokens, no silent truncation, peak Metal ~3.04 GB. That selection as primary is **superseded** by the same-day Llama retry above; Granite remains the validated fallback. Not scientific approval. LongHealth not opened. Memo: `docs/planning/COMPLIANT_MODEL_FEASIBILITY_GATE.md`. Zotero `URTEA4FR`.

## 2026-09-14 — Professor-directed context-amount brainstorming

Dr. Feng asked whether more retrieved “relevant” information is always better, and said amount should match question information need. The original proposal already called for context–accuracy–efficiency **curves** (RQ1) and a **minimal sufficient** subset (RQ2); Stage-1 only compared 2K vs 16K and cannot locate saturation or harm. Proposed next study (not started): nested BM25 prefix sweep (512–16K / all-available) on a **compliant** model; reserved 160 Task-1 if reused = exploratory post-confirmatory only; untouched confirmation closest to the new question is LongHealth Task 2. Qwen remains policy-excluded historical evidence. Models not finalized. Memo: `docs/planning/PROFESSOR_CONTEXT_AMOUNT_BRAINSTORM.md`. Zotero `HVMT7ASR`.

## 2026-09-14 — Professor model restriction (China-origin OSS)

Dr. Yunhe Feng instructed Nirman not to use open-source models released by Chinese companies and to consider Llama, Mistral, GPT-OSS, or other open-weight alternatives. Future Qwen/Alibaba/DeepSeek/BAAI and unverified-provenance execution is fail-closed (`cac/model_policy.py`). Completed Qwen and BGE runs are preserved, immutable, and **policy-excluded preliminary evidence** — not the project’s final compliant evaluation. Weights were not deleted. No new inference. Recommended replacement (pending Nirman approval): Llama 3.2 3B primary, Llama 3.2 1B scale, Granite 3.3 2B independent, Ministral 3 optional, GPT-OSS-20B larger comparator only. Any rerun of the same 160 Task-1 items must be labeled **Policy-driven locked model-substitution replication**. Docs: `docs/governance/MODEL_GOVERNANCE.md`, `docs/governance/CHINA_ORIGIN_MODEL_COMPLIANCE_REVIEW_v1.md`, `docs/planning/MODEL_REPLACEMENT_MEMO_FENG.txt`. Zotero `PEJZDB5A`.

## 2026-09-14 — Stage-1 scientific synthesis

Stage-1 Task-1 is complete as a confirmatory reserved evaluation. 3B neighborhood-1 114/160 = 71.25% vs 3B long 16K 123/160 = 76.875%; Δ = −5.625 pp; clustered 95% CI −11.25 to +0.625 pp; engineering NI not shown at −5 or −10 pp. Median latency 12.8 s vs 79.9 s (~6.2×); peak Metal ~2.42 vs 2.88 GB. Corrected exact-span coverage: long 100%, BM25 58.75%, neighborhood 56.25%, oracle 100%. Neighborhood did not beat BM25. Span oracle did not beat long context. Recommended next controlled study (not started): Task 3 missing-information/abstention, pending Nirman and Dr. Feng. Synthesis: `docs/results/STAGE1_SCIENTIFIC_SYNTHESIS_v1.md`. Zotero `JW68IUUH`.

## 2026-09-13 — Stage-1 reserved results integrity audit

Audit of completed run `stage1_task1_reserved_evaluation_v1_1` (fingerprint unchanged). Accuracy, clustered bootstrap, McNemar/Holm, OOM denominator, and timing summaries independently recomputed and matched the closeout report. Primary non-inferiority remains not met. The published 0% CSV exact-span coverage for retrieval and long 16K is a reporting gap: `csv_exact` was only computed for span-oracle conditions. Independent reconstruction of the same contexts (checksum match 160/160) finds long 16K exact-span coverage 160/160 and BM25/neighborhood about 58.75%/56.25%. Original aggregates file preserved; erratum in `artifacts/audits/`. Zotero audit note `IGPXZGVW`. Decision: **Valid with reporting correction**. Accuracy and NI unchanged. No rerun. Do not start another experiment from this audit.

## 2026-09-13 — Stage-1 Task-1 Reserved Evaluation v1.1 completed

Immutable run `stage1_task1_reserved_evaluation_v1_1` finished: 1120/1120 accuracy item-conditions, 320/320 timing records, 0 technical-failure log lines, 0 OOM. Fingerprint `b9a77d452c833e69d35f680da43f859e807dc52a91b9fc4064e03b91907c0c28`. Primary 3B neighborhood-1 114/160 = 71.25% versus 3B long 16K 123/160 = 76.875%; clustered-bootstrap 95% interval for the difference is −11.25 to +0.625 pp. Non-inferiority is **not** declared at −5 pp or −10 pp because the lower bound is below both engineering margins. Secondary Holm: 1.5B neighborhood versus 3B long is significant (p_holm = 0.00658); 3B neighborhood versus 3B BM25 is not (p_holm = 1.0). Timing: 3B long median end-to-end 79.9 s versus 3B neighborhood 12.8 s; energy not claimed. Interpretation is limited to fictional LongHealth Task-1 MCQ on this hardware. Do not start Task 2/3, Stage 2, Groq, selector retuning, or paper writing. Item-level payloads remain gitignored. Aggregates: `artifacts/stage1_task1_reserved_evaluation_v1_1_aggregates.json`. Workbook sheet **Stage 1 Reserved Evaluation**. Zotero note `K9QKURDX`.

Operational deviations after unblinding (procedure preserved; completed predictions not rewritten): loader now excludes Task 2/3 question indices 10–19 instead of aborting reserved patients; checkpoint resume ignores `execution_commit` after a later git HEAD; AC was lost once and remaining execution continued on battery by operator instruction.

## 2026-09-14 — Stage-1 production reserved executor completion

Completed the production MLX reader factory (pinned 3B and 1.5B revisions only; no remote fallback), canonical CSV exclusive-offset padded span oracle, and actual four-condition timing executor with warm-ups, measured repeats, and timing checkpoints. Synthetic end-to-end orchestration was verified with DummyReservedReader. Frozen protocol hashes unchanged. `reserved_evaluation_authorized` remains false. No reserved or development clinical text was opened. No Groq. The real run directory was not created. Zotero notes: correction on `YUBJGHR8`; new note `T9UV8FP2` (**Stage-1 Production Runner Completion**).

**Correction to the earlier readiness record:** The initial readiness check verified authorization, checkpointing, and synthetic orchestration, but the production MLX reader, canonical CSV span-oracle execution, and actual timing executor were not yet complete. No reserved data were opened. Production readiness was established only after the subsequent completion task.

## 2026-09-14 — Reserved evaluation runner (code-only)

Implemented a fail-closed reserved runner with a sealed authorization capability, reserved-only loader, atomic checkpoints, resume, readiness CLI, and synthetic-reader tests. Frozen protocol hashes unchanged. `reserved_evaluation_authorized` remains false. No reserved or development clinical text was opened. No Groq. Real run directory `stage1_task1_reserved_evaluation_v1_1` was not created. See `docs/protocols/STAGE1_RESERVED_EXECUTION_RUNBOOK.md`. Zotero note `YUBJGHR8`.

The initial readiness check verified authorization, checkpointing, and synthetic orchestration, but the production MLX reader, canonical CSV span-oracle execution, and actual timing executor were not yet complete. No reserved data were opened. Production readiness was established only after the subsequent completion task.

## 2026-09-14 — Stage-1 Task-1 reserved protocol Amendment 1 and synthetic preflight

Amendment 1 (v1.1) corrects hardware wording, OOM denominator, coverage-proxy naming, compression denominators, long-context ordering, token accounting, non-inferiority interpretation, span-oracle construction, and mandatory 1.5B timing. Original v1.0 hashes remain: document `3345e0c1f52c2944c1fbcea6d6aec7258e61902f4113c05787ed67096aaa8697`, configuration `26489f4ffc5cd9d3188795c1cd49ba385365a785e5a8296fd3cb5eea671fb554`. Amended hashes: document `4967e4ee366d683164198fa6ba19845ad8759c8f41d0018230b32349ee999fec`, configuration `1d9d57981674e616a6773075c7933c0fc21d1f54339f74e6314b67c7c436f6fb`. Authorization file `configs/stage1_task1_reserved_execution.json` has `reserved_evaluation_authorized: false` and `execute_inference: false`. Synthetic preflight passed (Zotero note `GQ98W5TQ`). No reserved load. No Groq.

## 2026-09-14 — Stage-1 Task-1 reserved protocol freeze

Planning-only freeze. No reserved patients loaded. No inference. No Groq. Protocol: `docs/protocols/STAGE1_TASK1_RESERVED_PROTOCOL.md` SHA-256 `3345e0c1f52c2944c1fbcea6d6aec7258e61902f4113c05787ed67096aaa8697`. Config: `configs/stage1_task1_reserved_protocol.json` SHA-256 `26489f4ffc5cd9d3188795c1cd49ba385365a785e5a8296fd3cb5eea671fb554`. Candidate `bm25_neighbor_1_2048`; baseline `bm25_2048`; primary reader Qwen2.5-3B revision `4f83f8f146fdf28b512a06562b671d7af4fab457`; scale reader Qwen2.5-1.5B revision `8b403126fc14f14cfc99bb4cfa72ecbc129ea677`. Primary comparison: 3B neighborhood-1 vs 3B long 16K with NI margins −5 pp (strict) and −10 pp (sensitivity), patient-clustered bootstrap. Execution remains unauthorized until Nirman approves.

## 2026-09-12 — Groq API (optional remote resource)

Groq API is available as an optional remote research resource. It is not approved for the current local Context Baseline Pilot. Each experimental use requires a defined scientific purpose, dataset-permission review, exact model verification, and separate approval.

## 2026-09-13 — Research software architecture

Modular Python package under `Context_as_Computation/`. Oracle Gate 1 and Context Baseline Pilot 1 are immutable. Future runs are configuration-driven.

## 2026-09-13 — Dense Retrieval Pilot 1

Run `dense_retrieval_pilot_1_qwen25_1p5b`. One embedding model `BAAI/bge-small-en-v1.5` (`5c38ec7c405ec4b44b94cc5a9bb96e735b38267a`). Dense accuracy 20/40; CSV exact-span coverage 32.5%. Did not beat BM25 by 10 pp on accuracy or coverage. Keep BM25 as the stronger simple baseline. Do not implement a hybrid retriever or start 3B automatically.

## 2026-09-13 — Capped Neighbor BM25 Pilot 1 (final development-set selector)

Run `capped_neighbor_bm25_pilot_1`. Fixed packing: question-only BM25, 256/32 chunks, ~1,536-token BM25 reserve, at most two neighbors (at most one per BM25 chunk), previous/next same-document candidates ranked by parent score then neighbor score then prev-before-next, then BM25 fill to 2,048. Inclusion 37/40 = 92.5%; CSV exact 26/40 = 65.0%; max tokens 2,046; 40/40 valid construction. Qwen2.5-1.5B 25/40 = 62.5%; Qwen2.5-3B 26/40 = 65.0%; 100% valid. Decision: Retrieval pass; not a practical accuracy pass (best reader 65% < 67.5%). This is the last selector-development experiment on these 40 questions. Freeze Stage 1 next. Do not start another selector. Do not access reserved patients.

## 2026-09-13 — Anchor-Preserving BM25 Neighborhood Pilot 1

Offline diagnostic `bm25_anchor_preserving_neighbor_pilot_1_qwen25_3b`. Fixed packing: question-only BM25, 256/32 chunks, ~1,024-token BM25 anchors, then prev/next round-robin neighbors, then BM25 fill to 2,048. No hyperparameter search. Supporting-document inclusion 34/40 = 85.0% (below the 92.5% inference gate). CSV exact coverage 67.5%; agreement-subset exact 69.2%; max context tokens 2,047. Gold unused during selection. Reader inference was not run. The fixed design did not prevent the neighborhood document-inclusion loss. Do not retune this packing. Do not access reserved patients.

## 2026-09-13 — Qwen2.5-3B Reader Comparison Pilot 1

Run `qwen25_3b_reader_comparison_pilot_1`. Frozen 1.5B contexts; retrieval not rerun. 3B MLX 4-bit `mlx-community/Qwen2.5-3B-Instruct-4bit` (`4f83f8f146fdf28b512a06562b671d7af4fab457`). Results: BM25 24/40; neighborhood 27/40; span oracle 32/40. Stronger-reader rule Pass on span-oracle +10 pp vs 1.5B (McNemar p=0.29, not claimed significant). Neighborhood-with-3B Fail (+7.5 pp vs 3B BM25). Diagnosis: remaining context selection still important; retrieval still limiting. Do not access reserved patients or start 7B automatically.

## 2026-09-13 — BM25 Neighborhood Expansion Pilot 1

Run `bm25_neighborhood_pilot_1_qwen25_1p5b`. Offline proximity diagnostic on saved BM25 selections: 19/40 CSV exact-coverage misses; 10 questions could gain full CSV coverage from a distance-1 neighbor (precondition passed). Neighborhood selector `bm25_neighbor_1_2048` scored 27/40 (67.5%) with CSV exact coverage 67.5% (+15 pp vs BM25 52.5%). Accuracy +5 pp, below the 10 pp accuracy bar. Decision: Pass on coverage. Interpretation: more exact evidence without a 10 pp reader gain. Recommended next step is a separately approved Qwen2.5-3B comparison. Do not access reserved patients.

## 2026-09-13 — Failure Attribution Diagnostic 1

Run `failure_attribution_1_qwen25_1p5b`. CSV document-relative exclusive offsets are the canonical evidence intervals. JSON fractional spans agree on 66/88 development intervals. BM25 exact-interval coverage was 52.5% versus 97.5% document-level inclusion. Span-oracle padded scored 28/40. Prespecified rule: retrieval is the primary development bottleneck. Do not auto-start a 3B model or a new retriever.

## 2026-09-13 — Flattened layout

Lab root `ResponsibleAILabs/` only holds the project folder. Planning docs, PDFs, and Zotero inventory files were moved into `Context_as_Computation/docs/` and `artifacts/zotero/`. Nested `src/.../data/`, `context/`, `retrieval/` packages were flattened into single-module files. Extra config and doc subfolders were removed. The Python package is `cac/` so the long project name is not repeated under `src/`. Completed Oracle Gate 1 and Context Baseline Pilot 1 are first-class runs under `artifacts/runs/`, not a separate legacy registry. Original MLX workspaces remain in `experiments/` and were not rewritten.
