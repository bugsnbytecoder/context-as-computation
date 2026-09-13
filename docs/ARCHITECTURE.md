# Architecture

The project folder is `Context_as_Computation/`. Code lives in the short package `cac/` so the long project name is not repeated under `src/`.

One Python package with **flat modules**:

| Module | Role |
|---|---|
| `data.py` | LongHealth load, schema, split, reserved-patient guard |
| `chunking.py` | Tokenizer-aware chunks |
| `bm25.py` | Okapi BM25 |
| `context.py` | Gold, long, truncation, random, BM25 selection + packing |
| `neighborhood.py` / `anchor_preserving.py` / `capped_neighbor.py` | Distance-1 neighborhood; failed 1024-token anchor-preserving pack; capped two-neighbor pack |
| `prompts.py` / `parse.py` | Prompt v1 and A–E parser |
| `evaluate.py` | Accuracy, Wilson CI, evidence, failure categories |
| `models.py` | Dummy, MLX stub, Groq refuse-to-call |
| `measure.py` | Latency / memory helpers |
| `run.py` | Immutable dry-run directories |
| `cli.py` | `python -m cac …` |
| `registry.py` | Completed and future runs |
| `annotations.py` / `coverage.py` / `attribution.py` / `span_oracle.py` | Span audit, exact-evidence coverage, failure categories, padded span-oracle construction |

Completed runs live in `artifacts/runs/<run_id>/` and are listed in `artifacts/registry.json`. Do not overwrite a completed run. Do not rerun Oracle Gate 1, Context Baseline Pilot 1, Failure Attribution Diagnostic 1, Dense Retrieval Pilot 1, BM25 Neighborhood Expansion Pilot 1, Qwen2.5-3B Reader Comparison Pilot 1, the Anchor-Preserving BM25 Neighborhood diagnostic, or Capped Neighbor BM25 Pilot 1. Selector development on the 40 development questions is finished. Next step is Stage-1 Protocol Freeze. Do not begin another selector modification.

Configs live under `configs/` and `configs/experiments/`.

Zotero = papers and short research notes. Workbook = human summary. JSON/JSONL = canonical results.

Groq is optional and unused until Nirman approves a specific proposal (`docs/GROQ_USAGE_POLICY.md`).
