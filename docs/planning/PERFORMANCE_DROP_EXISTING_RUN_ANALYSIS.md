# Existing-run performance-drop diagnostic analysis (computational)

**Date:** 2026-09-16  
**Starting commit:** `5ce65e29391724e06c05b041306d94fbe6a00d50`  
**Authorized by:** Nirman Khadka (single-use; consumed and closed)  
**Human annotations:** not started. Evidence-card **content** was not written.

Custom nested-BM25 context-budget experiment based on LongHealth’s same-patient Task 1 setting, question indices 0–9 from 20 patients. Not the complete official LongHealth Task 1 benchmark.

Primary 4096→8192 correct→incorrect flips: Stage B 3/40 (7.5%); Stage C 14/160 (8.75%); pooled exploratory 17/200 (8.5%). Reverse flips: 1/40, 9/160, 10/200. Token-prefix nesting held for all analyzed pairs. P_0 kept separate.

BM25 scores, query-term features, and gold-span oracle features were **unavailable** in saved artifacts and were not reconstructed from LongHealth.

Blinded card content withheld: protocol v1.0 does not specify which cases receive cards or how comparison cases are selected.

See `docs/planning/performance_drop_sanitized_aggregates.json`.
