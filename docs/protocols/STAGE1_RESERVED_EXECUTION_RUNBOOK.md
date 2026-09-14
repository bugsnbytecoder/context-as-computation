# Stage-1 reserved execution runbook

This runbook is operational only. It contains no benchmark examples and no clinical note text.

Frozen protocol: `docs/protocols/STAGE1_TASK1_RESERVED_PROTOCOL.md` v1.1.  
Authorization file: `configs/stage1_task1_reserved_execution.json` (separate from the protocol).  
Default run ID: `stage1_task1_reserved_evaluation_v1_1`.

## Prerequisites

- Branch `version1`, clean worktree, HEAD matches `origin/version1`.
- Protocol document SHA-256 `4967e4ee366d683164198fa6ba19845ad8759c8f41d0018230b32349ee999fec`.
- Protocol configuration SHA-256 `1d9d57981674e616a6773075c7933c0fc21d1f54339f74e6314b67c7c436f6fb`.
- Frozen MLX model revisions on disk.
- Several gigabytes free disk (planning estimate ~250 MB for artifacts; keep a 2 GB margin).
- Mac connected to **AC power**.
- `.env` untracked. Groq unused.

## AC power

`execute-reserved` without `--dry-run` requires AC power after authorization succeeds. If the machine is on battery, stop and plug in. Do not open reserved data on battery.

## Authorization process

Do not edit the frozen protocol files to authorize execution.

Nirman records written approval, then a **separate** commit may set in `configs/stage1_task1_reserved_execution.json`:

- `reserved_evaluation_authorized: true`
- `execute_inference: true`
- `authorized_by` and `authorization_date` populated
- approved hashes matching v1.1

Until that file is true, the sealed capability is not issued, payloads are not opened, and the run directory is not created.

## Readiness command

```bash
python -m cac reserved-readiness --execution-config configs/stage1_task1_reserved_execution.json
```

The command reports separate flags for safety infrastructure, production reader, CSV span oracle, timing executor, statistical pipeline, authorization, AC power, and dataset-open state. It never opens benchmark files.

While the real authorization file is false and the production modules are present, the expected `status` is `ready_but_unauthorized`, with `production_execution_complete: true`, `real_reader_available: true`, `canonical_span_oracle_available: true`, `timing_execution_available: true`, and `dataset_opened: false`.

The earlier readiness record verified only the safety framework. Production readiness requires the MLX reader, canonical CSV span oracle, and actual timing executor.

## Reader, span oracle, and timing

- Construct `FrozenMLXReader` only after a sealed context exists. Tests inject `DummyReservedReader`.
- Unload before switching 3B and 1.5B. Record load time separately from item latency.
- On OOM, record the failure. Do not switch models or loosen decoding.
- Span oracle uses CSV exclusive offsets, merge, 64-token pad, then merge again. JSON does not change the context.
- Timing uses three excluded warm-ups (nonclinical sky prompt, not reserved notes), five measured repeats, question index 0, balanced 3B order, separate 1.5B block, and per-repeat checkpoints under `timing_checkpoints/`.

## Checkpoint and resume

```bash
python -m cac execute-reserved --execution-config configs/stage1_task1_reserved_execution.json
```

Rerun the same command after an interruption while `status.json` is `running` and the fingerprint is unchanged. Completed accuracy pairs and completed timing repeats are skipped. Authorization is rechecked on every process start. A `completed` run cannot be reopened for writing. Do not change code after unblinding to alter the frozen procedure.

## Execution command

```bash
python -m cac execute-reserved --execution-config configs/stage1_task1_reserved_execution.json
```

Unauthorized calls fail closed (exit 2) without creating `artifacts/runs/stage1_task1_reserved_evaluation_v1_1`.

Dry-run (no dataset open):

```bash
python -m cac execute-reserved --dry-run --execution-config configs/stage1_task1_reserved_execution.json
```

## Safe resume

If the process, terminal, or machine stops while `status.json` is `running` and the execution fingerprint is unchanged, rerun the same `execute-reserved` command. Completed item-condition pairs are skipped. Conflicting fingerprints fail hard. A run marked `completed` cannot be reopened for writing.

## Monitoring

Progress may report only: condition name, completed count, total count, technical-error count, elapsed time, estimated remaining time. Do not print interim accuracy.

## Technical-failure handling

Log the original failure. A permitted identical retry writes a new attempt record. Item-level OOM stays in the conservative primary denominator. A full model-load failure is hardware infeasibility with no accuracy for that condition.

## Stopping conditions

Stop and do not continue to Task 2/3, Groq, selector/prompt/parser/budget/model changes, or paper writing if: reserved data are opened without authorization; hashes mismatch; leakage is detected; a software defect requires a scientific change after unblinding.

## Post-run security review

Confirm `.env` untracked, predictions/selections gitignored, benchmark payloads untracked, no restricted examples in tracked files. Leave result artifacts uncommitted until Nirman reviews.
