# PubMedQA controlled-contradiction closeout

**Status:** `pubmedqa_matched_control_feasibility_failed_execution_closed`  
**Date:** 2026-10-03.

This is a feasibility and design closeout. It is not a model result.

PubMedQA PQA-L has 1,000 expert-labeled biomedical question-and-abstract items. The abstracts are too short for this project’s natural 4K or 8K context-budget study. A controlled contradiction-transfer design was attempted on the 500-item development split. The first generic control repeated an unrelated sentence and was rejected because that comparison would not isolate contradiction. The corrected matched-control gate then produced 66 reliable Tier A pairs. The rule frozen before that repair required at least 250. PubMedQA is not suitable for this controlled contradiction study under those construction rules.

No model outcome was generated. No accuracy or mechanism conclusion can be drawn from these 66 pairs. The result does not show that contradiction has no effect. The 500-item confirmation split remains untouched. Historical construction files and their hashes are unchanged.

PubMedQA can still be described as a reviewed secondary dataset. It must not be counted as a completed cross-dataset model evaluation.

The next project step is the EHRNoteQA metadata gate after PhysioNet approval. Until that approval, no additional dataset or model experiment begins.
