# Untouched-population compatibility gate

**Date:** 2026-09-27  
**Starting commit:** `88e7d46cb77747859deca29d0746b1affe738fbd`  
**Status:** `stopped_before_protocol_freeze`  
**Scientific execution:** not started  
**Models loaded:** no  
**Commit / push:** no

This note records a metadata-only stop. It does not contain questions, answer choices, gold answers, clinical notes, or patient paths.

## What was inspected

- Official LongHealth runner code: `inspection/LongHealth/task1.py`, `task2.py`, `eval/evaluate_accuracy_task2_3.py`, and `utils.py`.
- `benchmark_v5.json` structure only: patient count, question numbers, field names, choice presence, whether each gold value equals one of the five choice strings, and whether each answer location refers to a same-patient note. No question, choice, note, or gold text was printed or saved.
- Prior project records for question indices 0–9 and 10–19.

## What the unused section is

LongHealth does not contain a second patient population or a second question bank.

The file has 20 patients and 400 multiple-choice questions (20 per patient, numbers 0–19). Every question has five nonempty choices. The stored gold value is the text of one of those choices (400/400), not a bare letter. Every question points at one or more notes from the same patient.

Official Task 1 uses those same-patient notes. This project already scored indices 0–9 on all 20 patients, and indices 10–19 on all 20 patients in the quality-aware BM25 held-out run.

Official Task 2, in `task2.py`, is not a new question set. It walks the same questions again. For each question it draws notes from other patients with `random.sample`, and it alternates two setups: the original gold answer with the supporting notes present, and a sixth choice meaning the question cannot be answered after those supporting notes are removed. Task 2 and Task 3 share that evaluation script. Neither setting was run in this project. Both reuse the questions and patients that were already scored.

## Gate result

Stopped. The requested confirmation cannot be run on a previously untouched set of patients and questions.

| Check | Result |
|---|---|
| Previously unused in this project | Fail. Indices 0–9 and 10–19 were already scored. |
| New patients | Fail. The 20 patient identifiers match the set already used. New patients: 0. |
| Question overlap | Fail. All 400 question numbers overlap a completed evaluation. |
| Objective gold answer | Pass for the stored questions. Not sufficient to continue. |
| Bounded A–E format | Pass for the stored five-choice questions. Official Task 2 adds a sixth choice and an unanswerable condition. |
| Same context packs for both models | Not available on an untouched population. |
| Patient clustering | The 20 known patients can be clustered, but they are not an independent population. |
| Official Task 2 as a substitute | Rejected. It reuses scored questions, samples other patients’ notes at random, and changes the answer rule. |

No protocol was frozen. No predictions were generated. No historical Stage B, Stage C, quality-aware, or RQ3 files were modified.

## What was not done

The model-scale by context-budget interaction was not estimated. A neutral or negative scientific result was not produced, because there is no untouched population left in this benchmark on which to estimate it.
