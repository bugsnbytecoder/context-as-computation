# Compliant Replacement Model Feasibility Gate

**Date:** 2026-09-14 (updated: Llama retry)  
**Status:** **Llama 3.2 3B Instruct** is the selected primary reader after authenticated access and local MLX 4-bit conversion. Granite 3.3 2B Instruct remains the validated fallback. Not a scientific result. The nested-BM25 context-budget protocol is frozen as `protocol_frozen_pending_execution_approval` and is **not** scientific execution approval. Qwen runs unchanged.

**Zotero:** `URTEA4FR` (title: Compliant Replacement Model Feasibility Gate).

Nonclinical synthetic A–E “sky is blue” prompts only. **LongHealth was not opened.** Context-budget protocol freeze remains paused.

---

## 1. Selection rule

Prefer Llama 3.2 3B Instruct if it is compliant, stable, and genuinely runs 16K after local 4-bit conversion. Else keep Granite 3.3 2B Instruct.

---

## 2. Authenticated Llama access (retry)

`.env` is gitignored (project `.gitignore` line 2; file is not in git). `HF_TOKEN` was loaded only via `cac.secrets.load_project_env()` (`python-dotenv`, `override=False`). The token was not printed, logged, placed in argv, JSON, workbook, Zotero, or git.

| Check | Result |
|---|---|
| `api.whoami()` | authenticated user (name not recorded) |
| `model_info` | ok; `gated=manual`; not private |
| Immutable revision | `0cb88a4f764b7a12671c53f0838cd831a0843b95` |
| `config.json` | downloaded; `max_position_embeddings` **131072**; `LlamaForCausalLM`; vocab 128256; bf16 |
| License acceptance | **Valid for this account/token** (gated repo config resolved; no 401/403/GatedRepoError) |
| 8K quantized checkpoint | **Not used** |

Official repo: https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct  
Developer: Meta Platforms, Inc. (United States)  
License: Llama 3.2 Community License (`LICENSE.txt` in the official snapshot)  
Parameters: 3.21B (Meta model card)  
Tokenizer: `PreTrainedTokenizerFast`; `model_max_length` 131072; chat template present (Llama 3 instruct)

---

## 3. Local conversion

| Field | Value |
|---|---|
| Command | `python -m mlx_lm convert --hf-path <official snapshot> --mlx-path <mlx dir> -q --q-bits 4` |
| MLX | 0.32.2 |
| MLX-LM | 0.31.3 |
| Quantization | 4-bit affine, group size 64 (~4.501 bpw reported by converter) |
| Official `config.json` SHA-256 | `39fb36dc5416f445ebc4e71cb71fbcf6727e80a35836d8ba1a1474c318467b7a` |
| Converted `config.json` SHA-256 | `044d0f298f5ea8503143b32af701d3b8f8f68dd20fa7edac560ebf52284f4c2a` |
| Converted weights SHA-256 | `69111688464f655efd55cd444df44ecd265ac4c2d27d9d77741c53f141f3c395` (~1.81 GB) |
| Tokenizer fingerprint | `45f96a949e567f1a` |
| Converted `max_position_embeddings` | 131072 |

Weights remain gitignored under `artifacts/models/`. Not mlx-community.

---

## 4. Synthetic smoke tests (not scientific)

Sanitized log: `docs/planning/feasibility_llama_3_2_3b_instruct_smoke.json`

| Target | Doc tokens | Prompt tok = reported | Truncation? | Valid A–E | Sky=A | E2E s | Peak Metal GB |
|---|---|---|---|---|---|---|---|
| 512 | 519 | 621 | no | yes | yes | 1.93 | 2.20 |
| 2048 | 2055 | 2157 | no | yes | yes | 4.96 | 2.43 |
| 8192 | 8199 | 8301 | no | yes | yes | 22.55 | 3.06 |
| 16384 | 16391 | **16493 = 16493** | **no** | yes | yes | 58.06 | **3.87** |

Load ~1.36 s. Errors: none. RSS ~2.08 GB.

---

## 5. Feasibility comparison vs Granite (not accuracy claims)

| | Llama 3.2 3B Instruct 4-bit | Granite 3.3 2B Instruct 4-bit |
|---|---|---|
| Provenance | Meta US; Community License; gated, now accessible | IBM US; Apache 2.0; ungated |
| 1–3B scope | 3.21B | ~2.5B |
| Official window | 131072 | 131072 |
| 16K prompt tokens | 16493, fully ingested | 16474, fully ingested |
| Peak Metal @ 16K | ~3.87 GB | ~3.04 GB |
| Stability | valid A–E all four budgets | valid A–E all four budgets |
| Tokenizer | Llama 3 / 128k vocab class | Granite / ~49k vocab |

Both fit this 16 GB M3. Llama is preferred by the selection rule and now passes.

---

## 6. Final selection

**Primary:** `meta-llama/Llama-3.2-3B-Instruct` revision `0cb88a4f764b7a12671c53f0838cd831a0843b95`, local MLX 4-bit.

**Fallback (already converted, not primary):** IBM Granite 3.3 2B Instruct `707f574c62054322f6b5b04b6d075f0a8f05e0f0`.

Scientific `execute_inference` still requires `approval_status: approved`. This file remains `feasibility_gate_selected`. **Do not start the nested BM25 protocol in this task.**

Qwen unused. Groq unused. LongHealth unused.
