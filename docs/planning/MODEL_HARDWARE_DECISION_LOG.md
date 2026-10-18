# Model and hardware decision log

## 2026-09-30 — Synthetic mechanism benchmark timing

The same three local MLX 4-bit models ran the synthetic benchmark. Measured peaks were 1.4483 GB (1B at 8,192 tokens), 3.0584 GB (3B at 8,192 tokens), and 5.7072 GB (8B at 8,192 tokens). Mean 8B latency was 12.1 s at 1,024 tokens, 37.6 s at 4,096, and 79.8 s at 8,192. No new weights were downloaded. Execution is closed.

## 2026-09-28 — Verified-evidence pilot timing

The same three local MLX 4-bit models ran one exploratory 4,096-token pilot. Measured peaks on the timing subset were 1.3975 GB (1B), 2.6405 GB (3B), and 5.2619 GB (8B). No new weights were downloaded. Execution is closed.

## 2026-09-28 — Llama 3.1 8B local 4-bit feasibility

Official revision `0e9e39f249a16976918f6564b8830bc894c89659` converted to MLX 4-bit affine group 64 (4.52 GB). Synthetic peak Metal memory was 4.9107 GB at 1K, 5.2619 GB at 4K, 5.7072 GB at 8K, and 6.6838 GB on the optional 16K smoke. The Mac stayed within the frozen memory rule. Feasibility is a conditional pass because the chat template differs from Llama 3.2. Scientific execution remains false.

## 2026-09-28 — Synthetic runner on the existing 1B and 3B models

Llama 3.1 8B remains unavailable because the gated file download still returns HTTP 403. The operational synthetic runner loaded the existing Llama 3.2 1B and 3B MLX 4-bit models one at a time. Peak Metal memory was 1.4483 GB and 3.0584 GB. No new model was downloaded.

## 2026-09-28 — Llama 3.1 8B weights are still gated

The pinned revision `0e9e39f249a16976918f6564b8830bc894c89659` can be named from metadata, but the file download returned a gated 403. The account must accept the Llama 3.1 Community License before conversion or timing can start. Battery level is no longer a reason to stop this gate.

## 2026-09-27 — Llama 3.1 8B download not started

Official revision `0e9e39f249a16976918f6564b8830bc894c89659` is pinned from Hugging Face metadata. Access succeeded. Conversion and the 1K/4K/8K synthetic measurements were not run because the computer was on battery power. The model is not feasibility-approved. Granite remains an untested fallback and was not downloaded.

## 2026-09-27 — Larger-model shortlist for a future generalization study

Not downloaded and not loaded. Primary candidate: official `meta-llama/Llama-3.1-8B-Instruct` (Meta, Llama 3.1 Community License, manual gate, 8,030,261,248 parameters, 128k context). Fallback: official `ibm-granite/granite-3.3-8b-instruct` (IBM, Apache 2.0, 8B, 128k context, different tokenizer). Mistral 7B Instruct v0.3 was reviewed and not selected because the opened instruct card does not state a context length. Memory on the 16 GB M3 Mac is unmeasured. A synthetic feasibility test needs a separate authorization. Shortlist: `docs/planning/LARGER_MODEL_FEASIBILITY_SHORTLIST.md`.

## 2026-09-27 — Audit of missing scale and hardware requirements

The pinned scientific readers are Llama 3.2 1B Instruct revision `9213176726f574b556790deb65791e0c5aa438b6` and Llama 3.2 3B Instruct revision `0cb88a4f764b7a12671c53f0838cd831a0843b95`, both local MLX 4-bit. Qwen runs are historical and are not the current comparison.

Missing against the proposal:

- No model substantially larger than 3B was evaluated.
- Resource curves come from one laptop. A second memory or latency regime was not tested.
- Energy was not measured.
- Time to first token was not reported separately from end-to-end latency.

These gaps stay open. This log does not authorize a model download or a new hardware run.

## Earlier selection

Llama 3.2 3B Instruct was selected as the primary reader after a local feasibility check. Granite remained a fallback and was not used for the later sweeps. That selection is unchanged.
