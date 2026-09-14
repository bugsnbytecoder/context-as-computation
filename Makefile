.DEFAULT_GOAL := reserved
.PHONY: git reserved status

# Delegate to the GitHub repo root (ResponsibleAILabs/).
git:
	@$(MAKE) -C .. git MSG="$(MSG)"

RUN_ID := stage1_task1_reserved_evaluation_v1_1
PYTHON := $(CURDIR)/.venv/bin/python
EXEC_CFG := configs/stage1_task1_reserved_execution.json
LOG := artifacts/runs/$(RUN_ID).console.log
RUN_DIR := artifacts/runs/$(RUN_ID)

# Start, continue, or resume the Stage-1 reserved evaluation in this terminal.
# Run this Makefile from Context_as_Computation/, not the lab root.
# The lab-root `make` is git commit/push and will change HEAD.
# Completed checkpoints are skipped. Ctrl+C stops the job; run `make` again to resume.
# If a copy is already running, this follows the live log (Ctrl+C detaches the viewer only).
reserved:
	@test -x "$(PYTHON)" || (echo "missing $(PYTHON); create the project venv first" >&2; exit 1)
	@mkdir -p artifacts/runs "$(RUN_DIR)/logs"
	@if pgrep -f 'python -u -m cac execute-reserved' >/dev/null; then \
		echo "[reserved] already running; following $(LOG)"; \
		echo "[reserved] Ctrl+C leaves the job running. To stop the job: pkill -INT -f 'python -u -m cac execute-reserved'"; \
		test -f "$(LOG)" || touch "$(LOG)"; \
		tail -n 30 -f "$(LOG)"; \
	else \
		echo "[reserved] start/resume run_id=$(RUN_ID)"; \
		echo "[reserved] progress is condition counts only (no accuracy)"; \
		echo "[reserved] Ctrl+C stops this job; run make again to resume"; \
		PYTHONUNBUFFERED=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 TOKENIZERS_PARALLELISM=false \
			caffeinate -dims "$(PYTHON)" -u -m cac execute-reserved --execution-config "$(EXEC_CFG)" 2>&1 | tee -a "$(LOG)"; \
	fi

status:
	@$(PYTHON) -c "from pathlib import Path; root=Path('$(RUN_DIR)'); ck=root/'checkpoints'; tc=root/'timing_checkpoints'; \
print('status', (root/'status.json').read_text().strip() if (root/'status.json').exists() else 'no run dir'); \
print('accuracy_item_completed', len(list(ck.rglob('completed.json'))) if ck.exists() else 0, '/ 1120'); \
[print(' ', p.name, len(list(p.rglob('completed.json'))), '/ 160') for p in sorted(ck.iterdir()) if p.is_dir()] if ck.exists() else None; \
print('timing_completed', len(list(tc.rglob('completed.json'))) if tc.exists() else 0, '/ ~320 measured repeats'); \
[print(' ', p.name, len(list(p.rglob('completed.json')))) for p in sorted(tc.iterdir()) if p.is_dir()] if tc.exists() else None; \
print('metrics.json', (root/'metrics.json').exists())"
