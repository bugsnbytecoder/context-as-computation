# PubMedQA development manipulation report

Date: 2026-10-03. Stage: development construction and validation only.

Decision: `PASS` under the threshold frozen in amendment 1 before any development abstract was opened. At least 400 valid items were required. This pass does not authorize inference.

Attempted 500 development items. Valid 401. Invalid 99. Uncertain 0. The confirmation split was not written and was not used as text.

Validation agreement before adjudication was 0.568. Adjudication reviewed 216 disagreements. The frozen rule accepted a disagreement when the structural checks passed and the second pass failed only the stricter relevance overlap. Those 216 items are included in the 401. This is AI-assisted workflow validation, not clinician review.

Failure reasons: no identifiable question-relevant source claim, 94; token-count failure, 5.

Valid items by gold label: yes 217, no 139, maybe 45. By original length group, using the previously published cuts: short 87, middle 212, long 102.

The neutral block is the shared frozen sentence repeated to 128 tokens. Its hash is `c3959e0bf9175b048adca14f044182b50fed380324ca6dbf911035113ebb2c6f`. The contradiction block is one opposing sentence about the selected results claim, then the frozen filler, cut to 128 tokens on the canonical tokenizer. Accepted blocks matched across the three local tokenizers. No model weights were loaded and no answers were generated.

Counts and hashes: `docs/planning/pubmedqa_development_manipulation_validation.json`.
