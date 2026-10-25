# Scripts

Entry points for this package. The repository overview is in the [root README](../README.md).

## Safe to run without restricted data

These commands read sanitized JSON or the local environment. They do not call a model and do not read LongHealth, EHRNoteQA, or MIMIC-IV-Note.

From the repository root:

```bash
python scripts/build_paper_figures.py
python scripts/build_manuscript_figures.py
```

`build_paper_figures.py` writes `paper_fig2_longhealth` through `paper_fig5_tradeoff` as PDF, SVG, and grayscale PNG files in `docs/manuscript/figures/`. `paper_fig1_design` is produced by `make figure FIGURE=figure1` and is left unchanged.

`build_manuscript_figures.py` writes `fig1` through `fig9` in that same figures directory, plus:

- `docs/manuscript/tables/stage_c_accuracy.md`
- `docs/manuscript/tables/quality_aware.md`
- `docs/manuscript/number_manifest.json`

The tests are run with `pytest` from the repository root, not from this directory.

## Study entry points

The other scripts in this directory are the recorded paths for completed studies. Running them requires local model weights, a restricted dataset, or both. Those inputs are not included. Do not point a script at credentialed text, and do not send that text to an external service.

`validate_environment.py` prints a local JSON check. With the current `.env.example`, which lists both `GROQ_API_KEY` and `HF_TOKEN`, that script exits with status 1. It is not part of the test suite.
