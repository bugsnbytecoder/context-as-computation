# Manuscript preparation notes

Working notes for the paper in the parent directory. The public manuscript is [`../manuscript.tex`](../manuscript.tex), with the compiled PDF at [`../manuscript.pdf`](../manuscript.pdf) and the Markdown rendering at [`../MANUSCRIPT.md`](../MANUSCRIPT.md). The repository overview is in the [root README](../../../../README.md).

| File | Contents |
|---|---|
| [`FIGURE_DATA_MANIFEST.md`](FIGURE_DATA_MANIFEST.md) | Source file for each paper figure |
| [`TABLE_DATA_MANIFEST.md`](TABLE_DATA_MANIFEST.md) | Source file for each paper table |
| [`EVIDENCE_TABLE.md`](EVIDENCE_TABLE.md) | Claim-to-result notes |
| [`citation_audit.csv`](citation_audit.csv) | Citation check against the bibliography |
| [`../REPRODUCIBILITY.md`](../REPRODUCIBILITY.md) | Model revisions, seeds, and protocol hashes |
| [`../../results/NUMBER_SOURCES.json`](../../results/NUMBER_SOURCES.json) | Machine-readable number sources |
| [`../claim_register.json`](../claim_register.json) | Claim register used by the tests |

The figure rebuild command is `python scripts/build_paper_figures.py`, run from `Context_as_Computation/`. It reads the sanitized JSON named in the figure manifest and writes `docs/manuscript/figures/`.
