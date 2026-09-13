# failure_attribution_1_qwen25_1p5b

Development diagnostic. No reserved patients. Groq not used. Parent runs not rerun.

Annotation reliability: Partial
Canonical spans: csv_document_relative_exclusive_end

Exact-evidence coverage (share of items with all merged annotated intervals fully covered):
- gold_documents: 1.0
- long_same_patient_16k: 1.0
- repository_head_2048: 0.275
- random_2048_20260913: 0.125
- random_2048_20260914: 0.075
- random_2048_20260915: 0.1
- bm25_2048: 0.525

BM25 span categories:
- exact_evidence_present_and_correct: 17
- exact_evidence_present_and_incorrect: 4
- partial_evidence_present_and_correct: 4
- partial_evidence_present_and_incorrect: 6
- document_only_present_and_correct: 4
- document_only_present_and_incorrect: 4
- no_supporting_evidence_and_correct: 0
- no_supporting_evidence_and_incorrect: 1
- annotation_unavailable_or_unreliable: 0
- technical_or_parsing_failure: 0

Span-oracle run: True (csv_intervals_mapped_in_bounds; json_csv_disagreement_recorded)
Decision: retrieval
Recommendation: Improve the context-selection method before escalating model size.

Do not treat document-level recall as exact evidence recall.
