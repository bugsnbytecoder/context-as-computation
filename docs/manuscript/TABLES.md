# Tables in the current paper

The narrative tables are set in `manuscript.tex`. The closest-studies table and the evidence-status table were removed.

## Table 1. Evaluation settings

| | LongHealth | EHRNoteQA |
|---|---|---|
| Context source | Fictional same-patient notes | Discharge summaries linked to the question |
| Amount | Nested BM25 prefixes, from none to the longest available context | Full summary minus a 2,048-token prefix |
| Population | 160 items from 16 patients | 192 development patients; 770 held-out confirmation patients |
| Models | 3B budget curve | 1B, 3B, and 8B |
| Evidence | Exploratory | 3B and 8B confirmed in this set |

## Table 2. Primary contrasts

| Contrast | Estimate | Interval | Evidence |
|---|---:|---|---|
| LongHealth 3B, longest minus 2,048 | 0.0 points | point comparison | Exploratory |
| EHRNoteQA held-out 3B, full minus 2,048 | +11.3 points | +6.9 to +15.9 | Confirmed in this set |
| EHRNoteQA held-out 8B, full minus 2,048 | +9.1 points | +5.5 to +12.8 | Confirmed in this set |
| EHRNoteQA held-out 1B, full minus 2,048 | +0.4 points | −3.7 to +4.6 | Interval includes 0 |
