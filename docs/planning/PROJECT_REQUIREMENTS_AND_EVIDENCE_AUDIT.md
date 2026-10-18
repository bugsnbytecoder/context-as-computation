# Project requirements and evidence audit

**Date:** 2026-09-27  
**Starting commit:** `88e7d46cb77747859deca29d0746b1affe738fbd`  
**Machine matrix:** `docs/planning/requirements_evidence_matrix.json`  
**New inference:** not authorized

The proposal PDF and Dr. Feng's Research 101 PDF are not in this repository. This audit uses the Complete Research Journey Plan, recorded professor directions, frozen protocols, and sanitized aggregates. Later professor directions refine the proposal. They do not delete research questions that were not mentioned again.

Numbers below were read from the saved aggregate files on this date. Stage B, Stage C, the pooled exploratory curve, question indices 10–19, and the model-scale comparison stay separate. Previously used questions are not an untouched holdout.

## Original goal

Under fixed clinical-task and hardware constraints, a small language model supplied with compact, high-utility context can achieve accuracy comparable to a larger model receiving unfiltered or naively retrieved context, while substantially reducing latency and memory consumption.

That claim needs a defined task, a controlled evaluation, a measured context-selection method, and explicit token, latency, memory, and hardware constraints. It also needs a predefined meaning of comparable.

**Status: not supported.**

Observed evidence is a set of multiple-choice curves for Llama 3.2 1B and 3B on reused LongHealth questions, plus a quality-aware reranker that did not beat BM25. The interpretation is that context length and model size both matter on this task. The unresolved piece is whether a better context can make the small model statistically comparable to a substantially larger model. That experiment is missing. Saved outputs cannot create a larger model, a predefined margin, or an untouched population.

## Current research questions

### RQ1 — When does additional clinical context become harmful?

**Status: partially_completed.**

Observed: on the pinned Llama 3.2 3B reader, nested BM25 accuracy is not monotonic.

- Stage B, 4 patients, 40 questions, seed 20260914: 0 tokens 1/40 (0.025), 512 29/40 (0.725), 1024 30/40 (0.750), 2048 32/40 (0.800), 4096 33/40 (0.825), 8192 31/40 (0.775), requested 16384 32/40 (0.800). Mean effective tokens at the 16384 label: 11381.45. Technical failures: 0. Source hash prefix `772739b7ae11e776`.
- Stage C, 16 other patients, 160 questions: 0 tokens 8/160 (0.050), 512 101/160 (0.63125), 1024 110/160 (0.6875), 2048 113/160 (0.70625), 4096 113/160 (0.70625), 8192 108/160 (0.675), requested 16384 113/160 (0.70625). Mean effective tokens at the 16384 label: 11346.5875. Technical failures: 0. Source hash prefix `86b0bc153250a975`.
- No tested budget met the frozen 16K-equivalence rule. The frozen harm threshold was not met in Stage B or Stage C.
- Reviewed codes on 44 flip cards are descriptive. Primary code counts include irrelevant 22/44. These codes were not assigned experimentally. Source hash prefix `3c61cd841b5351ea`.

Length has a curve. Irrelevance, redundancy, stale evidence, conflict, and position do not have controlled experiments. Factual accuracy here means multiple-choice accuracy. Hallucination was not measured. Model-size differences belong to the exploratory RQ3 curve, not to a causal RQ1 claim.

Saved data can support a descriptive length curve. A causal account of the other RQ1 factors needs new, prespecified corruptions.

### RQ2 — Can context be selected by clinical utility and computational cost?

**Status: contradicted_by_results for the tested selector.**

Observed: original nested BM25 was the retrieval method in the budget sweeps. The smallest 16K-equivalent budget was not found. The quality-aware reranker, compared with original BM25 at 8192 tokens on 200 previously used questions and 20 patients, differed by −0.005 (interval −0.03 to 0.02, p = 0.8736, 10,000 replicates). Original BM25 at 8192 minus 4096 was −0.015 (interval −0.06 to 0.025, p = 0.6136, seed 20260922); 15 answers moved from correct to incorrect and 12 moved the other way. Source hash prefix `c68299af9808bf2b`.

A minimal sufficient subset was not established. The proposed selector did not improve on BM25. The result is negative. Latency and memory were measured for budgets, not as proof that the reranker preserved evidence.

### RQ3 — Can context quality substitute for model scale?

**Status: partially_completed as an exploratory curve. The substitution claim is not supported.**

Observed on questions 0–9, 200 items, 20 patients, seed 20260925: the 1B descriptive peak is 0.405 at 1024 tokens and the curve ends at 0.280 at maximum available context. The saved 3B curve stays near 0.70–0.73 after 1024 tokens, with a descriptive peak of 0.730 at 4096. The gain from 512 to maximum available context, 1B minus 3B, is −0.145 (interval −0.245 to −0.040). At zero documents the 1B model answered in the required format more often than the 3B model; that difference is format compliance. Source hash prefix `535f3c84a658bb87`.

The 1B model uses less time and less peak memory than the 3B model at the same budget. Improved context did not close the accuracy gap. A 3B model is not the proposal's substantially larger comparison. No non-inferiority margin was predefined for this pair. No untouched confirmation population exists.

Questions 10–19 are a previously used secondary slice, not a holdout.

### RQ4 — Should context selection adapt to edge-device conditions?

**Status: not_completed.**

Observed resource curves on one laptop show that longer prompts take more time and more peak memory. No second hardware condition was tested. No dynamic budget policy was implemented. Fixed and dynamic budgeting were not compared. Saved curves are preliminary description only.

## Professor-directed refinements

| Direction | What was done | What happened |
|---|---|---|
| The original questions may have been too simple | The work moved from one short-versus-long comparison toward nested budgets and a scale curve | The richer design still uses one fictional multiple-choice task |
| Test more patients | Stage C added the other 16 patients | The pattern was similar and still exploratory |
| Ask whether more retrieved information is always better | Nested budgets from 512 through the maximum available note | Accuracy rose, then did not keep rising |
| Identify an appropriate amount | Frozen 16K-equivalence and adjacent-change rules | No budget met the equivalence rule |
| Examine why performance drops | Computational flip analysis and 44 reviewed cards | Associations were recorded. Causes were not shown |
| Use those signals for higher-quality retrieval | Quality-aware BM25 was tested at a matched budget | It did not beat original BM25 |
| Research is not one gold-standard next step | This audit compared several unfinished requirements | The next decision is approval for a possible external dataset, not another LongHealth run |
| Remain open to a fair test of uncertain retrieval rules | The reranker was frozen and then scored | The fair test was negative |

## Decision gates

| Gate | Observed | Interpretation | Unresolved | Missing experiment | Saved data enough? | New data required? |
|---|---|---|---|---|---|---|
| 1 Literature gap | A journey-plan search was completed earlier. This audit did not repeat it. | Historically accepted for starting the project | Whether a 2026 paper already answers the hypothesis | A fresh verification pass before submission | No, if a manuscript is written | Published papers, not patient records |
| 2 Dataset and task | LongHealth five-choice questions are scorable and were used under the local restrictions | Enough for an exploratory study | Independent confirmation | A new patient population | No | Yes, for confirmation |
| 3 Oracle feasibility | A Qwen span-oracle condition exists in Stage 1 | Historical evidence that gold spans can be scored | Whether the pinned Llama models can use an oracle pack | Llama oracle arm | Partly, for Qwen only | Yes, for the current model pair |
| 4 Context-failure pattern | Length curves and reviewed flip codes | A descriptive non-monotonic pattern. The harm rule was not met | Which context feature causes the drop | Assigned corruptions | The length curve is already saved | Yes, for causal factors |
| 5 Proposed selector | Reranker minus BM25 at 8192 tokens is −0.005 | The tested selector failed | Whether some other selector could work | A different method would be a new study | Yes, for this negative result | Not for this selector |
| 6 Scale substitution | 1B remains less accurate once documents are present | Different reactions to length are not substitution | Comparability and a larger model | Predefined margin, larger model, new patients | No | Yes |
| 7 Reproducibility and ethics | Protocols, hashes, aggregates, and governance notes exist | A restricted reproducibility package exists | Public data availability and a manuscript ethics statement | None until submission | Yes, for the current records | No |
| 8 Submission readiness | Negative and missing pieces remain | Not ready | Advisor agreement on claims | Writing after approval | No | Depends on the claim set |

## Requirements checklist

The machine-readable rows are in `requirements_evidence_matrix.json`. Counts: 11 completed, 15 partially completed, 7 not completed, 1 blocked, 1 contradicted by results, 0 not applicable.

Completed: bounded task, controlled nested-budget conditions, model pins, at least one 1–3B model, clustered paired comparisons, multiple-choice accuracy, token counts, throughput, peak memory, honest negative reporting, and refusal of a clinical-validation claim.

Partial: licensing for a future real-patient set, Qwen oracle, the full baseline list, metrics and multiplicity, non-inferiority margins, evidence attribution, time to first token, matched-budget comparisons, ablations, failure analysis, the reproducibility package, the ethics statement, older citations, and advisor approval for a new scope.

Not completed: operational corruptions, a substantially larger model, hallucination measurement, calibration, energy, controlled RQ1 corruptions, and fixed-versus-dynamic budgeting.

Blocked: an RQ3 gap-closed calculation on untouched data.

Contradicted: the proposed compression-aware selector, as implemented by the quality-aware reranker.

## Claims

### Supported descriptive claims

- Retrieval above zero documents raises multiple-choice accuracy for the pinned Llama 3.2 3B reader on the Stage B and Stage C populations. Sources: stage aggregate files.
- Accuracy does not increase at every longer nested budget. Sources: stage aggregate files.
- No tested budget met the frozen 16K-equivalence rule. Sources: stage aggregate files.
- The quality-aware reranker did not improve on original BM25 at 8192 tokens. Source: `quality_aware_bm25_sanitized_aggregates.json`.
- On the reused 0–9 questions, the 1B model is less accurate than the saved 3B model once documents are present, and it uses less time and peak memory. Source: `rq3_model_scale_sanitized_aggregates.json` and `RQ3_MODEL_SCALE.md`.
- LongHealth cannot provide an untouched confirmation population. Source: `UNTOUCHED_POPULATION_COMPATIBILITY_GATE.md`.

### Supported only as exploratory findings

- The 4096-to-8192 point estimates are lower in Stage B and Stage C. The frozen harm threshold was not met, and the diagnostic intervals include zero.
- Pooled 200-item curves mix Stage B and Stage C and remain exploratory.
- The 44 card codes, including a primary label of irrelevant on 22 cards, describe selected flips. They do not prove a cause.
- The 1B curve peaks earlier than the 3B curve. The questions were already used. Twenty clusters is a small cluster count.
- Stage-1 Qwen neighborhood-versus-long comparisons, including non-inferiority not declared, belong to the earlier model family.

### Not supported

- The central hypothesis, including comparable accuracy and a substantially larger model.
- Context quality substitutes for model scale.
- More retrieved information is always better.
- More retrieved information is always harmful.
- The quality-aware reranker is a successful compression-aware selector.
- A minimal sufficient context subset was identified.
- Any result is clinical validation or new-patient generalization.
- RQ4 dynamic adaptation works.

### Not yet tested

- Assigned irrelevance, redundancy, stale evidence, conflict, and position.
- Hallucination or unsupported-claim rates.
- Calibration.
- Time to first token and energy.
- Truncation, most-recent-note, and summarization baselines on the pinned Llama models.
- A model substantially larger than 3B.
- A predefined non-inferiority test for the Llama pair.
- Fixed versus dynamic context budgets.
- Any dataset other than LongHealth.

## Addendum, 2026-10-03 — PubMedQA closeout

The research-question codes above are unchanged.

- RQ1 remains `partially_completed`. The PubMedQA contradiction transfer was not run, so it does not add a controlled-conflict result.
- RQ2 remains `contradicted_by_results` for the tested selector.
- RQ3 remains `partially_completed` as an exploratory curve. The substitution claim remains unsupported.
- RQ4 remains `not_completed`.

The new requirement, a controlled contradiction transfer on PubMedQA, is closed as `pubmedqa_matched_control_feasibility_failed_execution_closed`. It is not completed and it is not a cross-dataset model evaluation. The synthetic benchmark remains the only completed contradiction test, and it is not clinical. The sentence below that lists “any dataset other than LongHealth” as untested describes this audit’s date, 2026-09-27. Later work added the closed synthetic benchmark and this PubMedQA feasibility failure. Neither one completes a second clinical dataset.

## Project status

Completed experiments do not make the project complete. The failed untouched-population gate stands. External options are in `EXTERNAL_VALIDATION_DATASET_FEASIBILITY.md`.

The next decision recorded on the morning of 2026-09-27 was to ask Dr. Feng about EHRNoteQA access. Later the same day, Dr. Feng directed the work toward explanation and generalization. That direction is planned in `docs/protocols/EXPLANATION_AND_GENERALIZATION_PROTOCOL_DRAFT_v1.md`. It does not change the statuses above. The oracle stage is blocked. The tested selector remains a negative result. RQ4 remains unfinished. The practical next step is still Nirman’s own credentialing decision, not a model run.

Still unauthorized: model loading, inference, new LongHealth access, protected clinical text, official Tasks 2 and 3, new retrieval, prompt tuning, model or dataset downloads, clinical annotation, and adaptive retesting.

Live Zotero synchronization was not attempted because the recorded API status is HTTP 401. No Overleaf project file is present in this repository, so no manuscript file was updated.
