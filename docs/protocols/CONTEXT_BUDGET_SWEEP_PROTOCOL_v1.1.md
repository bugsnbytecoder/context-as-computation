# Professor-Directed Context-Budget Sweep Protocol v1.1

**Protocol ID:** `context_budget_sweep_protocol`  
**Version:** 1.1  
**Status:** `protocol_frozen_pending_execution_approval`  
**Date amended:** 2026-09-14  
**Supersedes for future execution planning:** v1.0 (immutable historical)  
**v1 document:** `docs/protocols/CONTEXT_BUDGET_SWEEP_PROTOCOL_v1.md`  
**v1 hashes:** `configs/context_budget_sweep_hash_manifest_v1.json`  
**Amendment record:** `docs/protocols/CONTEXT_BUDGET_SWEEP_PROTOCOL_AMENDMENT_1.md`  
**Machine-readable twin:** `configs/context_budget_sweep_protocol_v1.1.json`  
**Execution gate (defaults false):** `configs/context_budget_sweep_execution.json`

This document freezes experimental rules after human review of v1. It is **not** authorization to open LongHealth, construct real question contexts, run Stage A, or run inference.

v1.0 files and hashes are **not modified**.

---

## 1. Scientific status (unchanged sequence; clarified claims)

Exploratory professor-directed follow-up. Evaluates **retrieval amount** (nested BM25 prefixes), not a new ranker. Previous reserved 160 Task-1 items are unblinded and **not** a new confirmation set.

| Stage | Scope | Claim language |
|---|---|---|
| **A** | Synthetic runner validation only | Not started by this amendment. No LongHealth. |
| **B** | 40 development Task-1 questions, **4 patient clusters** | **Descriptive and engineering-focused only.** Cannot confirm statistical significance, harm, superiority, noninferiority, or generalization. |
| **C** | Optional previous reserved 160, 16 patients | **Exploratory post-confirmatory.** Not confirmatory. Separate authorization after Stage B. Scientific rules must not change after Stage B except a documented technical amendment. |
| **D** | Future LongHealth Task 2 | Only future **confirmation** candidate; separate protocol; unopened. |

Task 2/3 remain unopened. Qwen, Groq, China-origin models, and Granite are not in the first sweep.

Observing Stage B before Stage C still creates analytical flexibility; scientific thresholds must not change after Stage B.

### Stage B statistical limitations

- Ten thousand bootstrap repetitions **do not** increase the number of independent patient clusters.
- Clustered confidence intervals from four patients are **diagnostic and unstable**.
- Item-level McNemar tests **do not** account for dependence among questions from the same patient.
- Frozen adjacent harm criteria may be **computed descriptively**. Do **not** call the result confirmed. Required wording if the descriptive threshold is met: **“Stage B harm signal meeting the prespecified descriptive threshold.”**
- Confirmatory claims are reserved for a separately authorized protocol with an adequate number of independent patients (Stage D or a later protocol), not Stage C.

---

## 2. Research question

How does progressively increasing BM25-retrieved same-patient context, including a **zero-document baseline**, affect accuracy and computational cost for Llama 3.2 3B Instruct, and which nested-BM25 document-context budgets are **16K-equivalent** under the frozen engineering rule?

This study does not assume that 16,384 document tokens is optimal or clinically sufficient.

---

## 3. Hypotheses (v1 H1–H5 plus P_0)

- **H1–H5** as in v1 (change, saturation, harm flips, structural need, cost).
- **P_0 rationale:** some simple questions may be answered with **no retrieved documents**, from model priors or question/option cues alone. P_0 exists to measure that possibility. It does not pad empty context.

---

## 4. Reader identity

Unchanged from v1 (Llama 3.2 3B Instruct revision `0cb88a4f764b7a12671c53f0838cd831a0843b95`, local MLX 4-bit affine group 64). Short fingerprint `45f96a949e567f1a` is retained only as a convenience label.

**Full SHA-256 of local converted artifacts (files gitignored; hashes only are tracked):**

| Artifact | SHA-256 | Notes |
|---|---|---|
| tokenizer.json | `6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b` | |
| tokenizer_config.json | `06cf8bb52c93bb82c7f8e416646cb1e01fe48e5df5ce509377637b9eca0037f5` | |
| special_tokens_map.json | absent in this conversion | |
| added_tokens.json | absent in this conversion | |
| chat_template.jinja | `5816fce10444e03c2e9ee1ef8a4a1ea61ae7e69e438613f3b17b69d0426223a4` | |
| config.json (model + MLX quantization block) | `044d0f298f5ea8503143b32af701d3b8f8f68dd20fa7edac560ebf52284f4c2a` | |
| generation_config.json | `88effbb63300dbbc7390143fbbdd9d9fa50587b37e8bfd16c8c90d4970a74a36` | |
| model.safetensors.index.json (weight **manifest**, not weights) | `ae531298ce4a2160df907d7da67ed845f4d05048d4ac26a0f44748e792c754b9` | |

Weight blobs, caches, `.env`, and HF tokens are **not** hashed into tracked artifacts.

---

## 5. Token accounting

The numerical budget is **document-context tokens** counted with the pinned Llama tokenizer (`encode(..., add_special_tokens=False)`).

**Counts toward the document-context budget (everything in the retrieved document field):**

- unique packed note text
- frozen document separators between non-contiguous units
- any section labels, dates, provenance markers, or other metadata **inserted into the document-context field**

**Does not count toward the document-context budget (prompt overhead, logged separately):**

- question stem
- A–E options
- fixed instructions / system prompt
- `BEGIN DOCUMENTS` / `END DOCUMENTS` wrappers in the user template
- chat-template / generation special tokens
- output-token allowance (`max_tokens = 64`)

**16K condition:** 16,384 **document-context** tokens, not 16,384 total prompt tokens.

No padding of short records or of P_0.

---

## 6. Frozen document-context grid

Requested caps:

`0 ⊆ 512 ⊆ 1024 ⊆ 2048 ⊆ 4096 ⊆ 8192 ⊆ 16384`

Formally: **P_0 ⊆ P_512 ⊆ P_1024 ⊆ P_2048 ⊆ P_4096 ⊆ P_8192 ⊆ P_16384** as exact Llama document token-id prefixes of one nested unique BM25 stream.

**P_0:** empty document-context stream (zero document-context tokens). Same question, instructions, chat template, answer format, decoding, and output allowance as every other condition. No retrieved document content. No placeholder, padding, or synthetic document text.

Condition IDs add `llama32_3b_nested_bm25_0`. Primary reference remains `llama32_3b_nested_bm25_16384`.

Repository-order long 16K remains optional secondary, not in the default matrix.

---

## 7. Nested BM25 (v1 construction + P_0)

Unchanged: 256/32 Llama chunking; Okapi BM25 k1=1.5, b=0.75; one ranking; overlap dedup; rank-order unique stream; partial final unit permitted; stop-without-skipping.

**BM25 query:** the **question stem only**. Explicitly **excluded:** answer options A–E, gold answers, explanations, and labels. This choice is frozen unless a separately versioned amendment is written **before** any outputs are observed.

**P_0** is the empty prefix of that stream.

---

## 8. Identical effective conditions

If a record has fewer unique retrievable document tokens than a requested budget, several requested labels can yield the **same** document token-id sequence and therefore the same deterministic prompt.

Frozen rules:

- Hash every **effective** document stream (`effective_stream_sha256` over ranking + token ids, **not** the requested label).
- Also store a requested-label hash (`context_sha256`) and `document_field_sha256`.
- Detect identical prompt/document streams by equal `effective_stream_sha256` (and equal document-field hash).
- **Accuracy:** execute the greedy decode **once** per unique effective stream; reuse that result for every equivalent requested-budget label.
- Do **not** treat duplicated labels as independent observations in denominators, CIs, McNemar, or bootstrap resampling.
- Report **requested budget** and **effective retrieved-token count** for every label.
- Adjacent requested budgets with the **same** effective stream: the information increment is zero; do not analyze them as an independent accuracy contrast. Treat as one condition with multiple labels.
- Plateau: identical neighboring prompts are tautological identity, not evidence of saturation.
- 16K-equivalence: if k and a larger requested budget share an effective stream, they share accuracy; they pass or fail the “k and every larger” clause **together** as one observation.

Timing: unique effective streams only, unless a later amendment requires otherwise.

---

## 9. 16K-equivalence (renamed; not “smallest sufficient”)

The v1 phrase **smallest sufficient context** is withdrawn. The primary engineering measure is **smallest 16K-equivalent budget**.

Reference: `llama32_3b_nested_bm25_16384`.

**Rule (unchanged margins):** smallest requested k in {0, 512, 1024, 2048, 4096, 8192} such that **k and every larger tested requested budget** have patient-clustered bootstrap 95% percentile CI lower bound for `acc(k) − acc(16384)` ≥ **−5 percentage points**, after collapsing identical effective streams as in §8. Sensitivity: same rule at **−10 pp**, labelled sensitivity only.

This establishes **compatibility with the 16K reference**. It does **not** prove clinical sufficiency and does **not** assume that 16K is optimal.

If **no** tested budget qualifies, report exactly: **“No tested budget met the frozen 16K-equivalence criterion.”**

If 16K performs worse than a smaller budget, **do not** describe 16K-equivalence as sufficiency.

Do **not** retrospectively select the empirical accuracy maximum as the main reference.

**Descriptive reporting (not the primary engineering claim):** the full accuracy-versus-budget curve; the best observed point estimate, **explicitly exploratory**; plateau behavior; possible harm or downturns at larger budgets.

**Stage B:** compute the engineering statistic only as a diagnostic; **do not declare** 16K-equivalence as confirmed.

**Saturation / harm:** v1 numerical thresholds remain for optional Stage C **exploratory** analysis. Stage B may compute them only as descriptive signals; harm wording as in §1. Retrospective per-question minimum remains an oracle diagnostic. Deployable stopping remains out of scope.

---

## 10. Outcomes

Primary: Task-1 MCQ accuracy at each **requested** budget, with identical effective streams collapsed for inference as in §8.

Secondary: as v1 (valid-output, conservative accuracy, token counts, coverage diagnostics, transitions, latency, memory, Pareto), plus P_0 accuracy and requested-vs-effective token tables. Energy still out of scope.

---

## 11. Complexity labels (blind)

Assign using **only** the frozen v1 rubric (supporting documents/intervals, evidence-mass tertiles, concentrated vs distributed, relative position, record length).

**Blind to:** model answers, condition-level accuracy, and comparative budget results.

Do not use Llama correctness to define complexity.

**Application remains deferred** until LongHealth access is separately authorized. This amendment does not open the annotation CSV.

---

## 12. Statistics by stage

| Analysis | Stage B (4 patients) | Stage C (16 patients, optional) | Stage D (future Task 2) |
|---|---|---|---|
| Accuracy curve, P_0 included | Descriptive | Exploratory post-confirmatory | Confirmatory protocol TBD |
| Clustered bootstrap (seed 20260914, 10k) | Diagnostic/unstable | Exploratory | Per future protocol |
| 16K-equivalence −5/−10 pp | Engineering diagnostic; no declaration | Exploratory, not confirmation | Future protocol |
| Adjacent harm threshold | Descriptive signal wording only | Exploratory; still not “confirmed” relative to an untouched holdout | Future protocol |
| Item McNemar / Holm | Do not interpret as cluster-valid confirmation | Secondary exploratory | Future protocol |

Primary denominator remains all scheduled items; failures unsuccessful; no complete-case primary. Unique effective streams, not duplicate labels.

---

## 13. Efficiency and call estimates (updated for 7 budgets)

Question index 0 per authorized patient; 3 warm-ups excluded; 5 measured repeats; unique effective streams for accuracy and default timing.

Synthetic 58 s at 16K remains feasibility planning only.

| Stage | Requested accuracy cells | Timing gens if all unique (3+5) | Upper-bound gens | Planned mixed wall | Worst-case ~58 s/call |
|---|---|---|---|---|---|
| B | 40×7 = 280 | 4×7×8 = 224 | 504 | ~2–5 h | ~8 h |
| C | 160×7 = 1120 | 16×7×8 = 896 | 2016 | ~9–14 h | ~32 h |

Identical short records reduce unique accuracy calls below these ceilings. P_0 is cheap relative to 16K. Expected 16K Metal still ~4 GB class.

---

## 14. Prompt, parser, decoding, checkpoints

Unchanged from v1: `llama32_3b_mcq_v1`; greedy T=0; max 64; thinking disabled; parser strips `<think>`; atomic checkpoints; interim metrics hidden; execution file false.

P_0 still renders the same user template with an **empty** documents field.

---

## 15. Governance

`scientific_execution_authorized: false`  
`execute_inference: false`  
`authorized_by: null`  
`status: protocol_frozen_pending_execution_approval`

This amendment does **not** authorize Stage A.
