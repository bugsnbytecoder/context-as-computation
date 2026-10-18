# Context as Computation: Compression-Aware Clinical Note Selection for Edge-Deployed Small Language Models

**Status:** internal research draft. Not a submission. Authorship, venue, and clinical claims are not finalized.

## Abstract

**Provisional.** Small local language models have limited compute and memory. Supplying more context increases cost and may not improve accuracy. This project asked how much context is useful, which kinds of context may hurt performance, and whether context selection can reduce computation without sacrificing accuracy. The completed work is a set of exploratory LongHealth context-budget runs, a negative test of one quality-aware reranker, an exploratory 1B-versus-3B comparison, a failed LongHealth evidence-span gate, a fictional mechanism benchmark, and a closed EHRNoteQA confirmation. The central hypothesis is not supported. Inside EHRNoteQA, full discharge context helped the 3B and 8B models. The same gain did not appear on LongHealth. The amount of context that helps is task- and model-dependent. That statement is not clinical validation.

## 1. Introduction

The working title is **Context as Computation: Compression-Aware Clinical Note Selection for Edge-Deployed Small Language Models**.

The practical problem is narrow. A small model running on a local machine cannot treat a long chart as free. Longer prompts take more time and more memory. They also do not guarantee a better answer. The research therefore asks three linked questions: how much context is useful, what types of context may hurt performance, and whether a selector can cut computation without giving up accuracy.

Professor direction moved the work from a single short-versus-long comparison toward explanation and generalization across models and datasets. The saved results now support a narrower statement. On EHRNoteQA confirmation, extra discharge-summary context helped the 3B and 8B models and did not reliably help the 1B model. On LongHealth, the longest retrieved pack did not beat the smaller useful budgets for the 3B model. The central hypothesis, that compact high-utility context can make a small model comparable to a larger model on unfiltered context, remains **not supported**.

## 2. Research questions

The wording below follows the requirements audit.

### RQ1. When does additional clinical context become harmful?

**Original intent.** Measure how context amount, and harmful properties of context, change multiple-choice accuracy.

**Experiments completed.** Nested BM25 budgets on fictional LongHealth for Llama 3.2 3B: Stage B (40 items, 4 patients) and Stage C (160 items, 16 other patients). A descriptive coding of 4,096-to-8,192 flips. A 50-card evidence-span gate and a 20-card pilot. A separate 60-item fictional benchmark.

**Strongest evidence.** On Stage C, accuracy rose from 5.0% with no documents to 63.125% at 512 tokens, then stopped rising at every longer budget. The requested maximum matched the 2,048-token point estimate. On EHRNoteQA confirmation, full context helped 3B and 8B, mainly on Level 2 and longer records, and Level 1 was nearly flat. The fictional benchmark supports contradiction and staleness for the 3B and 8B models only.

**Status.** Partially completed. Help and lack of further help are described. Causes are not established.

**Still needed.** Nothing further is authorized. A cause for the dataset difference would need a new protocol, and this synthesis does not start one.

### RQ2. Can context be selected using both clinical utility and computational cost?

**Original intent.** Test whether a compression- or quality-aware selector beats a simple retrieval baseline on accuracy and cost.

**Experiments completed.** One quality-aware BM25 reranker on questions 10–19, 200 items, the same 20 patients, at a matched 8,192-token budget.

**Strongest evidence.** Combined 8K minus original BM25 8K was −0.5 percentage points. The interval included zero.

**Status.** Contradicted by the tested reranker result. No successful compression-aware retrieval method has been demonstrated.

**Still needed.** Nothing further is authorized. The exploratory level rule below is not a retrieval method.

### RQ3. To what extent can context quality substitute for model scale?

**Original intent.** Ask whether better context lets a smaller model close the gap with a larger one.

**Experiments completed.** An exploratory curve for Llama 3.2 1B on already scored questions 0–9, compared with the saved 3B curve. Llama 3.1 8B has no LongHealth budget curve. EHRNoteQA confirmation scored 1B, 3B, and 8B at 2,048 tokens and at the full record.

**Strongest evidence.** Once documents were present, 1B accuracy stayed well below 3B accuracy. On EHRNoteQA, 3B and 8B both used the extra discharge context, and 1B did not. The 1B effect was near zero. That is not robustness to context, because 1B was already much less accurate.

**Status.** Partially completed. The substitution claim is not supported. What is supported is that usefulness of extra context differed by model and by dataset.

**Still needed.** Nothing further is authorized.

### RQ4. How should context selection adapt to edge-device conditions?

**Original intent.** Compare a fixed budget with a policy that changes the budget when device cost changes.

**Experiments completed.** Resource curves only. Longer prompts used more time and more peak memory. After Stage E2 closed, one level rule was scored on the saved confirmation answers.

**Strongest evidence.** For 3B and 8B, that rule kept most of the gain over a fixed 2,048-token prefix and lost well under one point relative to always using the full record. It saved 1.9% of document tokens. The interval on the accuracy gap versus always-full included zero. This does not complete RQ4.

**Status.** Not completed. The level rule is an exploratory reading of existing outputs.

**Still needed.** A policy would have to be frozen before the answers were seen. No such test is authorized.

## 3. Related-work synthesis

This section uses only references already verified in the project notes. It is not a new literature review.

Lost in the Middle reports that models use evidence differently depending on where it sits in a long prompt (Liu et al., TACL 2024). RULER and NoLiMa are synthetic tests of long-context behavior (Hsieh et al., 2024; Modarressi et al., 2025). Those papers motivate controlled manipulations. They are not evidence about this project’s clinical-note question.

HALO retrieves PubMed and Wikipedia text for MedMCQA questions and reports gains for three answer models (arXiv:2409.10011, accessed 2026-09-30). The 21 subjects in that paper are groups inside one dataset. HALO does not read patient charts, and this project did not adopt it as a method.

PubMedQA is an expert-labeled biomedical abstract question set (Jin et al., EMNLP 2019). EHRNoteQA is a credentialed discharge-summary question set (arXiv:2402.16040; PhysioNet DOI 10.13026/acga-ht95). PubMedQA has not been used as a completed model evaluation. EHRNoteQA confirmation is complete for the frozen context contrast.

[Citation incomplete: LongHealth dataset paper. The project notes name the benchmark and the 20-patient, 400-question scope, but they do not record a bibliographic entry.]

[Citation incomplete: MedMCQA. The HALO reconstruction names Pal, Umapathi, and Sankarasubbu, 2022, without a DOI in the project notes.]

[Citation incomplete: BM25. The experiments use nested BM25, but the project notes do not record a Robertson citation.]

[Citation incomplete: Llama 3 model card. Revisions are in the reproducibility appendix. A bibliographic entry was not recorded.]

## 4. Models, datasets, and hardware

| Piece | Record |
|---|---|
| Llama 3.2 1B Instruct | Revision `9213176726f574b556790deb65791e0c5aa438b6`. Local MLX 4-bit, affine, group 64. |
| Llama 3.2 3B Instruct | Revision `0cb88a4f764b7a12671c53f0838cd831a0843b95`. Same quantization. |
| Llama 3.1 8B Instruct | Revision `0e9e39f249a16976918f6564b8830bc894c89659`. Same quantization. No LongHealth budget curve. |
| Software | MLX 0.32.2 and MLX-LM 0.31.3, from the feasibility and Stage C notes. |
| Hardware | One local Mac. Models ran one at a time. Memory figures below are peak Metal, not a second device. |
| LongHealth | Fictional notes. All 20 patients and 400 questions have been scored. Not an untouched confirmation set. |
| PubMedQA | Reviewed. Contradiction path closed. Confirmation split unopened. |
| EHRNoteQA / MIMIC-IV-Note | Confirmation complete on 770 patients. Common benefit for 3B and 8B. Not clinical validation. |

The 3B model is the main LongHealth reader. It is not a substantially large model.

## 5. LongHealth context-budget methodology

Stage A validated the runner on synthetic fixtures. It did not open LongHealth.

The frozen design is nested BM25. Each longer budget is a token prefix of the same ranking, at requested sizes 0, 512, 1,024, 2,048, 4,096, 8,192, and 16,384. Zero means no document tokens. The 16,384 label is the maximum available nested pack. It did not contain 16,384 unique document tokens for most records.

Stage B scored 40 development questions from 4 patients. Stage C scored 160 questions from the other 16 patients. A pooled 200-item view exists for the later flip description and for the exploratory 1B comparison. The Stage C protocol did not authorize that pool as the primary Stage C analysis.

The frozen 16K-equivalence rule required a shorter budget to stay within 5 percentage points of the maximum-context condition under the protocol’s criterion. A harm rule for adjacent drops was also frozen. Neither rule was met.

## 6. Retrieval-quality methodology

Questions 10–19 were already used patients, not a new-patient holdout. Six packs were scored at the recorded budgets: original BM25 at 4,096 and at 8,192, and lexical-lure, competing-value, dispersion, and combined penalties at 8,192. The primary contrast was combined 8K minus original BM25 8K, with a patient-clustered interval, seed 20260922, and 10,000 replicates.

## 7. Model-scale methodology

The 1B curve was collected on questions 0–9, 200 items, 20 patients, seed 20260925. The 3B numbers in that comparison are the saved curve on the same questions. The comparison is exploratory. It does not rerun the quality-aware reranker and it does not include 8B.

## 8. Explanation methodology

Three efforts stay separate.

The 50-card evidence-span gate asked whether dataset-provided spans were sufficient. The decision was FAIL: 25 of 50 cards were labeled sufficient and 16 had poor span boundaries. The method was AI-assisted annotation accepted at the workflow level by the research owner. It was not clinician validation.

The 20-card pilot used a usable subset of those cards at 4,096 document tokens on the 1B, 3B, and 8B models. Staleness and contradiction were blocked on those notes. No contrast met the full signal rule. Every reported interval included zero.

The 60-item benchmark is fictional. It is not LongHealth. It tested contradiction, staleness, length, and other manipulations under a frozen support rule. Supported means the 3B and 8B effects share a sign, each moves by at least 10 points, the corrected interval excludes zero, and at least three content flips occur.

## 9. Results

### 9.1 Stage C, Llama 3.2 3B, 160 items

| Requested budget | Accuracy | Correct |
|---|---:|---:|
| 0 | 5.0% | 8/160 |
| 512 | 63.125% | 101/160 |
| 1,024 | 68.75% | 110/160 |
| 2,048 | 70.625% | 113/160 |
| 4,096 | 70.625% | 113/160 |
| 8,192 | 67.5% | 108/160 |
| Requested maximum | 70.625% | 113/160 |

Performance improved sharply when evidence was added. Accuracy did not improve monotonically. The 2,048-token and 4,096-token point estimates matched the maximum-context point estimate. The 8,192-token point estimate was lower, at 67.5%. Mean effective document tokens at the requested maximum were 11,346.5875, and the maximum was 12,642. No tested budget met the strict frozen −5 percentage-point 16K-equivalence rule. No plateau was identified. The harm threshold was not met. These figures are exploratory. Sixteen patient clusters limit inference. The 2,048-token and 4,096-token budgets are not clinically sufficient and are not a universal operating point.

Mean end-to-end time on the Stage C timing subset rose from 1.98 seconds at zero documents to 19.24 seconds at 4,096 tokens and 41.35 seconds at 8,192 tokens. Mean peak Metal memory rose from 2.03 GB to 2.64 GB and 3.06 GB at those same three budgets. Latency and memory increased strongly with context length.

Stage B, 40 items and 4 patients, showed the same shape at higher point estimates: 2.5%, 72.5%, 75.0%, 80.0%, 82.5%, 77.5%, and 80.0%. It is a development run, not a confirmation of Stage C.

### 9.2 Performance-drop coding

On the pooled questions 0–9, the 4,096-to-8,192 transition had 17 correct-to-incorrect flips and 10 reverse flips out of 200 items. The review packet used those 17 drops, the 10 reverse flips, and 17 matched stable-correct controls.

Across 44 cards, irrelevant material was present in 16 of 17 drop cards, 17 of 17 stable-correct cards, and 9 of 10 reverse cards. Primary codes were led by irrelevant (22 of 44), with lexical lure and added answer-relevant material also used. Misleading lexical matches, competing values, and distributed information are exploratory associations. Irrelevant material alone was common in both drop and stable cases. The coding suggested hypotheses. It did not establish causes.

### 9.3 Quality-aware reranker

| Condition | Accuracy | Correct |
|---|---:|---:|
| BM25 4K | 61.5% | 123/200 |
| BM25 8K | 60.0% | 120/200 |
| Lexical lure 8K | 59.0% | 118/200 |
| Competing value 8K | 59.0% | 118/200 |
| Dispersion 8K | 60.5% | 121/200 |
| Combined 8K | 59.5% | 119/200 |

Combined 8K minus BM25 8K was −0.5 percentage points (interval −3 to +2 points, p = 0.8736). The interval included zero. The combined pack recovered 4 of the baseline 4K-to-8K losses and also introduced other errors. Mean retrieval time stayed under 0.3 seconds in every condition, while model time was about 43 seconds at 8,192 tokens. Simple handcrafted penalties did not improve the baseline. This is a neutral-to-negative result. RQ2 is not supported by the tested selector.

### 9.4 Model scale

On questions 0–9, 1B accuracy was 20.5% at zero documents, 35.0% at 512, 40.5% at 1,024, 37.0% at 2,048, 34.5% at 4,096, 32.5% at 8,192, and 28.0% at the maximum available pack. The saved 3B curve on the same questions was 4.5%, 65.0%, 70.0%, 72.5%, 73.0%, 69.5%, and 72.5%. The 1B model was faster and used less memory: at 8,192 tokens its mean model time was 14.6 seconds and its peak was 1.45 GB, against 42.1 seconds and 3.06 GB for 3B. The 1B descriptive curve peaked earlier. The 3B model remained substantially stronger across document conditions. The gain from 512 tokens to the maximum pack, 1B minus 3B, was −14.5 points (interval −24.5 to −4.0). The comparison reused already scored questions. It does not demonstrate that context substitutes for model scale. The 8B model did not receive a LongHealth context-budget curve.

### 9.5 Fictional mechanism benchmark

Neutral 4,096-token accuracy was 19/60 for 1B (31.7%), 50/60 for 3B (83.3%), and 53/60 for 8B (88.3%). Contradiction minus that neutral condition was +3.3 points for 1B, −20 percentage points for 3B (13 flips), and −48.3 percentage points for 8B (29 flips). On 20 temporal items, the neutral condition was 20/20 for both 3B and 8B and 8/20 for 1B. Staleness reduced 3B accuracy by 80 percentage points (4/20 versus 20/20) and 8B accuracy by 35 percentage points (13/20 versus 20/20). The 1B temporal contrast had zero flips. That absence is not evidence of robustness, because 1B was already often wrong.

Length from 8,192 to 1,024 tokens had no reliable signal. Irrelevance, redundancy, lexical lure, position, and dispersion are exploratory under the frozen labels. The benchmark is fictional and controlled. It does not establish a clinical mechanism.

### 9.6 LongHealth explanation pilot

Control accuracy on the 20 cards was 8/20 for 1B and 16/20 for both 3B and 8B. No manipulation produced a reliable common mechanism. The recorded signals are no signal for irrelevance, lexical lure, late position, and dispersion. Redundancy was only an exploratory signal. All descriptive intervals included zero.

### 9.7 EHRNoteQA confirmation beside LongHealth

The confirmation population was 770 patients who had not been used in development. The primary contrast uses the 547 items whose full discharge stream is longer than 2,048 tokens. Full context minus 2,048 tokens was +11.3 points for 3B and +9.1 points for 8B. Both Holm-corrected intervals lie above zero. The frozen rule is a common long-context benefit. The 1B difference was +0.4 points, and its interval crossed zero. On all 770 items, accuracy moved from 43.1% to 43.4% for 1B, from 69.2% to 77.3% for 3B, and from 75.3% to 81.8% for 8B.

Level 1 was nearly flat: 3B moved from 336/424 to 342/424, and 8B moved from 361/424 to 364/424. Level 2 moved from 197/346 to 253/346 for 3B and from 219/346 to 266/346 for 8B. Longer and multi-note records carried most of the benefit. The development effects had the same positive direction, at +15.6 points for 3B and +19.3 points for 8B, so that direction replicated inside EHRNoteQA.

LongHealth Stage C is a different task and is not pooled with these items. For the 3B model, accuracy was 70.625% at 2,048 tokens, 70.625% at 4,096, 67.5% at 8,192, and 70.625% at the requested maximum. The maximum-minus-2,048 point difference is zero. There is no 8B LongHealth budget curve. Some retrieved context was much better than none, and the longest retrieved pack was not reliably better than the smaller useful budgets.

The structural differences are evidence-based interpretations, not proven causes. LongHealth supplied retrieved notes from the same fictional patient. EHRNoteQA supplied the discharge summaries that the question was written against. Question difficulty, the number of notes, where the answer sits in the record, record length, and model capacity all differ. Any of those could contribute. This synthesis does not assign a cause.

### 9.8 Exploratory level rule

After the confirmation was closed, the saved answers were re-read under one simple rule: Level 1 keeps the 2,048-token prefix, Level 2 keeps the full record, and a record of at most 2,048 tokens reuses that identical stream. This rule was not frozen before Stage E2. It is not confirmation, an optimized selector, or a validated deployment policy.

On all 770 items, the rule scored 331/770 for 1B, 589/770 for 3B, and 627/770 for 8B. Always-full scored 334, 595, and 630. Always 2,048 scored 332, 533, and 580. For 3B, the rule minus 2,048 was +7.3 points (interval +4.7 to +9.9) and the rule minus full was −0.8 points (interval −1.8 to +0.1). For 8B, those contrasts were +6.1 points (interval +3.6 to +8.6) and −0.4 points (interval −1.3 to +0.4). Both gaps versus always-full include zero. The 1B contrasts include zero as well.

Mean document tokens were 1,916, 2,919, and 2,975 for always 2,048, the level rule, and always full. Token savings versus always full were 1.9% (interval 1.6% to 2.2%) for every model, because the prefix does not depend on the model. Time savings were about 1.5%. The extra tokens that help 3B and 8B sit mostly in Level 2, which the rule still reads in full, so skipping the Level 1 tail saves little computation.

## 10. Negative and failed results

The 50-card span gate failed. The quality-aware reranker did not beat BM25. PubMedQA PQA-L contains 1,000 expert-labeled biomedical question-and-abstract items. The abstracts were far too short for a natural 4K or 8K context-budget study. A fixed 128-token contradiction-transfer design was considered. The generic neutral control was rejected as confounded. The matched-control repair produced 66 reliable Tier A pairs. The frozen minimum was 250. The design therefore failed feasibility. No model inference was performed. No accuracy conclusion exists. The 500-item confirmation split remains untouched. PubMedQA is not a completed cross-dataset evaluation.

These failures stay in the record. They are not evidence that contradiction has no effect, and they are not evidence that every selector would fail.

## 11. Discussion

The LongHealth curves support a limited descriptive statement. Some retrieved context is much better than none, and more context is not automatically better, on this fictional task and this 3B reader. They do not identify a sufficient budget. They do not show a confirmed harm effect under the frozen rule.

The fictional benchmark is the only place where contradiction and staleness met a prespecified support rule, and only for the 3B and 8B models. That result does not explain the LongHealth length curve. The LongHealth pilot did not find the same signal.

The reranker result closes one proposed method. No successful compression-aware retrieval method has been demonstrated. The exploratory level rule is not that method.

The two datasets answer the context-amount question differently. EHRNoteQA confirmation supports a full-record benefit for 3B and 8B. LongHealth does not show a reliable benefit of its maximum pack over the smaller useful budgets. The 1B model remained weaker on both lines of evidence, and its near-zero EHRNoteQA effect is not evidence that it is robust to context. Extra context was usable when the model was strong enough and the record still contained answer-relevant discharge text beyond 2,048 tokens. That is an interpretation of where the gains sat, not a causal proof.

## 12. Limitations

Sixteen and twenty patient clusters are small. Stage B and Stage C answer different item sets and should not be pooled for a confirmatory claim. LongHealth and EHRNoteQA are also not pooled. The requested maximum budget is shorter than its label. Coding was AI-assisted, not clinician validation. The 1B-versus-3B comparison reused questions. The 8B LongHealth curve does not exist. Synthetic items are not notes. PubMedQA abstracts cannot stand in for long charts. The level rule was chosen after the confirmation answers existed. EHRNoteQA confirmation is not clinical validation.

## 13. Responsible-data handling and reproducibility

LongHealth text, PubMedQA item text, and any future EHR notes stay out of the manuscript and out of git. Checkpoints for protected runs are gitignored. Seeds, revisions, and protocol hashes are listed in `REPRODUCIBILITY.md`. No credential is recorded here. Live Zotero was not updated because the API last returned HTTP 401.

## 14. Claim separation

Confirmed inside EHRNoteQA: on 547 changed-context confirmation items, full context beat 2,048 tokens for 3B and 8B under the frozen rule. Replicated between EHRNoteQA development and confirmation: the 3B and 8B effects were positive in both splits. Different across datasets: the LongHealth 3B maximum-versus-2,048 point difference was zero. Exploratory: the level rule on saved confirmation answers. Contradicted: the quality-aware reranker, and the claim that context substitutes for model scale. Unsupported: the central hypothesis, clinical validation, a proven cause of the dataset difference, and a deployment policy.

No further experiment is authorized. Another experiment is not required to explain the saved results. The next focus is the manuscript.

## 15. Conclusion

**Provisional.** The project has a descriptive LongHealth length curve, a negative selector result, an exploratory scale gap, a failed span gate, a fictional contradiction and staleness result, a closed PubMedQA feasibility failure, and a closed EHRNoteQA confirmation. Full discharge context helped the 3B and 8B models inside that confirmation set. It did not reliably help the 1B model. The longest LongHealth pack did not beat the smaller useful budgets. The appropriate amount of context depends on the task and on the model. The central hypothesis has not been proven. Clinical validation has not been done. No further experiment is authorized.

## References

Liu et al. Lost in the Middle. TACL 2024, 12:157–173. https://aclanthology.org/2024.tacl-1.9/

Hsieh et al. RULER. arXiv:2404.06654. https://arxiv.org/abs/2404.06654

Modarressi et al. NoLiMa. arXiv:2502.05167. https://arxiv.org/abs/2502.05167

HALO. arXiv:2409.10011, accessed 2026-09-30. DOI named in the task notes: https://doi.org/10.1145/3721201.3721385. The ACM copy was not downloaded.

Jin et al. PubMedQA. EMNLP 2019. https://aclanthology.org/D19-1259/

EHRNoteQA. arXiv:2402.16040. PhysioNet DOI https://doi.org/10.13026/acga-ht95. Confirmation supports a common benefit for the 3B and 8B models. It is not clinical validation.

[Citation incomplete: LongHealth.]

[Citation incomplete: MedMCQA, Pal, Umapathi, and Sankarasubbu, 2022.]

[Citation incomplete: BM25.]

[Citation incomplete: Llama 3 model card.]
