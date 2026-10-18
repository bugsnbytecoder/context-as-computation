# PubMedQA matched-control gate

Date: 2026-10-03. Stage: development repair and validation only.

Decision: `FAIL`. Inference is not authorized.

Amendment 2 replaced the marble-clock control before any repaired pair was built. The primary estimand is accuracy under a conflicting added claim minus accuracy under a matched evidence-consistent added claim. The marble sentence is historical padding and is outside the primary matrix.

The repair used the 401 previously accepted development candidates and left the other 99 excluded. Prior Amendment 1 agreement, 0.568 with 216 adjudications, is unchanged and is not hidden.

Attempted pairs: 401. Tier A: 66. Tier B: 0. Tier C: 335. Raw agreement: 1.0. Cohen’s kappa: 1.0. Adjudications: 0. Both passes used the same twelve-field checklist, so they agreed. The Tier A count is below the frozen minimum of 250.

Failure reasons: no single controlled difference, 294; multiple uncontrolled differences, 26; no identifiable question-relevant source claim, 15. Token-count failures: 0. Tokenizer mismatches: 0. Answer-label leakage: 0. Confirmation access: 0. Every Tier A block is 128 document tokens, and the three local tokenizers matched.

This validation is AI-assisted. It is not clinician review. The added sentences are test text, not medical claims.

Counts and hashes: `docs/planning/pubmedqa_matched_control_validation.json`.
