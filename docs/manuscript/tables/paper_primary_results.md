# Table sources for the professor draft

Numbers are copied from the sanitized aggregates named in `docs/results/NUMBER_SOURCES.json`. They are not a second analysis.

## Table 1. Settings

| Setting | Context | Population | Models | Status |
|---|---|---|---|---|
| LongHealth Stage C | Nested BM25 prefixes of fictional same-patient notes | 160 items, 16 patients | 3B | Exploratory |
| EHRNoteQA development | Linked discharge summaries, several budgets | 192 patients; 135 changed-context items | 1B, 3B, 8B | Descriptive |
| EHRNoteQA confirmation | 2,048 tokens versus the full linked record | 770 patients; primary n=547 | 1B, 3B, 8B | 3B and 8B benefit confirmed in this set |

## Table 2. Primary contrasts

| Contrast | Estimate | Interval | Rule |
|---|---:|---|---|
| LongHealth 3B, maximum minus 2,048 | 0.0 points (70.625% at both) | not a confirmatory interval | Exploratory. Harm rule not met. |
| EHRNoteQA confirmation 3B, full minus 2,048 | +11.3 points | Holm +6.9 to +15.9 | Common-benefit rule met for the 3B and 8B pair |
| EHRNoteQA confirmation 8B, full minus 2,048 | +9.1 points | Holm +5.5 to +12.8 | Same rule |
| EHRNoteQA confirmation 1B, full minus 2,048 | +0.4 points | −3.7 to +4.6, uncorrected | Secondary. Interval includes zero. |

## Table 3. What the evidence supports

| Finding | Status |
|---|---|
| Full discharge context helps 3B and 8B on EHRNoteQA confirmation, mainly at Level 2 | Confirmed within EHRNoteQA |
| Same direction on the EHRNoteQA development split | Replicated inside EHRNoteQA, descriptive intervals |
| Longest LongHealth pack does not beat 2,048 tokens for 3B | Exploratory. Different task. |
| 1B confirmation effect near zero | Not reliable. Not robustness. |
| Quality-aware BM25 reranker | Negative for the tested method |
| Span gate and PubMedQA matched control | Feasibility failures. No PubMedQA inference. |
| Original compact-context hypothesis | Unsupported |
| Adaptive device policy | Not completed |
