# Research-question status

This is the paper-preparation status. It does not replace the 2026-09-27 requirements audit in `docs/planning/requirements_evidence_matrix.json`. That audit still uses its original labels, including `contradicted_by_results` for RQ2. Read that label as a result about the tested reranker.

## RQ1. When does additional context help or fail to help?

**Status:** partially answered.

EHRNoteQA confirmation shows a benefit for the 3B and 8B models on longer, complex discharge-summary questions. Level 2 carried most of the gain. Level 1 was nearly flat. LongHealth does not show the same maximum-context benefit: Stage C 3B accuracy was 70.625% at 2,048 tokens, at 4,096 tokens, and at the requested maximum, and 67.5% at 8,192 tokens. That 4,096-to-8,192 dip is not a confirmed harmful effect, and no LongHealth budget is called sufficient or optimal. Synthetic contradiction and staleness findings do not establish a clinical mechanism.

## RQ2. Can a compression- or quality-aware selector improve the tradeoff?

**Status:** not demonstrated.

The tested quality-aware BM25 reranker did not improve accuracy. Combined 8,192-token selection minus original BM25 at the same budget was −0.5 percentage points, and the interval included zero. This rejects the tested method. It does not reject every possible selector. The whole research question is not labeled contradicted.

## RQ3. How does model capacity affect context usefulness?

**Status:** partially supported.

On EHRNoteQA, the 3B and 8B models benefited from full question-linked discharge context. The 1B model did not benefit reliably, and that near-zero effect is not robustness. No 8B LongHealth context curve exists. Context did not demonstrate substitution for model scale.

## RQ4. Can context be adapted to task and device constraints?

**Status:** not completed.

The post-hoc Level-based rule is exploratory. On the saved confirmation answers it scored 589/770 for 3B and 627/770 for 8B. Mean document tokens were about 2,919 versus 2,975 for always-full context, a saving of about 1.9%. It is not a validated policy.

## Central hypothesis

**Status:** unsupported in its original form.

The original claim, that compact high-utility context can make a small model comparable to a larger model on unfiltered context, was not shown. That does not mean the project failed.

The supported narrower conclusion is:

- Context usefulness is task- and model-dependent.
- Directly linked discharge context and retrieved LongHealth context behaved differently in the tested settings.
- The stronger models made better use of additional question-relevant discharge text.
