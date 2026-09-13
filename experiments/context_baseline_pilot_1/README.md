# Context Baseline Pilot 1

Same 40 Oracle Gate 1 development items. Same prompt, parser, and Qwen2.5-1.5B-Instruct 4-bit revision.

LongHealth has **no BM25 implementation**. This pilot uses local Okapi BM25 (`k1=1.5`, `b=0.75`) over same-patient 256-token chunks (overlap 32). The query is the question text only.

Repository document order is `text_0, text_1, ...`. It is **not** labeled recent or chronological.

## Reproduce

```bash
cd ./experiments/context_baseline_pilot_1
../oracle_gate_1_qwen25_1p5b/.venv/bin/python src/run_pilot.py
```

Oracle Gate 1 results are read only and not rerun.

Groq is **not** used in this pilot. Inference is local MLX only (`mlx-community/Qwen2.5-1.5B-Instruct-4bit`). See `docs/GROQ_USAGE_POLICY.md`.
