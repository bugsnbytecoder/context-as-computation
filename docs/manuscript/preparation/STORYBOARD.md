# Paper storyboard

**Claim.** The usefulness of additional clinical context depends on both the task and the model’s capacity.

**Contributions.**

1. A controlled evaluation of clinical context amount, accuracy, latency, and memory across local 1B, 3B, and 8B language models.
2. A development and confirmation study on EHRNoteQA showing that full discharge context benefits the 3B and 8B models, especially for Level 2 questions, but not reliably for the 1B model.
3. Evidence that those benefits do not transfer uniformly across tasks, with transparent negative results for a simple quality-aware reranker and for the attempted mechanism studies.

| Piece | Job | Status label |
|---|---|---|
| Figure 1 | Show that LongHealth retrieval and EHRNoteQA discharge summaries are different settings | Design, not a result |
| Figure 2 | LongHealth: accuracy rises from zero context, then stops; latency keeps rising | Exploratory |
| Figure 3 | Full-minus-2,048 effects, development beside confirmation, with intervals | Confirmation is the 3B and 8B EHRNoteQA contrast only |
| Figure 4 | Level 1 is nearly flat; Level 2 carries the EHRNoteQA change | Association, not a cause |
| Figure 5 | Larger models and longer EHRNoteQA records cost more time | Accuracy-call logs, all 770 items |
| Table 1 | Closest published studies | |
| Table 2 | Populations, context construction, and evidence status | |
| Table 3 | Primary effects and intervals | |
| Table 4 | What is confirmed, exploratory, negative, or unfinished | |

**Section jobs.** Introduction: the tradeoff and the missing task-by-model evidence. Methods: why the two settings cannot be pooled. Results: the five findings above, then the negative studies. Discussion: usable information plus model capacity, without a causal claim. Appendix: hashes, grids, synthetic effects, and the post-hoc level rule.

The post-hoc level rule is not a main figure.
