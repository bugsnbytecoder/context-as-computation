# EHRNoteQA metadata-gate readiness

**Status:** real inspection completed on 2026-10-15 and then closed. Decision: pass. Budgets are not frozen.  
**Date:** 2026-10-02 readiness, executed 2026-10-15.  
**Starting point:** generalization audit commit `f0b9060`.

This protocol implements the checks in `docs/planning/EHRNOTEQA_POST_ACCESS_METADATA_GATE.md`. It does not open EHRNoteQA or MIMIC-IV-Note.

## Linkage the gate expects

The public PhysioNet v1.0.1 description, already recorded on 2026-09-30, says each question row has a level, a note count, a patient key, five choices, and a letter answer. The note text is not in that file. It lives in MIMIC-IV-Note v2.2 and joins on the patient key. The synthetic fixtures use the same field roles with invented yard-registry text.

## How to run the synthetic check

From `Context_as_Computation`:

`python scripts/ehrnoteqa_metadata_gate.py --synthetic`

The committed configuration keeps credentialed access, metadata inspection, note linkage, and local-only real processing false. Synthetic fixture execution is the only enabled path. The script refuses a path outside the fixture directory.

## What the report may contain

Aggregate counts, length distributions, file hashes, tokenizer hashes, and software versions. It must not contain question text, note text, choices, answers, or patient identifiers. Context budgets stay unfrozen. Candidate lengths of 1K, 2K, 4K, 8K, and 16K are descriptive only.

## After PhysioNet approval

A separate configuration must set all four real-data flags true and must name local paths. That configuration is not created here. The first authorized run is still the metadata gate, not inference.
