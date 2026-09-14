# Stage-1 Task-1 Reserved Protocol — Amendment 1

**Amendment ID:** `stage1_task1_reserved_protocol_amendment_1`  
**Amends:** `stage1_task1_reserved_protocol` v1.0 → v1.1  
**Date:** 2026-09-14  
**Execution authorization:** unchanged (`false`). This amendment does not authorize reserved evaluation.

Original v1.0 hashes (unchanged historical record):

- Document SHA-256: `3345e0c1f52c2944c1fbcea6d6aec7258e61902f4113c05787ed67096aaa8697`
- Configuration SHA-256: `26489f4ffc5cd9d3188795c1cd49ba385365a785e5a8296fd3cb5eea671fb554`

This amendment corrects methodological wording and analysis rules before any reserved load. It does not change selectors, models, prompt, parser, budgets, or the seven-condition matrix. It does not open benchmark payloads.

## Corrections

1. Hardware claims: locally executed on constrained Apple-silicon hardware; claims limited to the measured MacBook Air configuration.
2. OOM: all eligible items remain in the primary denominator; item-level OOM counts as unsuccessful; complete-case is secondary only; full load failure is hardware feasibility with no accuracy estimate.
3. Coverage proxy renamed `answer_without_gold_document_rate` (document-coverage proxy, not hallucination measurement).
4. Compression metrics use actual long-context tokens, not 16,384 alone.
5. Long context: repository-order concatenation, first 16,384 document tokens; not chronological; not “recent context.”
6. Token accounting: reader tokenizer; separators in the document budget; question/options/system/output outside it; document vs total prompt tokens; leftover-chunk break; no budget overrun.
7. Non-inferiority margins retained (−5 pp / −10 pp) as engineering accuracy-retention thresholds on a fictional MCQ benchmark, not clinical safety margins; 16-cluster precision limits documented.
8. Span oracle: CSV exclusive offsets are canonical construction; JSON labels agreement only; agreement subset filters predictions, not contexts.
9. Efficiency: four mandatory timed conditions, including 1.5B neighborhood-1; warm-ups must not use unauthorized reserved content.
10. Typographical: “increasåing” → “increasing” (v1.0 committed text already used “increasing”; this amendment forbids the corrupted form).

Amended v1.1 hashes (this amendment):

- Document SHA-256: `4967e4ee366d683164198fa6ba19845ad8759c8f41d0018230b32349ee999fec`
- Configuration SHA-256: `1d9d57981674e616a6773075c7933c0fc21d1f54339f74e6314b67c7c436f6fb`

Authorization remains in `configs/stage1_task1_reserved_execution.json` and must stay `false` until Nirman approves v1.1. Synthetic preflight does not authorize reserved evaluation.
