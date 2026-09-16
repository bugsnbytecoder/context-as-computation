# Stage A synthetic runner validation log

**Date:** 2026-09-14  
**Protocol:** v1.1 (hashes unchanged; no scientific erratum)  
**Authorization:** Stage A synthetic only (`authorized_by`: Nirman Khadka)

## Technical notes (not protocol changes)

1. Split Stage A authorization from LongHealth/scientific flags in `configs/context_budget_sweep_execution.json` and `validate_execution_file`. Scientific flags remain false.
2. Implemented `cac/stage_a_runner.py` using frozen prompt `llama32_3b_mcq_v1`, greedy T=0, max 64, nested BM25 v1.1 packing, checkpoint reuse, and unique-effective-stream accuracy execution.
3. P_0 items that require retrieved evidence sometimes yield a natural-language abstention. The frozen A–E parser correctly returns `invalid`. The prompt was **not** retuned. This is not a scientific result.
4. Transformers emits a BPE `clean_up_tokenization_spaces` warning on load. Tokenizer files and SHA-256s were not changed.
5. Timing instrumentation validated on budgets 0 and 512 only (3 discarded warm-ups, 5 measured). 16K was not timed repeatedly.

No frozen hypotheses, budgets, BM25 parameters, nesting rules, or statistical thresholds were modified.
