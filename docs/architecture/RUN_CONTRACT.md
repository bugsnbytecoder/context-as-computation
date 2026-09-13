# Run contract

Completed runs live at `artifacts/runs/<run_id>/` and must not be overwritten.

Required files for a completed scientific run:

- `config.yaml` (JSON object; filename kept for compatibility)
- `config_hash.txt`
- `provenance.json`
- `environment.json`
- `hardware.json`
- `status.json`
- `metrics.json`
- `checksums.sha256`

Optional:

- `predictions.jsonl` (gitignored; local only)
- `selections.jsonl` (gitignored; local only)
- `summary.md`
- `prompt_template.txt`

Do not mutate checksum-covered scientific outputs of:

- `oracle_gate_1_qwen25_1p5b`
- `context_baseline_pilot_1`

If a reporting error is found in an immutable summary, add a linked erratum outside those checksums (for example `artifacts/errata/`) rather than rewriting predictions, metrics, or checksum files.

New runs use a unique `run_id`. Re-analysis of saved manifests must not rerun parent experiments.
