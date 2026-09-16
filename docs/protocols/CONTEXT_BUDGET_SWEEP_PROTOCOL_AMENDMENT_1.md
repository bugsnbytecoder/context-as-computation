# Context-Budget Sweep Protocol Amendment 1 (v1 → v1.1)

**Date:** 2026-09-14  
**Status:** Planning correction after human review of v1. No execution authorized.  
**Historical v1:** `docs/protocols/CONTEXT_BUDGET_SWEEP_PROTOCOL_v1.md` and `configs/context_budget_sweep_protocol_v1.json` are immutable. Hashes: `configs/context_budget_sweep_hash_manifest_v1.json`.

v1 was reviewed and **not** approved for Stage A runner validation. These corrections were made **before any scientific execution**.

## Why the amendment exists

1. A zero-document baseline is required to test whether simple items are answered from priors or question cues without retrieved notes.
2. “Smallest sufficient context” overclaimed engineering compatibility with 16K as sufficiency and treated 16K as if it were an optimum.
3. Stage B has only four patient clusters; confirmatory statistical language was not defensible.
4. Document-context accounting and identical short-record prompts needed explicit rules.
5. Complexity labels must be blinded to model results.
6. BM25 “question-only” needed an explicit exclusion of options and labels.
7. Artifact identity should use full SHA-256 of tokenizer/config/manifest files, not only a short fingerprint.

No LongHealth access, inference, Stage A, or Stage B was performed to produce this amendment.
