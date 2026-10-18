# Local Zotero draft — PubMedQA compatibility gate

Live Zotero was not updated. The API last returned HTTP 401.

Date: 2026-10-02. Decision: conditional pass. Inference was not run.

PQA-L has 1,000 expert-labeled abstracts. They are too short for a 4K or 8K context-budget test. A 128-token contradiction protocol is frozen, with the published 500-item test set held out. Staleness is excluded. This is biomedical abstract QA, not clinical-note generalization.
