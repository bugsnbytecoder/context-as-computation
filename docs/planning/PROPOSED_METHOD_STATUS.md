# Proposed-method status

**Date:** 2026-09-30. No inference was run.

## Four separate things

**A. Scientific finding.** On fictional items, contradiction and staleness lowered accuracy for the 3B and 8B models under the frozen rule. Length alone, irrelevance, redundancy, lexical lure, position, and dispersion did not. This is a hypothesis about harmful context. It is not a selector.

**B. Existing baseline.** Nested BM25 prefixes at fixed token budgets are the method this project has actually used to vary how much same-patient context a model sees. On LongHealth they produced an accuracy-and-latency curve. They are not an adaptive selector, and the 4,096-to-8,192 change did not meet the earlier harm rule.

**C. Failed method.** The quality-aware BM25 reranker, compared with original BM25 at 8,192 tokens, differed by −0.5 points (interval −3 to +2 points, p = 0.8736). That negative result stays a negative result. It will not be renamed or retuned.

**D. Unvalidated proposal.** Compression-aware selection and model-aware budgets are still proposals. Neither has a frozen algorithm that has beaten a baseline on held-out patients.

## Answers

There is no effective proposed selector to generalize.

What can be carried to a new dataset now is the hypothesis: contradictory context and stale earlier context can reduce accuracy, while simply making the context longer did not do so in the synthetic benchmark.

The next study should test that hypothesis on clinical text. It should not evaluate a new selector. A selector is premature until the harmful-context finding is either supported on real notes or retired.

A later claim of method effectiveness would require a frozen selector, a frozen baseline, a patient-level split that was not used to design the selector, and a prespecified accuracy and efficiency comparison. None of those exist today.
