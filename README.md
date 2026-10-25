# When Does More Clinical Context Help?

Task- and model-dependent effects in local language models.

**Nirman Khadka and Yunhe Feng**  
Responsible AI Lab, University of North Texas

A longer clinical record is not free for a model that runs on one machine. Extra text can supply the answer, or it can add material the model does not use. This repository contains the code, protocols, sanitized results, figures, and manuscript for a comparison of context amount, model scale, and local computational cost.

Repository: [https://github.com/bugsnbytecoder/context-as-computation](https://github.com/bugsnbytecoder/context-as-computation)

## Research questions

1. How does the amount of clinical context affect answer accuracy, inference time, and memory use across different clinical question-answering settings?
2. How does model capacity affect the ability to benefit from additional clinical context?
3. Which observable task characteristics, such as question level, note count, and record length, are associated with a larger benefit from additional context?

## Experimental design

Two question-answering settings were evaluated separately because they construct context differently.

LongHealth uses fictional patient records. Context was a nested BM25 prefix of same-patient notes, from no documents through the longest available prefix. The LongHealth development evaluation used 40 questions from 4 patients. The LongHealth 16-patient evaluation used 160 questions from the other 16 patients. That curve is exploratory: every patient in the benchmark has been scored, so there is no untouched LongHealth confirmation set.

EHRNoteQA uses discharge summaries linked to each question. The prespecified contrast was a 2,048-token prefix against the full linked record. The EHRNoteQA development evaluation used 192 patients. The EHRNoteQA held-out evaluation used the other 770 patients. The primary contrast is limited to items whose full record exceeds 2,048 tokens.

The reported readers were three local Llama instruct models, run one at a time in MLX with 4-bit weights. Decoding was greedy at temperature 0, with a 64-token cap. Outcomes were multiple-choice accuracy, inference time, and peak memory.

A quality penalty on BM25 was also tested on LongHealth items that had already been used. It did not raise accuracy. PubMedQA was used only for a matched-control feasibility check. No PubMedQA inference was run.

## Datasets and access

Restricted and credentialed clinical data are not distributed in this repository. Obtain each dataset independently under its own terms. Do not commit dataset text, and do not send it to an external service.

| Dataset | Use in this study | Access |
|---|---|---|
| LongHealth | Fictional records for the development evaluation and the 16-patient evaluation | Not included. The benchmark text is restricted. The inspected revision is recorded in [inspection/README.md](inspection/README.md). |
| EHRNoteQA and MIMIC-IV-Note | Question-linked discharge summaries for the development and held-out evaluations | Not included. Each user needs PhysioNet credentialing and the applicable data-use agreements. |
| PubMedQA | Public abstracts for a feasibility check only | Not included. The confirmation split was not opened. |

## Models

| Model | Hugging Face repository | Revision |
|---|---|---|
| Llama 3.2 1B Instruct | `meta-llama/Llama-3.2-1B-Instruct` | `9213176726f574b556790deb65791e0c5aa438b6` |
| Llama 3.2 3B Instruct | `meta-llama/Llama-3.2-3B-Instruct` | `0cb88a4f764b7a12671c53f0838cd831a0843b95` |
| Llama 3.1 8B Instruct | `meta-llama/Llama-3.1-8B-Instruct` | `0e9e39f249a16976918f6564b8830bc894c89659` |

Weights are not stored here. Earlier development runs used Qwen2.5-1.5B-Instruct and Qwen2.5-3B-Instruct. Those runs are under [artifacts/runs/](artifacts/runs/) and are not the held-out result. Software versions recorded with the scientific runs were MLX 0.32.2 and MLX-LM 0.31.3.

## Main findings

Full question-linked discharge context improved held-out EHRNoteQA accuracy by 11.3 percentage points for the 3B model and by 9.1 points for the 8B model. The 1B model did not show a reliable gain. On the LongHealth 16-patient evaluation, the longest BM25-selected context did not improve on a shorter useful context. The usefulness of additional context depended on the task and on model capacity.

Initial qualitative labels for a 44-card review of answer changes were generated using an automated model-assisted workflow under the predefined codebook and subsequently reviewed. Those labels are exploratory and were not clinician validated. The provenance note is [docs/protocols/PERFORMANCE_DROP_AI_ANNOTATION_MODEL_GOVERNANCE.md](docs/protocols/PERFORMANCE_DROP_AI_ANNOTATION_MODEL_GOVERNANCE.md).

## Repository structure

```text
cac/                 Python package
configs/             experiment configuration
scripts/             figure builders and study entry points
tests/               synthetic tests
data/manifests/      split identifiers, without note text
docs/protocols/      study protocols
docs/results/        result index and number sources
docs/planning/       sanitized aggregates used by the tests and figures
docs/manuscript/     paper, figures, tables, and reproducibility note
artifacts/runs/      completed run records, without item-level predictions
```

## Setup

Python 3.11 or newer is required. From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pip install matplotlib numpy pillow
```

The package install provides the test dependency. `matplotlib`, `numpy`, and `pillow` are used to rebuild figures. Local model execution also needs MLX and separately licensed weights. Copy `.env.example` to an untracked `.env` only on a machine that is allowed to hold credentials. Do not commit that file.

## Reproduction

The public checks read synthetic fixtures and sanitized JSON. They do not read LongHealth, EHRNoteQA, or MIMIC-IV-Note.

```bash
source .venv/bin/activate
pytest
python scripts/build_paper_figures.py
```

`pytest` is the test command. `make figure FIGURE=figure1` writes `paper_fig1_design`. `scripts/build_paper_figures.py` rewrites the result figures under `docs/manuscript/figures/`:

- `paper_fig2_longhealth.pdf`
- `paper_fig3_effects.pdf`
- `paper_fig4_levels.pdf`
- `paper_fig5_tradeoff.pdf`

and the matching SVG and grayscale PNG files. Sources are listed in [docs/manuscript/preparation/FIGURE_DATA_MANIFEST.md](docs/manuscript/preparation/FIGURE_DATA_MANIFEST.md).

`python scripts/build_manuscript_figures.py` rewrites the earlier supporting plots `fig1` through `fig9` and the markdown tables `docs/manuscript/tables/stage_c_accuracy.md` and `docs/manuscript/tables/quality_aware.md`. It does not call a model. The manuscript tables are in `manuscript.tex`.

The manuscript source is [docs/manuscript/manuscript.tex](docs/manuscript/manuscript.tex). From that directory, the verified compile command is:

```bash
tectonic manuscript.tex
```

This writes `manuscript.pdf` in the same directory. A TeX Live installation can compile the same source with `pdflatex` and `bibtex`; that sequence was not run in the environment used to check this repository because `pdflatex` was not installed.

Revisions, seeds, and protocol hashes are in [docs/manuscript/REPRODUCIBILITY.md](docs/manuscript/REPRODUCIBILITY.md) and in Appendix A of the manuscript.

## Data-use and privacy

This repository does not contain PhysioNet credentialed data, MIMIC-IV-Note text, EHRNoteQA questions, LongHealth item text, or model completions tied to those records. It does not provide a command that downloads or uploads credentialed data. Local copies, if obtained independently, belong in gitignored directories.

## Citation

See [CITATION.cff](CITATION.cff).

Khadka, Nirman, and Yunhe Feng. *When Does More Clinical Context Help? Task- and Model-Dependent Effects in Local Language Models.* Responsible AI Lab, University of North Texas. 2026.

## Contact

Questions about the repository can be reported as issues at [https://github.com/bugsnbytecoder/context-as-computation/issues](https://github.com/bugsnbytecoder/context-as-computation/issues).

Responsible AI Lab, University of North Texas.

## License

[LICENSE](LICENSE) reserves rights in the research code until an open-source license is chosen. Third-party datasets and model weights remain under their own terms.
