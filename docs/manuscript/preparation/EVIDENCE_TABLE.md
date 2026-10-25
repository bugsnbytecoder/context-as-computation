# Paper-ready evidence table

Cite the source file, not this summary, if a digit is needed.

| Claim | Category | Where it can go | Source |
|---|---|---|---|
| Full discharge context improved 3B by 11.3 points and 8B by 9.1 points on 547 EHRNoteQA confirmation items. Holm intervals lie above zero. | Confirmed within EHRNoteQA | Abstract and main results | `docs/planning/ehrnoteqa_stage_e2_aggregates.json` |
| All-item accuracy: 3B 533/770 to 595/770; 8B 580/770 to 630/770; 1B 332/770 to 334/770. | Confirmed counts | Main results | same |
| Level 2 carried most of the EHRNoteQA gain. Level 1 was nearly flat. | Confirmed description | Main results | same, `subgroups` |
| The positive 3B and 8B direction also appeared in the 192-patient development split. | Replicated within EHRNoteQA | Discussion | `docs/planning/ehrnoteqa_stage_e1_aggregates.json` |
| LongHealth Stage C 3B was 70.625% at 2,048, 4,096, and the maximum, and 67.5% at 8,192. | Descriptive | Main results | `docs/planning/stage_c_sanitized_aggregates.json` |
| The 4,096-to-8,192 LongHealth dip is not a confirmed harm effect. | Limitation | Limitations | same; harm rule was not met |
| The tested quality-aware reranker did not beat BM25 (−0.5 points). | Contradicted method | Main results or a negative-results table | `docs/planning/quality_aware_bm25_sanitized_aggregates.json` |
| 1B did not gain reliably, and a near-zero effect is not robustness. | Partially supported | Main results | Stage E2 aggregate |
| Context did not substitute for model scale. | Unsupported | Discussion | RQ3 aggregate and Stage E2 |
| Level rule: 589/770 for 3B and 627/770 for 8B; about 1.9% fewer document tokens. | Exploratory | Appendix | `docs/planning/cross_dataset_synthesis_v1.json` |
| Synthetic contradiction and staleness. | Fictional confirmation only | Appendix | `docs/planning/synthetic_mechanism_results.json` |
| PubMedQA: 66 Tier A pairs, minimum 250, no inference. | Feasibility failure | Limitations | `docs/planning/pubmedqa_closeout.json` |
| Original compact-context hypothesis. | Unsupported | Discussion | `docs/results/RESEARCH_QUESTION_STATUS.md` |
