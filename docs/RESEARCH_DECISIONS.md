# Research Decision Log

Canonical live copy is also Zotero note `29656DCP`. Do not store secrets here.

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
