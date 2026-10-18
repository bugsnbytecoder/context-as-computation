# How to review the 50 cards

The packet is ready. The review itself has not been started.

1. From `Context_as_Computation`, run:

```bash
.venv/bin/python scripts/run_evidence_sufficiency_review.py
```

2. Open http://127.0.0.1:8765/ on this computer. The page does not use the network.

3. For each card, read the question, the choices, the answer key, and the marked passage. The highlighted text is the dataset span. Gray text is only there so the sentence is complete.

4. Answer every required prompt. The page saves after each change. Use Previous, Next, or Jump. Unfinished cards stay listed on the final check.

5. `Yes` to “Is this enough to justify the answer?” means the marked passage is enough for a careful reader to justify the answer key without outside knowledge or the rest of the record.

6. Do not open `artifacts/oracle_evidence_review/mapping.json` during the review. It links cards back to source items.

7. Export from the final check when all 50 cards are finished. The export stays in the same protected folder and is not committed.
