# EHRNoteQA post-access metadata gate

**Status:** real metadata gate passed on 2026-10-15. Budgets remain unfrozen. No inference.  
**Date:** 2026-10-02 readiness, executed 2026-10-15. Implementation: `docs/protocols/EHRNOTEQA_METADATA_GATE_READINESS_v1.md`. Report: `docs/planning/EHRNOTEQA_METADATA_GATE_REPORT.md`.

This gate runs only after Nirman has access and a separate authorization allows local metadata inspection. It runs before any question text or clinical note is read by a model, and before any question text is copied into the repository.

The gate may count fields and token lengths. It may not print questions, choices, answers, or note text into logs, commits, or chat.

## Checks

1. Count records and unique patient identifiers. The published claim is 962 and 962. A mismatch stops the protocol.
2. Record whether a train, development, or test split file exists. The version 1.0.1 page does not document one.
3. Tokenize each discharge-summary pack with the tokenizer frozen for the study. Store only the distribution: minimum, quartiles, maximum, and the share of packs reaching 1024, 2048, 4096, and 8192 tokens.
4. Decide whether truncation or retrieval is meaningful. If almost all packs are shorter than 2048 tokens, an 8192-token arm is not meaningful and must not be frozen.
5. Confirm the answer field is a single letter in {A, B, C, D, E} and that each item has five choices. Do not export the choice strings.
6. Confirm whether any evidence-span or supporting-sentence field exists. The published schema does not list one. If it is absent, evidence recall stays blocked.
7. Confirm one question per patient, or record the actual cluster size.
8. Count missing fields. Any item with a missing gold letter is excluded before models run.
9. Count duplicate questions by a hash of the question field. Do not store the question text. Near-duplicate detection that requires storing text waits for a privacy review.
10. Overlap with LongHealth is not expected, because one set is fictional and the other is MIMIC-IV. Record the source datasets named in the file. Do not claim zero overlap of medical facts.
11. Same-context compatibility means the identical token budget and the identical document string are scored for every model. A different tokenizer requires rebuilding the budget and labeling the packs as matched by token count, not by identical token IDs.
12. State which claims the file can support: explanation of length, model comparison, dataset comparison, or only some of these. Staleness and contradiction stay blocked if dates and conflicting statements are not labeled.

## Budget choice after the distribution is known

Do not look at model accuracy before choosing the budgets.

- Prefer dataset-specific budgets at prespecified quantiles, such as the 25th and 75th percentile of pack length, if a shared 1024/4096/8192 grid is not supported.
- Use a shared grid only for budgets that at least a prespecified share of packs can fill. That share must be written down before the histogram is inspected. This draft does not set the share, because setting it after seeing the histogram would be circular. The authorization that opens the files must set the share first.
- A short-versus-long contrast inside the dataset is the fallback if quantiles collapse because most packs have nearly the same length.

8192 tokens is not a required EHRNoteQA budget.

## Stop

If the gold letter is missing, the patient key is missing, or the notes cannot be joined without a second dataset that is not licensed, stop. Do not impute labels.
