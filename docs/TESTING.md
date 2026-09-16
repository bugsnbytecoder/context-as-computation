# Testing

From `Context_as_Computation/`:

```bash
source .venv/bin/activate
pytest
```

Reserved-runner tests use temporary synthetic fixtures only. They must never open `inspection/LongHealth/data/benchmark_v5.json` or `inspection/LongHealth/data/answer_locations.csv`. Positive authorization tests copy the execution JSON into a temp file; they do not flip `configs/stage1_task1_reserved_execution.json`. Unauthorized, authorized, malformed, and hash-mismatch cases also use temporary configs so the suite still passes after a later legitimate authorization.

`--help`, `reserved-readiness`, and `execute-reserved --dry-run` must not open benchmark payloads.

Production-path tests cover the CSV exclusive-offset span oracle, the timing executor with a fake reader and fake clock (actual warm-up and measured calls), and a synthetic ten-question reserved orchestration that is not registered scientifically.

Optional MLX tests (`tests/test_mlx_reader_smoke.py`) record the historical Qwen revision pins and assert that loading those repositories is now **policy-blocked**. They must not run Qwen inference.
