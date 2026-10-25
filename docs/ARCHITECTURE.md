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
| `protocol.py` | Frozen Stage-1 Task-1 reserved protocol schema |
| `authorization.py` | Sealed reserved-execution capability; fail-closed unlock |
| `reserved_load.py` | Reserved-patient loader that requires the sealed capability |
| `checkpoints.py` | Atomic per-item checkpoints and resume |
| `execute_reserved.py` | Reserved executor and readiness command |
| `reserved_reader.py` | Pinned local MLX readers; DummyReservedReader is injected in tests only |
| `csv_span_oracle.py` | Canonical CSV exclusive-offset padded span oracle; JSON labels only |
| `timing_schedule.py` / `timing_execute.py` | Counterbalanced order plus actual warm-up and measured timing calls |
| `reserved_report.py` / `analysis.py` | Post-completion reserved analysis |
| `annotations.py` / `coverage.py` / `attribution.py` / `span_oracle.py` | Span audit, exact-evidence coverage, failure categories, padded span-oracle construction |

Completed runs live in `artifacts/runs/<run_id>/` and are listed in `artifacts/registry.json`. Do not overwrite a completed run. Do not rerun Oracle Gate 1, Context Baseline Pilot 1, Failure Attribution Diagnostic 1, Dense Retrieval Pilot 1, BM25 Neighborhood Expansion Pilot 1, Qwen2.5-3B Reader Comparison Pilot 1, the Anchor-Preserving BM25 Neighborhood diagnostic, or Capped Neighbor BM25 Pilot 1. Selector development on the 40 development questions is finished. The Stage-1 Task-1 reserved protocol is frozen in `docs/protocols/STAGE1_TASK1_RESERVED_PROTOCOL.md` and `configs/stage1_task1_reserved_protocol.json`. The reserved production path is implemented (`python -m cac reserved-readiness`, `python -m cac execute-reserved`). Run `stage1_task1_reserved_evaluation_v1_1` is completed and overwrite-protected; item-level payloads stay gitignored. Do not reopen it. Do not change selectors, prompts, parser, budgets, models, or the statistical plan. Do not begin another selector modification.

**Reader lifecycle.** `unlock_reserved_execution` must succeed before `FrozenMLXReader` is constructed. Only `mlx-community/Qwen2.5-3B-Instruct-4bit` revision `4f83f8f146fdf28b512a06562b671d7af4fab457` and `mlx-community/Qwen2.5-1.5B-Instruct-4bit` revision `8b403126fc14f14cfc99bb4cfa72ecbc129ea677` are permitted. Load records model-load time separately, generate with prompt `oracle_gate1_fixed_v1`, temperature 0, greedy, `max_tokens=64`, and the fixed A–E parser. Unload weights before switching models. Item-level OOM is recorded without changing the model. A full load failure is hardware infeasibility for that condition. There is no Groq or other remote fallback.

**Span oracle.** CSV document-relative exclusive offsets are canonical. Overlapping or adjacent intervals merge deterministically, then 64-token padding is applied and padded regions are merged again. JSON spans only label agreement or disagreement. The agreement subset filters the same stored predictions; it does not rebuild a different context.

**Timing.** Four mandatory conditions: 3B neighborhood-1 2048, 3B BM25 2048, 3B long 16K, and 1.5B neighborhood-1 2048. Question index 0; three excluded nonclinical warm-ups; five measured repeats; identical context per patient-condition; balanced 3B order; 1.5B in a separate block. Checkpoints are per repeat and resume without silently overwriting completed records. Energy is not claimed.

**Authorization sequence.** Validate the frozen hashes and matrix; require the closed execution settings in the configuration and a matching identity; require AC power and free disk; issue the sealed context; only then open payloads and construct the reader. Resume repeats unlock. Conflicting fingerprints fail. A completed run is immutable.

Configs live under `configs/` and `configs/experiments/`.

Zotero = papers and short research notes. Workbook = human summary. JSON/JSONL = canonical results.

Remote generation is unused. Any exception requires a written approval (`docs/GROQ_USAGE_POLICY.md`).
