# Interpretation erratum — Context Baseline Pilot 1

The completed run `artifacts/runs/context_baseline_pilot_1` is immutable. Metrics, predictions, and checksums are unchanged.

A reported interpretation that repository-head accuracy (40%) was worse than both BM25 (62.5%) **and** the random mean (32.5%) is mathematically incorrect.

**Correct interpretation:** Repository-head accuracy was 40.0%, which was lower than BM25 at 62.5% but higher than the random mean of 32.5%.

Canonical numbers (unchanged):

| Condition | Accuracy |
|---|---|
| Gold supporting documents | 23/40 = 57.5% |
| Long same-patient 16K | 24/40 = 60.0% |
| Repository-head 2,048 | 16/40 = 40.0% |
| Random mean | 32.5% |
| BM25 2,048 | 25/40 = 62.5% |

Linked from Failure Attribution Diagnostic 1. Do not treat this file as a new experiment.
