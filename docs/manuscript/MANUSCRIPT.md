# When Does More Clinical Context Help? Task- and Model-Dependent Effects in Local Language Models

Nirman Khadka and Yunhe Feng. Responsible AI Lab, University of North Texas. 19 October 2026.

## Abstract

A longer clinical record is not free for a model that runs on one machine, and extra text can add the answer or add material the model does not use. We compared context amount, model capacity, and computational cost in two question-answering settings. LongHealth used BM25-selected prefixes of fictional patient records. EHRNoteQA used discharge summaries linked to each question, with a held-out confirmation set. Full linked discharge context improved confirmation accuracy by 11.3 percentage points for a 3B model and by 9.1 points for an 8B model. The same benefit did not appear reliably for the smallest model, or when the longest LongHealth context was compared with a shorter useful context. The usefulness of additional context depended on the task and on model capacity. Code is available at https://github.com/bugsnbytecoder/context-as-computation.

## 1. Introduction

A local clinical reader pays for every extra token in time and memory. A longer chart can also add irrelevant, competing, or difficult-to-use text. The decision is whether the next span of clinical text improves the answer enough to justify its cost.

That decision is difficult because the question-document relationship, the reader's capacity, and the deployment budget move together. Most long-context studies change one of these factors, often on non-clinical tasks or with a single hosted model, and they rarely report peak memory for one local process. A retrieved-fragment result also need not hold for the note a question was written against.

We evaluated the pattern with three locally deployed model scales. LongHealth selects nested prefixes from longer fictional patient records with BM25. EHRNoteQA uses the discharge summaries linked to each question. The settings are analyzed separately because the intervention is different. On the held-out discharge-summary questions, full context improved accuracy for the stronger readers. The smallest reader did not show a reliable gain. On the fictional records, the longest retrieved context did not improve on a shorter useful context. A simple quality penalty on BM25 did not raise accuracy.

The study asks three questions.

RQ1. How does the amount of clinical context affect answer accuracy, inference time, and memory use across different clinical question-answering settings? A longer prompt changes relevance, position, and cost at the same time, and prior benchmarks do not establish that a retrieved-note result transfers to a question-linked summary.

RQ2. How does model capacity affect the ability to benefit from additional clinical context? A stronger reader may use a passage that a smaller reader ignores, and it also costs more per token. Long-context studies rarely repeat one clinical contrast across local scales.

RQ3. Which observable task characteristics, such as question level, note count, and record length, are associated with a larger benefit from additional context? In clinical notes these characteristics are entangled, so an association is not a cause.

The study contributes a controlled comparison of context amount, accuracy, latency, and memory across three local model scales; a development and held-out confirmation result for question-linked discharge summaries; and evidence that this benefit does not appear in the same way for BM25-selected fictional records, for the smallest reader, or for one quality-aware reranker.

## 2. Related work

The review follows those questions: when additional context helps or hurts; how clinical benchmarks build context; whether retrieval or compression can shorten it; and whether model scale changes its value under a local time and memory budget.

Long-context work shows that position, irrelevant text, and length itself can lower accuracy before a model's technical maximum, and that advertised windows often fail harder tasks. Those studies do not measure the pattern on clinical notes across local scales with peak memory. Clinical question answering is also not abstract question answering. LongHealth retrieves from fictional records. EHRNoteQA asks about the discharge summary the question was written against. MedAlign reports an 8.3% GPT-4 drop from 32k to 2k tokens for one hosted model and clinician instructions. Retrieval and compression can shorten a prompt, but a longer retrieved context is not automatically better, and one failed penalty does not close that research area. The Llama 3 family includes the 8B reader. The 1B and 3B readers are later Llama 3.2 instruct models in the same local 4-bit stack. The results do not support the claim that context substitutes for model scale.

## 3. Study design and methods

The framework is context construction, context amount, model capacity, and then accuracy, latency, and peak memory (Figure 1, Table 1). LongHealth and EHRNoteQA are two evaluation settings inside that framework. They are analyzed separately because the intervention is different.

LongHealth context was a nested BM25 prefix of same-patient fictional notes, at 0, 512, 1,024, 2,048, 4,096, 8,192, and the longest available context. That longest context was not 16,384 unique document tokens. The reported curve uses 160 questions from 16 patients and is exploratory. EHRNoteQA context was the linked discharge summaries in chronological order. The prespecified contrast was 2,048 tokens against the full stream. Development used 192 patients. Confirmation means the 770 other patients held out from protocol development. The primary contrast uses the 547 items whose full stream exceeds 2,048 tokens.

The readers were Llama 3.2 1B Instruct, Llama 3.2 3B Instruct, and Llama 3.1 8B Instruct, run locally in MLX, the Apple-silicon framework used for these quantized models, with 4-bit weights. Decoding was greedy at temperature 0: the model selected the highest-probability token at each step and did not sample, so the same input produces the same continuation. A generation without a choice letter is unsuccessful, not a missing value. There is no 8B LongHealth curve.

Uncertainty is a paired bootstrap percentile interval for the difference between two context conditions, not a standard deviation of one accuracy. Holm correction controls the family-wise error rate across the 3B and 8B confirmation comparisons at 0.05. A common benefit requires both effects to be at least +5 percentage points and both corrected intervals to lie above zero. The 1B interval is secondary and uncorrected.

## 4. Results

### 4.1 Context amount and computational cost

Additional context was not uniformly worth its cost.

On the exploratory LongHealth evaluation, retrieved context raised 3B accuracy well above the no-document condition, and the longest context did not improve on 2,048 tokens (Figure 2). Accuracy was 5.0% with no documents (8/160), 63.125% at 512 tokens (101/160), 68.75% at 1,024, and 70.625% at 2,048, at 4,096, and at the longest context (113/160). The 8,192-token point was 67.5% (108/160). The mean length of the longest context was 11,346.6 document tokens. Mean time on a separate 80-call subset rose from 2.0 seconds to 9.8, 41.4, and 61.0 seconds. Peak memory rose from 2.0 GB to 3.4 GB. No budget met the prespecified plateau or 16K-equivalence rule, and the harm rule was not met.

On EHRNoteQA, mean time across all 770 held-out items rose from 3.2 to 4.5 seconds for the 1B model, from 10.6 to 15.1 seconds for the 3B model, and from 26.4 to 37.7 seconds for the 8B model (Figure 3). Mean peak memory on the long full-context calls was about 1.5 GB, 2.8 GB, and 5.6 GB.

### 4.2 Model capacity

Model capacity changed whether the extra discharge text helped.

On the EHRNoteQA held-out confirmation set, full context minus the 2,048-token prefix was +11.3 percentage points for the 3B model (Holm interval +6.9 to +15.9) and +9.1 points for the 8B model (Holm interval +5.5 to +12.8) (Figure 4, Table 2). The 1B difference was +0.4 points, with interval −3.7 to +4.6. The 8B gain was not larger than the 3B gain. Extra context did not substitute for model scale. The 1B development increase of +11.1 points did not hold in confirmation.

### 4.3 Task and record characteristics

The benefit was concentrated in Level 2 questions.

Level 1 accuracy changed little, whereas Level 2 accounted for most of the improvement for the 3B and 8B models (Figure 5). The 1B Level 2 change was slightly negative. The level labels track longer records, and note count moves with length. The association is not a cause. Exact counts are in the appendix.

### 4.4 Retrieval and mechanism tests

The tested quality-aware reranker did not improve accuracy. On 200 LongHealth items, the penalized ranking minus BM25 at 8,192 tokens was −0.5 percentage points (interval −3 to +2). This provides no evidence that the tested selector improved accuracy.

A review of 50 evidence spans failed as a feasibility check. A matched-control repair produced 66 reliable Tier A pairs against a minimum of 250. No PubMedQA inference was performed. The PubMedQA confirmation split has not been opened. A 60-item fictional benchmark found a contradiction drop of 20 points for the 3B model and 48.3 points for the 8B model. Those items are not clinical notes. A post-hoc level rule saved 1.9% of document tokens and is not a validated selector.

## 5. Discussion

One interpretation is that the remainder of a linked discharge summary still contained the answer, whereas a longer BM25 prefix did not. The cause of the cross-setting difference is not established. The smallest reader did not reliably benefit, and the 8B gain did not exceed the 3B gain, so model size alone does not determine the gain and context does not replace scale. Level 2 is an association with longer records, not an isolated cause. The failed penalty shows that a simple score can remove useful text as well as noise. An automatic length policy remains untested.

## 6. Limitations

The study uses three related local 4-bit Llama instruct models, multiple-choice scoring, and no clinician review of the answers. There is no 8B LongHealth curve. The LongHealth curve is exploratory. Level, note count, and length were not separated. The confirmation result is not clinical validation.

## 7. Conclusion

Full question-linked discharge context improved held-out accuracy for the stronger local readers. The same pattern did not appear for the smallest reader, and the longest BM25-selected LongHealth context did not outperform a shorter useful context.

The amount of clinical context should be chosen with the task structure and the model capacity in mind. More context was neither universally helpful nor universally harmful in these experiments.

Reliable automatic context selection remains open. A policy would need to be specified before the answers are known and checked on patients that did not shape the rule.

## References

Adams et al. LongHealth. Journal of Healthcare Informatics Research, 2025. https://doi.org/10.1007/s41666-025-00204-w

Bai et al. LongBench. ACL, 2024, pages 3119–3137. https://doi.org/10.18653/v1/2024.acl-long.172

Fleming et al. MedAlign. Proceedings of the AAAI Conference on Artificial Intelligence, 2024, 38(20):22021–22030. https://doi.org/10.1609/aaai.v38i20.30205

Hsieh et al. RULER. COLM, 2024. https://arxiv.org/abs/2404.06654

Jiang et al. LLMLingua. EMNLP, 2023, pages 13358–13376. https://doi.org/10.18653/v1/2023.emnlp-main.825

Jiang et al. LongLLMLingua. ACL, 2024, pages 1658–1677. https://doi.org/10.18653/v1/2024.acl-long.91

Jin et al. PubMedQA. EMNLP-IJCNLP, 2019, pages 2567–2577. https://doi.org/10.18653/v1/D19-1259

Johnson et al. MIMIC-IV. Scientific Data, 2023. https://doi.org/10.1038/s41597-022-01899-x

Karpukhin et al. Dense Passage Retrieval. EMNLP, 2020, pages 6769–6781. https://doi.org/10.18653/v1/2020.emnlp-main.550

Kweon et al. EHRNoteQA. Advances in Neural Information Processing Systems 37, Datasets and Benchmarks Track, 2024, pages 124575–124611. Dataset: https://doi.org/10.13026/acga-ht95

Levy, Jacoby, and Goldberg. Same Task, More Tokens. ACL, 2024, pages 15339–15353. https://doi.org/10.18653/v1/2024.acl-long.818

Lewis et al. Retrieval-Augmented Generation. NeurIPS, 2020. https://proceedings.neurips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html

Li, Yikuan, et al. Clinical-Longformer and Clinical-BigBird. arXiv:2201.11838. https://arxiv.org/abs/2201.11838

Li, Yucheng, et al. Selective Context. EMNLP, 2023, pages 6342–6353. https://doi.org/10.18653/v1/2023.emnlp-main.391

Liu et al. Lost in the Middle. TACL, 2024, 12:157–173. https://doi.org/10.1162/tacl_a_00638

Llama Team, AI at Meta. The Llama 3 Herd of Models. arXiv:2407.21783. https://arxiv.org/abs/2407.21783

Pampari et al. emrQA. EMNLP, 2018, pages 2357–2368. https://doi.org/10.18653/v1/D18-1258

Robertson and Zaragoza. BM25 and Beyond. Foundations and Trends in Information Retrieval, 2009, 3(4):333–389. https://doi.org/10.1561/1500000019

Shi et al. Distracted by Irrelevant Context. ICML, 2023, PMLR 202:31210–31227. https://proceedings.mlr.press/v202/shi23a.html

Xu, Fangyuan, Shi, and Choi. RECOMP. ICLR, 2024. https://arxiv.org/abs/2310.04408

Xu, Peng, et al. Retrieval Meets Long Context Large Language Models. ICLR, 2024. https://arxiv.org/abs/2310.03025

## Appendix A. Reproducibility

Model revisions: Llama 3.2 1B Instruct `9213176726f574b556790deb65791e0c5aa438b6`; Llama 3.2 3B Instruct `0cb88a4f764b7a12671c53f0838cd831a0843b95`; Llama 3.1 8B Instruct `0e9e39f249a16976918f6564b8830bc894c89659`. MLX 0.32.2 and MLX-LM 0.31.3. Paired bootstrap: 10,000 replicates, seed 20261016. The prompt text is recorded in the reproducibility note. The repository in the abstract must be made public before submission.

On all 770 held-out items, 3B accuracy was 533/770 at 2,048 tokens and 595/770 on the full record. The 8B counts were 580/770 and 630/770. The 1B counts were 332/770 and 334/770. Level 1, on 424 items, moved from 195 to 198 for 1B, from 336 to 342 for 3B, and from 361 to 364 for 8B. Level 2, on 346 items, moved from 137 to 136 for 1B, from 197 to 253 for 3B, and from 219 to 266 for 8B.

The 40-question LongHealth development subset had accuracies of 2.5%, 72.5%, 75.0%, 80.0%, 82.5%, 77.5%, and 80.0%. In the fictional benchmark, staleness reduced 3B accuracy by 80 percentage points and 8B accuracy by 35 points on 20 temporal items. The post-hoc level rule scored 589/770 for 3B and 627/770 for 8B, against 595 and 630 for always-full context. Mean document tokens were 2,919 versus 2,975.
