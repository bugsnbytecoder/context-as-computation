# Context as Computation

Python package, tests, and study records for [When Does More Clinical Context Help?](../README.md).

Authors: Nirman Khadka and Yunhe Feng, Responsible AI Lab, University of North Texas. The project overview, findings, citation, and data-access statement are in the repository [README](../README.md).

## Contents

| Path | Role |
|---|---|
| `cac/` | Importable package |
| `configs/` | Experiment configuration, including `configs/longhealth.json` |
| `tests/` | Synthetic pytest suite |
| `scripts/` | Figure builders and study entry points. See [scripts/README.md](scripts/README.md). |
| `data/manifests/` | Split identifiers without note text. See [data/README.md](data/README.md). |
| `docs/protocols/` | Study protocols |
| `docs/manuscript/` | Paper, figures, tables, and [reproducibility note](docs/manuscript/REPRODUCIBILITY.md) |
| `docs/planning/` | Sanitized JSON aggregates used by tests and figure scripts |
| `artifacts/runs/` | Completed run records. Item-level predictions are not included. |
| `experiments/` | Earlier local pilot workspaces. See [experiments/context_baseline_pilot_1/README.md](experiments/context_baseline_pilot_1/README.md). |

## Commands

From this directory, with Python 3.11 or newer:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pip install matplotlib numpy pillow
pytest
python scripts/build_paper_figures.py
```

`pytest` does not read LongHealth, EHRNoteQA, or MIMIC-IV-Note. Figure outputs are written to `docs/manuscript/figures/`.

Compile the manuscript from `docs/manuscript/`:

```bash
tectonic manuscript.tex
```

The PDF is written to `docs/manuscript/manuscript.pdf`.

Restricted dataset text is not in this package. Obtain it independently. Do not commit it, and do not send it to an external service.
