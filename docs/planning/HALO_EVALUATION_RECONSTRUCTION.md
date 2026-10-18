# HALO evaluation reconstruction

**Source read:** arXiv HTML for 2409.10011, accessed 2026-09-30.  
**DOI named by the task:** https://doi.org/10.1145/3721201.3721385. The ACM copy was not downloaded.  
**Code link named in the paper:** https://github.com/ResponsibleAILab/HALO.

This note reconstructs the published evaluation. The 21 medical subjects stay groups inside one dataset.

## Method

HALO expands one question into several queries, retrieves PubMed and Wikipedia text, ranks that text with a multi-query maximum-marginal-relevance score using Instructor-XL embeddings, and then answers with few-shot and chain-of-thought prompting. The answer model is not fine-tuned. Multiquery generation in the paper’s example uses ChatGPT-3.5 through LangChain.

The retrieved context is open medical literature. It is not a patient chart.

## Models

HALO directly wraps three answer models:

| Model | DEV accuracy without HALO | DEV with HALO | TEST without HALO | TEST with HALO |
|---|---:|---:|---:|---:|
| ChatGPT-3.5-16K | 0.56 | 0.70 | 0.44 | 0.65 |
| Llama-3.1 8B | 0.44 | 0.66 | 0.38 | 0.60 |
| Mistral 7B | 0.37 | 0.58 | 0.28 | 0.55 |

The abstract’s “44% to 65%” and “56% to 70%” match the Llama TEST change and the ChatGPT DEV change. They are not one pooled number.

Table 1 also reports six other systems: BERT Base, BioBERT, SciBERT, PubMedBERT, Codex 5-shot CoT, and MQ-SequenceBERT. The same paragraph cites earlier MedMCQA and Codex papers for those systems. This reconstruction counts them as reported baselines, not as models HALO itself wrapped.

## Dataset, splits, and subjects

One dataset: MedMCQA (Pal, Umapathi, and Sankarasubbu, 2022). The paper describes more than 194,000 exam questions, about 2,400 topics, and 21 medical subjects.

HALO says the questions are divided about 53% DEV and 47% TEST, with subjects spread across both. It does not state how many questions were actually scored. It does not report a confidence interval or a hypothesis test.

Those percentages do not match the official MedMCQA split. The MedMCQA GitHub README, opened 2026-09-30, gives Train 182,822, Valid 6,150, and Test 4,183. Its prose says the development questions are NEET PG items and the test questions are AIIMS PG items, and that test labels are not public. HALO’s 53/47 split is therefore not the official train, validation, or test split. This audit does not guess which official file HALO scored.

The 21 subjects are groups inside MedMCQA. Figure 4 compares the three HALO answer models across those subjects. The README bullet list names 20 subjects and does not explain the missing name. This audit keeps the paper’s count of 21 and treats that count as subject groups.

## Neurological case study

Questions were filtered from MedMCQA with the keywords aphasia, dementia, and mild cognitive impairment, from subjects the paper names as Medicine, Psychiatry, General, and Preventive Medicine. Table 2 reports accuracy only:

| Model | Without HALO | With HALO |
|---|---:|---:|
| ChatGPT-3.5-16K | 0.49 | 0.65 |
| Llama-3.1 8B | 0.40 | 0.58 |
| Mistral 7B | 0.34 | 0.48 |

The number of questions in that case study is not stated. The paper calls the with-versus-without comparison an ablation. It does not report a table that removes multiquery, MMR, or chain-of-thought one at a time.

## Metric and generalization claim

The metric is multiple-choice accuracy. Chat history was cleared between questions. The generalization sentence in the paper is that experiments on 194,000 questions across 21 subjects, on one commercial model and two open models, show that HALO adapts. The evidence offered for that sentence is the DEV and TEST table, the 21-subject figure, and the neurological subset. All of that evidence is still MedMCQA.

## Limitations visible from the paper

The arXiv HTML has no limitations section. The design itself limits the claim:

- One exam dataset, not patient notes.
- The scored sample size is unstated, so the 194,000 figure cannot be read as the number of HALO calls.
- DEV and TEST, as described, are not the official MedMCQA splits.
- No interval and no significance test.
- No component ablation.
- The neurological subset has no reported size.
- Retrieval is PubMed and Wikipedia, not an electronic health record.
- A commercial API is part of the pipeline.

## What this project should copy

Copy the evaluation shape: more than one model, more than one dataset or a real held-out split, and subject or task groups that are defined before the outcome. Do not copy the sentence that 21 subjects are enough to show broad clinical generalization. Do not copy HALO’s method into this project. HALO is a literature-retrieval and prompting pipeline. It is not a test of contradictory or stale notes.
