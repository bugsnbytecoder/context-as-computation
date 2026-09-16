# China-origin model compliance review v1

**Date:** 2026-09-14  
**Type:** Planning and compliance record. No new inference. No model download. No deletion of historical artifacts.

**Professor directive (this project).** Dr. Yunhe Feng instructed Nirman not to use open-source models released by Chinese companies and requested alternatives such as Llama, Mistral, GPT-OSS, or other open-weight models. This instruction governs future Context as Computation experiments regardless of device classification.

## Policy layers (do not collapse)

### Statewide (Texas DIR)

Official: [Covered Applications and Prohibited Technologies](https://dir.texas.gov/information-security/covered-applications-and-prohibited-technologies).

DIR states that listed software and hardware products are **prohibited from being used on state-owned devices and networks**. January 31, 2025: Governor Abbott banned specified PRC/CCP-affiliated AI and social media apps on **government-issued devices**. 2026 updates (Texas Cyber Command) added AI/software names including **Alibaba**, **DeepSeek**, **Baichuan**, **MiniMax**, **Moonshot AI**, **Zhipu (Z.ai)**, **Beijing Academy of Artificial Intelligence**, **Baidu**, **Tencent Holdings Ltd.**, and **any subsidiary or affiliate**.

This repository **does not** conclude that a personal laptop is or is not a state-owned device, or that retaining a historical local weight cache is required to be deleted. DIR exception process exists for agency heads; this lab is not claiming an exception.

### UNT / lab

Official UNT System page: [Prohibited Technologies and Covered Applications](https://technology.untsystem.edu/divisions/citc/it-compliance/prohibited-technologies.php).

UNT System is a Texas public institution and points employees to the **DIR list** for System-owned devices and for **personal devices used to conduct official UNT System business**. UNT System Regulation 06.5000 (summarized on that page) prohibits procuring prohibited technologies, installing them on System-owned devices, and conducting official business on personal devices that have those technologies installed. THECB also hosts a research-security software/developer list under HB 127.

This is **UNT/System policy as published**, not a private lab rule invented here. Application to a specific machine should be confirmed with UNT IT Compliance (`ITCompliance@untsystem.edu`) if needed.

### Professor project instruction

Explicit, additional, and sufficient for this repository’s **future execution gate**: no Chinese-company open-source models (Qwen included). Qwen is developed by Alibaba’s Qwen team; Alibaba is on the DIR software list. The project gate is still the professor’s instruction plus fail-closed provenance, not a court holding.

## Historical Qwen / BAAI treatment

Used before this restriction was recorded. **Preserved. Not rewritten. Not deleted.** Marked **policy-excluded preliminary evidence**. Must not be described as the final compliant evaluation. Future loads of those weights are blocked in code.

## Repository audit (2026-09-14)

**China-origin / listed identifiers found**

- Readers: Qwen2.5-1.5B and Qwen2.5-3B via `mlx-community/Qwen2.5-*-Instruct-4bit` in frozen protocol, experiment configs, `FROZEN_READERS`, reserved condition IDs, registry, workbook sheet names, Zotero, docs.
- Embeddings: `BAAI/bge-small-en-v1.5` in dense pilot (`cac/embeddings.py`, `execute_dense.py`).
- No DeepSeek, Baichuan, Zhipu, Moonshot, MiniMax, or Tencent **reader** configs found.
- Groq: adapter present, `groq_approved: false` on configs, generate disabled, no live Groq model ID in Stage-1 protocol. Groq Cloud is a US company; it is unused. If Groq hosted a disallowed model, it would still be blocked.

**Configurations affected (historical; still loadable):**  
`configs/qwen25_1p5b_mlx.json`, `configs/experiments/*qwen*`, dense/neighborhood/capped/anchor/reader-comparison pilots with `execute_inference: true`, `configs/stage1_task1_reserved_protocol.json` (frozen; hashes unchanged), `configs/stage1_task1_reserved_execution.json`.

**Secrets:** this review does not print `.env` or API keys. Tests continue to redact `GROQ_API_KEY`.

## Replacement candidates (official docs; not downloaded)

See `configs/model_governance/candidate_models.json` and the table in the final report. Recommendation is **pending Nirman approval**, not auto-finalized.

Community MLX/GGUF builds are **not** treated as official. Prefer official Hugging Face or vendor weights, pin a revision, convert locally.

**Llama 3.2 official quantized instruct models document an 8K context** (Meta model card). Stage-1 long condition is 16,384 tokens. If Llama is chosen, use the **BF16 128K** official instruct weights (or a conversion thereof), not Meta’s 8K quantized instruct package, unless the protocol drops 16K.

## How to repeat Task 1 (not implemented)

The reserved 160 Task-1 items are **no longer untouched**. Any allowed-model rerun of those items must be labeled:

**Policy-driven locked model-substitution replication**

It is not a new confirmatory holdout test. New protocol version, new run ID, no selector tuning on reserved outcomes, preserve Qwen runs. Rebuild token budgets with each replacement tokenizer. Frozen character spans/contexts may be reused only where tokenizer-independent; 2K/16K packs generally must be retokenized.

## Fresh evaluation inventory (metadata only; no question text)

LongHealth `benchmark_v5.json` at pinned revision: **20 patients**, **400 questions**, `No` 0–19 with 20 items each.

- Dev: 4 patients (`patient_02`, `04`, `07`, `14`); reserved: remaining **16**. **No unused Task-1 patients.**
- Stage-1 used question indices **0–9** (Task 1). Indices **10–19** were excluded from the reserved loader (Task 2/3). Those tasks remain unused as evaluations.
- A separate **public** clinical benchmark (for example MedQA / PubMedQA) could be a fresh test but would not match LongHealth long-note structure.
- A genuinely new confirmatory **long-note EHR** evaluation still needs **real-EHR access** (Stage 2) after approval.

## Next step

Nirman (and Dr. Feng) approve or reject the replacement set. Then a **new versioned protocol** for the labeled replication or for Task 3 — not both automatically. This task stops at the plan.
