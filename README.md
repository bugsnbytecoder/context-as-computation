# Context as Computation

Compression-aware clinical note selection for edge-deployed small language models.

This directory is the Python research package for this snapshot.

## Layout

```text
Context_as_Computation/
  cac/                          # Python package (short name; not a second project folder)
  configs/                      # experiment and resource configs
  tests/                        # pytest + synthetic fixtures
  experiments/                  # original MLX execution workspaces (recorded runs)
  artifacts/                    # registry + canonical run directories
  data/manifests/               # split files, no clinical note text
  inspection/LongHealth/        # local dataset clone (benchmark JSON gitignored)
  docs/                         # architecture, governance, planning, frozen protocols
  scripts/validate_environment.py
```

Package modules: `data`, `chunking`, `bm25`, `context`, `dense`, `neighborhood`, `anchor_preserving`, `capped_neighbor`, `protocol`, `prompts`, `parse`, `evaluate`, `models`, `measure`, `run`, `cli`, `annotations`, `coverage`, `attribution`, `span_oracle`, `authorization`, `reserved_reader`, `csv_span_oracle`, `timing_execute`, `execute_reserved`.

## Commands

```bash
cd Context_as_Computation
source .venv/bin/activate
pytest
make
make status
python -m cac list-runs
python -m cac validate-config --config configs/dummy_validate.json
python -m cac reserved-readiness --execution-config configs/stage1_task1_reserved_execution.json
python -m cac execute-reserved --dry-run --execution-config configs/stage1_task1_reserved_execution.json
```

## Completed runs

Canonical records (do not overwrite):

- `artifacts/runs/oracle_gate_1_qwen25_1p5b` — 23/40
- `artifacts/runs/context_baseline_pilot_1` — local MLX only
- `artifacts/runs/failure_attribution_1_qwen25_1p5b` — span coverage + BM25 attribution; optional span-oracle
- `artifacts/runs/dense_retrieval_pilot_1_qwen25_1p5b` — BGE-small-en-v1.5 vs BM25, 2,048-token budget
- `artifacts/runs/bm25_neighborhood_pilot_1_qwen25_1p5b` — BM25 distance-1 neighborhood expansion, 2,048-token budget
- `artifacts/runs/qwen25_3b_reader_comparison_pilot_1` — Qwen2.5-3B reader on frozen 1.5B BM25, neighborhood, and span-oracle contexts
- `artifacts/runs/bm25_anchor_preserving_neighbor_pilot_1_qwen25_3b` — offline diagnostic only; supporting-document inclusion 85.0% failed the 92.5% inference precondition; reader not run
- `artifacts/runs/capped_neighbor_bm25_pilot_1` — final development-set selector attempt; 1.5B 25/40, 3B 26/40; retrieval pass, not a practical accuracy pass

```bash
python -m cac list-runs
python -m cac verify-run --run-id oracle_gate_1_qwen25_1p5b
```

Dev patients: `patient_02`, `patient_04`, `patient_07`, `patient_14`. Reserved 16 unused. Stage-1 Task-1 reserved protocol v1.1 is frozen. The production reserved executor is implemented but unauthorized (`ready_but_unauthorized`); see `docs/protocols/STAGE1_RESERVED_EXECUTION_RUNBOOK.md`. Do not open reserved data until the execution file is explicitly authorized in a separate step.

## Docs

- `AGENTS.md` — rules for every agent
- `docs/ARCHITECTURE.md`
- `docs/DATA_GOVERNANCE.md`
- `docs/GROQ_USAGE_POLICY.md`
- `docs/RESEARCH_DECISIONS.md`
- `docs/protocols/STAGE1_TASK1_RESERVED_PROTOCOL.md`
- `docs/protocols/STAGE1_RESERVED_EXECUTION_RUNBOOK.md`
- `docs/TESTING.md`
- `docs/planning/` — journey plan, protocol, handoff (moved from the lab root)
