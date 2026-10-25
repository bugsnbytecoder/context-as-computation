# Figure data for the review draft

| Figure | File | Source | What it shows |
|---|---|---|---|
| 1. Study settings | `figures/paper_fig1_design.pdf` | Study design, not item text | LongHealth and EHRNoteQA are not pooled. |
| 2. LongHealth curve | `figures/paper_fig2_longhealth.pdf` | `stage_c_sanitized_aggregates.json` | Exploratory 3B accuracy and time. The maximum label is not 16,384 tokens. |
| 3. Full minus 2,048 | `figures/paper_fig3_effects.pdf` | Stage E1 and E2 aggregates | Confirmation intervals for 3B and 8B are Holm-corrected. Development intervals are descriptive. |
| 4. Level 1 versus Level 2 | `figures/paper_fig4_levels.pdf` | Stage E2 `subgroups` | All confirmation items in each level, including a small negative 1B Level 2 change. |
| 5. Accuracy versus time | `figures/paper_fig5_tradeoff.pdf` | `cross_dataset_synthesis_v1.json` | Means over all 770 confirmation items. Accuracy-call logs. The level rule is not plotted. |

Earlier internal plots named `fig1` through `fig9` remain in the figures folder. They are not the figures in this draft.
