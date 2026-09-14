# Research Decision Log

Canonical live copy is also Zotero note `29656DCP`. Do not store secrets here.

## 2026-09-14 — Stage-1 scientific synthesis

Stage-1 Task-1 is complete as a confirmatory reserved evaluation. 3B neighborhood-1 114/160 = 71.25% vs 3B long 16K 123/160 = 76.875%; Δ = −5.625 pp; clustered 95% CI −11.25 to +0.625 pp; engineering NI not shown at −5 or −10 pp. Median latency 12.8 s vs 79.9 s (~6.2×); peak Metal ~2.42 vs 2.88 GB. Corrected exact-span coverage: long 100%, BM25 58.75%, neighborhood 56.25%, oracle 100%. Neighborhood did not beat BM25. Span oracle did not beat long context. Recommended next controlled study (not started): Task 3 missing-information/abstention, pending Nirman and Dr. Feng. Synthesis: `docs/results/STAGE1_SCIENTIFIC_SYNTHESIS_v1.md`. Zotero `JW68IUUH`.

## 2026-09-13 — Stage-1 reserved results integrity audit

Audit of completed run `stage1_task1_reserved_evaluation_v1_1` (fingerprint unchanged). Accuracy, clustered bootstrap, McNemar/Holm, OOM denominator, and timing summaries independently recomputed and matched the closeout report. Primary non-inferiority remains not met. The published 0% CSV exact-span coverage for retrieval and long 16K is a reporting gap: `csv_exact` was only computed for span-oracle conditions. Independent reconstruction of the same contexts (checksum match 160/160) finds long 16K exact-span coverage 160/160 and BM25/neighborhood about 58.75%/56.25%. Original aggregates file preserved; erratum in `artifacts/audits/`. Zotero audit note `IGPXZGVW`. Decision: **Valid with reporting correction**. Accuracy and NI unchanged. No rerun. Do not start another experiment from this audit.

## 2026-09-13 — Stage-1 Task-1 Reserved Evaluation v1.1 completed

Immutable run `stage1_task1_reserved_evaluation_v1_1` finished: 1120/1120 accuracy item-conditions, 320/320 timing records, 0 technical-failure log lines, 0 OOM. Fingerprint `b9a77d452c833e69d35f680da43f859e807dc52a91b9fc4064e03b91907c0c28`. Primary 3B neighborhood-1 114/160 = 71.25% versus 3B long 16K 123/160 = 76.875%; clustered-bootstrap 95% interval for the difference is −11.25 to +0.625 pp. Non-inferiority is **not** declared at −5 pp or −10 pp because the lower bound is below both engineering margins. Secondary Holm: 1.5B neighborhood versus 3B long is significant (p_holm = 0.00658); 3B neighborhood versus 3B BM25 is not (p_holm = 1.0). Timing: 3B long median end-to-end 79.9 s versus 3B neighborhood 12.8 s; energy not claimed. Interpretation is limited to fictional LongHealth Task-1 MCQ on this hardware. Do not start Task 2/3, Stage 2, Groq, selector retuning, or paper writing. Item-level payloads remain gitignored. Aggregates: `artifacts/stage1_task1_reserved_evaluation_v1_1_aggregates.json`. Workbook sheet **Stage 1 Reserved Evaluation**. Zotero note `K9QKURDX`.

Operational deviations after unblinding (procedure preserved; completed predictions not rewritten): loader now excludes Task 2/3 question indices 10–19 instead of aborting reserved patients; checkpoint resume ignores `execution_commit` after a later git HEAD; AC was lost once and remaining execution continued on battery by operator instruction.

## 2026-09-14 — Stage-1 production reserved executor completion

Completed the production MLX reader factory (pinned 3B and 1.5B revisions only; no remote fallback), canonical CSV exclusive-offset padded span oracle, and actual four-condition timing executor with warm-ups, measured repeats, and timing checkpoints. Synthetic end-to-end orchestration was verified with DummyReservedReader. Frozen protocol hashes unchanged. `reserved_evaluation_authorized` remains false. No reserved or development clinical text was opened. No Groq. The real run directory was not created. Zotero notes: correction on `YUBJGHR8`; new note `T9UV8FP2` (**Stage-1 Production Runner Completion**).

**Correction to the earlier readiness record:** The initial readiness check verified authorization, checkpointing, and synthetic orchestration, but the production MLX reader, canonical CSV span-oracle execution, and actual timing executor were not yet complete. No reserved data were opened. Production readiness was established only after the subsequent completion task.

## 2026-09-14 — Reserved evaluation runner (code-only)

Implemented a fail-closed reserved runner with a sealed authorization capability, reserved-only loader, atomic checkpoints, resume, readiness CLI, and synthetic-reader tests. Frozen protocol hashes unchanged. `reserved_evaluation_authorized` remains false. No reserved or development clinical text was opened. No Groq. Real run directory `stage1_task1_reserved_evaluation_v1_1` was not created. See `docs/protocols/STAGE1_RESERVED_EXECUTION_RUNBOOK.md`. Zotero note `YUBJGHR8`.

The initial readiness check verified authorization, checkpointing, and synthetic orchestration, but the production MLX reader, canonical CSV span-oracle execution, and actual timing executor were not yet complete. No reserved data were opened. Production readiness was established only after the subsequent completion task.

## 2026-09-14 — Stage-1 Task-1 reserved protocol Amendment 1 and synthetic preflight

Amendment 1 (v1.1) corrects hardware wording, OOM denominator, coverage-proxy naming, compression denominators, long-context ordering, token accounting, non-inferiority interpretation, span-oracle construction, and mandatory 1.5B timing. Original v1.0 hashes remain: document `3345e0c1f52c2944c1fbcea6d6aec7258e61902f4113c05787ed67096aaa8697`, configuration `26489f4ffc5cd9d3188795c1cd49ba385365a785e5a8296fd3cb5eea671fb554`. Amended hashes: document `4967e4ee366d683164198fa6ba19845ad8759c8f41d0018230b32349ee999fec`, configuration `1d9d57981674e616a6773075c7933c0fc21d1f54339f74e6314b67c7c436f6fb`. Authorization file `configs/stage1_task1_reserved_execution.json` has `reserved_evaluation_authorized: false` and `execute_inference: false`. Synthetic preflight passed (Zotero note `GQ98W5TQ`). No reserved load. No Groq.

## 2026-09-14 — Stage-1 Task-1 reserved protocol freeze

Planning-only freeze. No reserved patients loaded. No inference. No Groq. Protocol: `docs/protocols/STAGE1_TASK1_RESERVED_PROTOCOL.md` SHA-256 `3345e0c1f52c2944c1fbcea6d6aec7258e61902f4113c05787ed67096aaa8697`. Config: `configs/stage1_task1_reserved_protocol.json` SHA-256 `26489f4ffc5cd9d3188795c1cd49ba385365a785e5a8296fd3cb5eea671fb554`. Candidate `bm25_neighbor_1_2048`; baseline `bm25_2048`; primary reader Qwen2.5-3B revision `4f83f8f146fdf28b512a06562b671d7af4fab457`; scale reader Qwen2.5-1.5B revision `8b403126fc14f14cfc99bb4cfa72ecbc129ea677`. Primary comparison: 3B neighborhood-1 vs 3B long 16K with NI margins −5 pp (strict) and −10 pp (sensitivity), patient-clustered bootstrap. Execution remains unauthorized until Nirman approves.

## 2026-09-12 — Groq API (optional remote resource)

Groq API is available as an optional remote research resource. It is not approved for the current local Context Baseline Pilot. Each experimental use requires a defined scientific purpose, dataset-permission review, exact model verification, and separate approval.

## 2026-09-13 — Research software architecture

Modular Python package under `Context_as_Computation/`. Oracle Gate 1 and Context Baseline Pilot 1 are immutable. Future runs are configuration-driven.

## 2026-09-13 — Dense Retrieval Pilot 1

Run `dense_retrieval_pilot_1_qwen25_1p5b`. One embedding model `BAAI/bge-small-en-v1.5` (`5c38ec7c405ec4b44b94cc5a9bb96e735b38267a`). Dense accuracy 20/40; CSV exact-span coverage 32.5%. Did not beat BM25 by 10 pp on accuracy or coverage. Keep BM25 as the stronger simple baseline. Do not implement a hybrid retriever or start 3B automatically.

## 2026-09-13 — Capped Neighbor BM25 Pilot 1 (final development-set selector)

Run `capped_neighbor_bm25_pilot_1`. Fixed packing: question-only BM25, 256/32 chunks, ~1,536-token BM25 reserve, at most two neighbors (at most one per BM25 chunk), previous/next same-document candidates ranked by parent score then neighbor score then prev-before-next, then BM25 fill to 2,048. Inclusion 37/40 = 92.5%; CSV exact 26/40 = 65.0%; max tokens 2,046; 40/40 valid construction. Qwen2.5-1.5B 25/40 = 62.5%; Qwen2.5-3B 26/40 = 65.0%; 100% valid. Decision: Retrieval pass; not a practical accuracy pass (best reader 65% < 67.5%). This is the last selector-development experiment on these 40 questions. Freeze Stage 1 next. Do not start another selector. Do not access reserved patients.

## 2026-09-13 — Anchor-Preserving BM25 Neighborhood Pilot 1

Offline diagnostic `bm25_anchor_preserving_neighbor_pilot_1_qwen25_3b`. Fixed packing: question-only BM25, 256/32 chunks, ~1,024-token BM25 anchors, then prev/next round-robin neighbors, then BM25 fill to 2,048. No hyperparameter search. Supporting-document inclusion 34/40 = 85.0% (below the 92.5% inference gate). CSV exact coverage 67.5%; agreement-subset exact 69.2%; max context tokens 2,047. Gold unused during selection. Reader inference was not run. The fixed design did not prevent the neighborhood document-inclusion loss. Do not retune this packing. Do not access reserved patients.

## 2026-09-13 — Qwen2.5-3B Reader Comparison Pilot 1

Run `qwen25_3b_reader_comparison_pilot_1`. Frozen 1.5B contexts; retrieval not rerun. 3B MLX 4-bit `mlx-community/Qwen2.5-3B-Instruct-4bit` (`4f83f8f146fdf28b512a06562b671d7af4fab457`). Results: BM25 24/40; neighborhood 27/40; span oracle 32/40. Stronger-reader rule Pass on span-oracle +10 pp vs 1.5B (McNemar p=0.29, not claimed significant). Neighborhood-with-3B Fail (+7.5 pp vs 3B BM25). Diagnosis: remaining context selection still important; retrieval still limiting. Do not access reserved patients or start 7B automatically.

## 2026-09-13 — BM25 Neighborhood Expansion Pilot 1

Run `bm25_neighborhood_pilot_1_qwen25_1p5b`. Offline proximity diagnostic on saved BM25 selections: 19/40 CSV exact-coverage misses; 10 questions could gain full CSV coverage from a distance-1 neighbor (precondition passed). Neighborhood selector `bm25_neighbor_1_2048` scored 27/40 (67.5%) with CSV exact coverage 67.5% (+15 pp vs BM25 52.5%). Accuracy +5 pp, below the 10 pp accuracy bar. Decision: Pass on coverage. Interpretation: more exact evidence without a 10 pp reader gain. Recommended next step is a separately approved Qwen2.5-3B comparison. Do not access reserved patients.

## 2026-09-13 — Failure Attribution Diagnostic 1

Run `failure_attribution_1_qwen25_1p5b`. CSV document-relative exclusive offsets are the canonical evidence intervals. JSON fractional spans agree on 66/88 development intervals. BM25 exact-interval coverage was 52.5% versus 97.5% document-level inclusion. Span-oracle padded scored 28/40. Prespecified rule: retrieval is the primary development bottleneck. Do not auto-start a 3B model or a new retriever.

## 2026-09-13 — Flattened layout

Lab root `ResponsibleAILabs/` only holds the project folder. Planning docs, PDFs, and Zotero inventory files were moved into `Context_as_Computation/docs/` and `artifacts/zotero/`. Nested `src/.../data/`, `context/`, `retrieval/` packages were flattened into single-module files. Extra config and doc subfolders were removed. The Python package is `cac/` so the long project name is not repeated under `src/`. Completed Oracle Gate 1 and Context Baseline Pilot 1 are first-class runs under `artifacts/runs/`, not a separate legacy registry. Original MLX workspaces remain in `experiments/` and were not rewritten.
