# Dataset compatibility matrix

**Access date for pages opened in this audit:** 2026-09-30.  
MedAlign, emrQA, and RadQA were checked on 2026-09-27 from their official pages and are not re-downloaded here. No agreement was signed.

Tiers stay separate. Tier 1 is a direct clinical-note test. Tier 2 is medical exam or literature QA. Tier 3 is the finished synthetic benchmark.

None of the reviewed datasets labels contradictory statements or stale facts. A clinical test of those two mechanisms needs a new labeling step after access. It cannot be read off the published answer key.

## EHRNoteQA — Tier 1, primary candidate

- **Source.** PhysioNet v1.0.1, DOI 10.13026/acga-ht95, opened 2026-09-30. Paper arXiv 2402.16040. GitHub `ji-youn-kim/EHRNoteQA`. Derived from MIMIC-IV-Note v2.2, DOI 10.13026/1n74-ne17.
- **License and access.** PhysioNet Credentialed Health Data License 1.5.0 and Data Use Agreement 1.5.0. Required training: CITI “Data or Specimens Only Research.” Credentialing, then the agreement, for both EHRNoteQA and MIMIC-IV-Note. Files were not downloaded.
- **Size.** 962 questions, 962 patients, 1,659 discharge summaries. Level 1: 529 questions (264 with one note, 265 with two). Level 2: 433 questions (145 with one, 144 with two, 144 with three).
- **Splits.** The v1.0.1 page does not list a train, development, or test file.
- **Task.** Five-choice letter, and the paper also describes an open-ended form. Topics are author-assigned and overlap, so they are not a partition.
- **Context.** Real discharge summaries. The methods text says Level 1 is up to 3,000 tokens and Level 2 is 3,000 to 7,000 tokens. A later sentence on the same page says Level 1 (4k tokens) and Level 2 (8k tokens). Those labels conflict, so a budget cannot be frozen until the notes are measured.
- **Time and evidence.** `num_notes` is 1, 2, or 3. Note dates are not a field in the published question file. They would have to come from MIMIC-IV-Note after access. No evidence-span field is listed.
- **Patients.** One question per patient, so a patient cluster is one item. The patient key joins to MIMIC-IV.
- **Models.** Local 1B, 3B, and 8B inference is compatible only after the agreement. The agreement does not allow the notes to be sent to a cloud model.
- **Fit.** Suitable for a clinical-note accuracy and context-amount study. Not suitable, as published, for a labeled contradiction test or a labeled staleness test.

## MedMCQA — Tier 2, optional transfer

- **Source.** Pal, Umapathi, and Sankarasubbu, PMLR 174, 2022. GitHub README opened 2026-09-30. License badge: MIT. Data link is a Google Drive file. Exam questions, not patient records.
- **Size and splits.** More than 194,000 questions and 21 subjects in the paper. README table: train 182,822, valid 6,150, test 4,183. Test labels are not public. The README bullet list names 20 subjects.
- **Task.** Mostly four-option exam questions. Average question length in the paper is about 13 tokens. Context is medical knowledge, not a chart.
- **Fit.** A transfer check for medical multiple choice. It does not test note selection, contradiction, or staleness. The hidden test must not be used as a development set.

## PubMedQA — Tier 2, recommended transfer set

- **Source.** Jin et al., EMNLP 2019. Homepage and GitHub opened 2026-09-30. GitHub license: MIT.
- **Size.** 1,000 expert-labeled items, plus 61,200 unlabeled and 211,300 artificial items. This project would use only the expert-labeled set. The split script is in the repository. This audit did not open the data file, so the exact train, development, and test counts inside those 1,000 items are not restated here.
- **Task.** Yes, no, or maybe, from a PubMed abstract with the conclusion removed. The conclusion is the long answer. There is no patient and no longitudinal note.
- **Fit.** A small, local, public check of whether supplied scientific context changes accuracy. It is not clinical-note generalization and it has no contradiction or staleness labels.

## MedQA — Tier 2, not recommended for the next study

- **Source.** Jin et al., arXiv 2009.13081. English USMLE subset: 10,178 train, 1,272 development, 1,273 test, four options. The paper says options were shuffled and one wrong option was removed under a fair-use rationale. A software license was not stated on the pages opened.
- **Context.** Exam questions plus textbook retrieval in the original OpenQA setup. Question length averages about 117 words. Not a patient chart.
- **Fit.** Another medical exam set. It changes the task toward open-book exam QA and does not label contradiction or staleness. PubMedQA is the smaller public transfer set.

## MedAlign — Tier 1 shape, wrong endpoint

- **Checked 2026-09-27.** AAAI 2024, DOI 10.1609/aaai.v38i20.30205. Redivis lists 983 instructions, 275 longitudinal records, and reference responses for 303 instructions. Access needs an institutional email, CITI, and the MedAlign Data Set License 1.0.
- **Fit.** Longitudinal records could someday support a time-ordered study. The score is instruction following, not a gold letter. It is not the accuracy endpoint this project can freeze. Not recommended.

## emrQA — Tier 1 notes, different task

- **Checked 2026-09-27.** arXiv 1809.00732. The project README lists 1,957,835 question-answer pairs and 2,425 i2b2 notes. A patient count was not stated. Access is an n2c2 agreement.
- **Fit.** Extractive template questions. It would replace the multiple-choice endpoint. Evidence text exists because the questions were generated from annotations, but that is not a contradiction or staleness label. Not recommended.

## RadQA — Tier 1 notes, different task and length

- **Checked 2026-09-27.** LREC 2022. PhysioNet DOI 10.13026/ckkp-6y19. 3,074 questions, 1,009 reports, 100 patients. Credentialed License 1.5.0. Physician-marked answer spans.
- **Fit.** Single radiology reports and span overlap. Too short and too different for the context-budget and mechanism questions. Not recommended.

## Synthetic benchmark — Tier 3, already complete

Sixty fictional items. Contradiction and staleness are supported for the 3B and 8B models. This tier is closed. It is not a clinical dataset.

## LongHealth — development evidence, already used

Twenty patients and 400 questions, all scored. It remains the development record for nested BM25. It is not the independent evaluation set.

## PubMedQA PQA-L — measured 2026-10-02, contradiction path closed 2026-10-03

Official MIT-licensed expert set, 1,000 items. Not a clinical-note dataset. Maximum document length on the local Llama tokenizers is 702 tokens, so it cannot host the project’s natural 4K or 8K context-budget study. A controlled contradiction transfer was attempted on the 500-item development split. The generic neutral control was rejected, and the matched-control gate produced 66 Tier A pairs against a frozen minimum of 250. Status: `pubmedqa_matched_control_feasibility_failed_execution_closed`. This is a design failure, not a model evaluation and not evidence that contradiction has no effect. The published 500-item test set stays untouched. PubMedQA may be cited as a reviewed secondary dataset. It is not a completed cross-dataset model evaluation. Details: `docs/planning/PUBMEDQA_CLOSEOUT.md`.
