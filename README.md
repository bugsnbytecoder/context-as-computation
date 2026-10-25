# When Does More Clinical Context Help?

Task- and model-dependent effects in local language models.

**Nirman Khadka and Yunhe Feng**  
Responsible AI Lab, University of North Texas

This directory is the research package. The repository overview, citation, and data-access statement are in the parent `README.md`.

## Research questions

1. How does the amount of clinical context affect answer accuracy, inference time, and memory use across different clinical question-answering settings?
2. How does model capacity affect the ability to benefit from additional clinical context?
3. Which observable task characteristics, such as question level, note count, and record length, are associated with a larger benefit from additional context?

## What was evaluated

LongHealth development evaluation used 40 fictional items. The LongHealth expanded evaluation used 160 items from 16 other patients and BM25-selected nested prefixes. EHRNoteQA development used 192 patients. The EHRNoteQA held-out evaluation used 770 other patients and compared a 2,048-token prefix with the full linked discharge summary.

Readers for the reported comparisons were Llama 3.2 1B Instruct (`9213176726f574b556790deb65791e0c5aa438b6`), Llama 3.2 3B Instruct (`0cb88a4f764b7a12671c53f0838cd831a0843b95`), and Llama 3.1 8B Instruct (`0e9e39f249a16976918f6564b8830bc894c89659`), run locally in MLX 4-bit with greedy decoding.

Full linked discharge context improved held-out accuracy by 11.3 percentage points for the 3B model and by 9.1 points for the 8B model. The 1B model did not show a reliable gain. The longest LongHealth context did not improve on a shorter useful context.

Initial qualitative labels were generated using an automated model-assisted workflow under the predefined codebook and subsequently reviewed. That review covered the 44 performance-drop cards. The 50-card evidence-sufficiency labels were accepted at the workflow level and were not reviewed card by card. Neither set was clinician validated. Provenance: `docs/protocols/PERFORMANCE_DROP_AI_ANNOTATION_MODEL_GOVERNANCE.md`.

LongHealth text, EHRNoteQA questions, and MIMIC-IV-Note text are not in this package. Obtain them independently. Do not download or upload credentialed text with these scripts.

## Layout

```text
cac/                  Python package
configs/              experiment and resource configs
tests/                pytest and synthetic fixtures
scripts/              closed runners and the public figure builder
experiments/          original local execution workspaces
artifacts/runs/       completed run records, without item-level predictions
docs/protocols/       frozen protocols
docs/results/         result index
docs/planning/        sanitized aggregates
docs/manuscript/      paper, figures, tables, reproducibility
```

## Setup and tests

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pip install matplotlib numpy pillow
pytest
python scripts/build_paper_figures.py
```

Manuscript compilation, from `docs/manuscript/`:

```bash
pdflatex manuscript
bibtex manuscript
pdflatex manuscript
pdflatex manuscript
```

Revisions, seeds, and protocol hashes: `docs/manuscript/REPRODUCIBILITY.md`.

Completed run records are immutable. Scientific execution flags in `configs/` stay closed. `pytest` must not be aimed at a local benchmark file.

## Citation and contact

Parent `CITATION.cff`. Responsible AI Lab, University of North Texas. License: `LICENSE`.
