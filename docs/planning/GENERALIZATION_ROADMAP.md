# Generalization roadmap

**Date:** 2026-09-30. This is a plan. It does not authorize a download, a model load, or inference.

**Status note, 2026-10-18.** EHRNoteQA Stage E2 is closed. Full context beat 2,048 tokens for the 3B and 8B models on the confirmation set, and the frozen rule is a common benefit. The saved LongHealth 3B point difference remains zero, so that pattern did not appear in both datasets. A later synthesis used only saved results. PubMedQA remains a closed long-context feasibility failure. No further experiment is authorized. The next focus is the manuscript.

There is no number of datasets that proves a method. The sentences below say what would support a claim under the conditions that were tested.

## Scale

**Minimum credible design, and the one recommended.** Three local Llama sizes. LongHealth stays the development record. One new clinical-note dataset, EHRNoteQA. One public transfer dataset, PubMedQA’s 1,000 expert items. Subgroups are the official Level and note-count fields, defined before any accuracy is computed. This is the smallest design that answers the request for more than one model and more than one dataset and still fits a 16 GB Mac, one model at a time.

**Strong design.** Three models, three datasets, at least two of them real clinical notes, official splits, mechanism and method ablations, and accuracy plus latency and memory. This project does not yet have a second clinical-note dataset that keeps the multiple-choice endpoint. MedAlign, emrQA, and RadQA were reviewed and do not supply that endpoint. The strong design waits until a second clinical source is actually available.

**Publication-scale design.** At least three models, at least three datasets, more than one official split or subject group, a final population that was not used to choose the method, ablations, efficiency, failure analysis, and a reproducible implementation. HALO’s own paper is one dataset plus 21 subject groups. That is a useful subject analysis. It is not this publication-scale bar.

The three Llama sizes are enough for a size comparison. They are one model family. They are not a substitute for the cross-family comparison HALO ran with ChatGPT, Llama, and Mistral. A second family is out of scope until the clinical protocol exists and the Mac can hold it. No new model is downloaded in this audit.

## Roles

| Dataset | Role |
|---|---|
| LongHealth | Development and exploratory clinical evidence. Already fully used. |
| Synthetic benchmark | Closed mechanism evidence. Not clinical. |
| EHRNoteQA | Primary independent clinical-note evaluation, after credentialing and a metadata gate. |
| PubMedQA expert set | Reviewed secondary dataset. Literature QA, not notes. The controlled contradiction path is closed and is not a completed model evaluation. |
| MedMCQA | Optional later transfer set. Use a public validation subject group only. Do not use the hidden test. |

## What is tested

The first clinical study tests whether the full discharge-summary pack and a shorter nested prefix change accuracy, and whether that change differs for the 1B, 3B, and 8B models. It also records latency, peak memory, and token counts.

It does not test contradiction or staleness until those phenomena are labeled. No reviewed dataset has those labels. Building a selector is not part of this study. The failed reranker stays closed.

## Subgroups, frozen before outcomes

On EHRNoteQA, the only confirmatory subgroups are fields the dataset already defines:

- Level 1 (529 questions) versus Level 2 (433).
- One note versus two or three notes. The smallest of these published cells is 144 questions.

Topic slices are descriptive only. Vitals and instruction are each about 3% of 962 questions, near 30 items. That is too small for a confirmatory claim.

On PubMedQA, use the official split produced by the authors’ script. Do not cut a new group after seeing scores.

A contradiction-present group cannot be declared until a labeling protocol defines it and is applied without looking at model accuracy. That protocol is not authorized here.

## Statistics

Freeze the primary comparison before any EHRNoteQA question is scored. The intended primary comparison is full pack versus one shorter nested prefix, paired by patient, for each model, with the 8B model as the prespecified clinical reader and the 1B and 3B models as the size axis.

Separate a development sample from a confirmation sample by patient identifier, using a seed frozen before accuracy. A 200-patient development sample and the remaining patients as confirmation is the planning choice. The draw happens after the metadata gate and before any model call. It uses identifiers only.

Because each patient has one question, a patient cluster and an item are the same. If a later join creates more than one question per patient, switch to a patient-clustered interval.

Report a paired interval, a model-by-condition interaction, and a dataset-by-condition interaction between EHRNoteQA and the PubMedQA transfer set. Correct for the prespecified family. Count an invalid parse as incorrect and report how many occurred. Record accuracy, latency, peak memory, and tokens.

Effectiveness, if the word is used, means the prespecified comparison meets its frozen margin on the confirmation patients. Rejection means the confirmation interval for that comparison covers zero, or the direction disagrees across the 3B and 8B models. The 1B model’s low accuracy is reported and is not called robustness. This plan does not say the result proves effectiveness.

## Calls, time, memory, and disk

Budgets are not frozen. The PhysioNet page conflicts between 3,000/7,000 and 4,000/8,000 tokens. The metadata gate measures the length distribution before any budget is chosen.

Planning arithmetic, if the later protocol keeps two arms: 200 development patients times 3 models times 2 arms is 1,200 calls. The other 762 patients times 3 models times 2 arms is 4,572 calls. PubMedQA’s 1,000 expert items times 3 models times 2 arms is 6,000 calls. That is about 11,800 calls before repeats. Add a separate timing subset. Do not reuse accuracy calls for timing.

On this Mac, an 8B call at 8,192 tokens took about 80 seconds in the synthetic timing pass, and the peak was 5.7 GB. If EHRNoteQA packs are that long, the 8B confirmation arm is on the order of 15 to 35 hours by itself. The full two-dataset plan is then several days of unattended local runtime, one model at a time. Shorter notes would make it faster. That is why the length measurement comes first.

Weights already on disk are enough for the three Llamas. MIMIC-IV-Note is a separate restricted download. Its size is checked on the credentialed files page. Stop if free disk would fall below 5 GB. Do not send notes to a cloud model.

## Access blockers

EHRNoteQA cannot be opened until Nirman, personally, is a credentialed PhysioNet user, has CITI “Data or Specimens Only Research” accepted, and has signed the 1.5.0 agreement for EHRNoteQA v1.0.1 and for MIMIC-IV-Note v2.2. The question file does not contain the note text. The notes live in MIMIC-IV-Note. Sharing a colleague’s copy is not permitted.

PubMedQA’s expert file is public under MIT. It is still not downloaded in this audit, because this task forbids a new dataset download.

## Next executable task

Nirman completes PhysioNet credentialing, the CITI course, and the two data-use agreements named above.

After that access exists, the next research task is the metadata gate in `docs/planning/EHRNOTEQA_POST_ACCESS_METADATA_GATE.md`. That gate counts fields and token lengths. It does not run a model. This audit does not start it.

No selector is built. The reranker is not retuned. LongHealth Tasks 2 and 3 stay closed. The synthetic benchmark stays closed. The PubMedQA contradiction path stays closed.
