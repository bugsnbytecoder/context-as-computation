# Professor-Directed Context Amount Brainstorming

**Document:** `PROFESSOR_CONTEXT_AMOUNT_BRAINSTORM`  
**Date:** 2026-09-14  
**Status:** Planning memo only. No inference. No selector implementation. Not a protocol freeze.  
**Zotero note:** `HVMT7ASR` (title: Professor-Directed Context Amount Brainstorming)

**Does not rewrite:** the original two-page proposal PDF, frozen Stage-1 protocol v1.1, or completed Qwen runs.

---

## 0. Plain-language summary (for Nirman)

Dr. Feng is asking a simple question: **if we keep adding more “relevant” retrieved notes, does the small model keep getting better, or does it plateau or even get worse?** He also said that **how much** we add matters, and that **easy questions may already be solvable with a little evidence**.

What we already know from Stage 1 (historical Qwen numbers, policy-excluded):

- A short 2,048-token pack was **much faster** than 16K (about 13 seconds vs 80 seconds).
- It was **a bit less accurate** (71.25% vs 76.875%) and **did not** meet our frozen “close enough” statistical rule.
- The fancy neighborhood pack **did not beat ordinary BM25**.
- Giving the model the **whole same-patient record** was still the most accurate on Task 1.
- Many Task-1 answers sit in **one short annotated span in one note**, so the questions may be too easy to show when extra retrieval helps or hurts.

What we should do next (after a compliant model is approved):

1. **Exploratory:** slowly add more of the **same BM25 ranking** (nested budgets: 512 → 1K → 2K → 4K → 8K → all available, cap 16K) and plot accuracy and time. Label any use of the old 160 reserved questions as **exploratory, not a new holdout test**.
2. **Later confirmation on untouched data:** LongHealth **Task 2** (added distractors) is the closest match to “more retrieved information is not always better.” Task 3 (missing information / abstention) tests a different but related skill: knowing when to stop because the note is incomplete.

We will **not** use Qwen again. Completed Qwen files stay on disk as historical records only.

---

## 1. Professor’s request

Quoted instruction:

> “Is more so-called relevant information always better? Continue adding more retrieved information and observe what happens. Selecting the appropriate amount of information is important. If the questions are too simple, a small amount of retrieved information may already be enough.”

This is a **dose-response** question about **amount**, with a warning that **Task-1 difficulty** may hide the effect. It is not a request to retune neighborhood selection on the reserved set, and it is not a request to start paper writing.

---

## 2. Connection to the original proposal (not a silent rewrite)

Source: the two-page proposal *Context as Computation: Compression-Aware Clinical Note Selection for Edge-Deployed Small Language Models* (local PDF, 2 pages; not committed). The original PDF is **not** modified. Proposed refinements live only in this memo.

**The original proposal already emphasizes both the right information and the right amount.**

| Theme | How the proposal already states it | How the professor’s 2026-09-14 comment sharpens it |
|---|---|---|
| Context as computation | Limited 1–3B capacity; extra tokens cost latency/memory and can distract | Treat **each added retrieved token** as a measured computational increment |
| Compression-aware selection | Smallest high-utility subset; not fixed top-k RAG | Stopping rule = **enough information**, not a single frozen 2K pack |
| Accuracy vs computation | Context–accuracy–**efficiency curves**, not one or two lengths | Stage 1 only compared **2K vs 16K**; that is insufficient |
| Harmful / irrelevant / redundant / outdated / conflicting | RQ1 lists length **and** those corruptions | “So-called relevant” extra retrieval can still be lower-ranked or distracting |
| Small-model limitations | Small models especially sensitive to quantity and quality | Easy questions may not expose that sensitivity |
| Adaptive budgets | RQ4: change budget with device constraints | Also adapt budget to **question information need** |

**What Stage 1 actually operationalized:** mostly **which packing method at 2,048 tokens** versus **one long 16,384-token dump**, plus a short diagnostic oracle. That tests *a* compression candidate. It does **not** test the proposal’s promised **curve**.

**Proposed refinements (separate from the PDF):**

1. Make **context amount** the next primary independent variable (nested BM25 prefixes).
2. Treat **question information-need** (annotation structure) as a planned subgroup, not a post-hoc excuse.
3. Define “appropriate amount” with a **prespecified statistical rule**, not the budget that happens to win after looking.
4. Keep **corruption batteries** (irrelevance, contradiction, position) as later RQ1 modules; do not pretend the amount sweep replaces them.
5. Keep the **parameter–context substitution** thesis, but do not claim Stage-1 Qwen NI as the final compliant test.

---

## 3. Interpretation of existing Stage-1 evidence

Verified, corrected, policy-excluded Qwen Task-1 reserved results (`STAGE1_SCIENTIFIC_SYNTHESIS_v1`; audit `437b63c`; run `stage1_task1_reserved_evaluation_v1_1`). **Do not treat as the project’s final compliant evaluation.**

**What it supports**

- 2K selected context was much faster than 16K (median 12.8 s vs 79.9 s, ~6.2× on the timing subset).
- Peak Metal was slightly lower at 2K (~2.42 GB vs ~2.88 GB).
- Engineering non-inferiority of 3B neighborhood-1 2K vs 3B long 16K was **not** shown (71.25% vs 76.875%; Δ −5.625 pp; clustered 95% CI −11.25 to +0.625 pp).
- Neighborhood did **not** beat BM25 on the reserved set (114/160 vs 115/160; Holm p = 1.0).
- Long same-patient 16K had the **highest** Task-1 accuracy among the frozen conditions (123/160).
- Coverage 0% flags were uncomputed; corrected exact-span: long 100%, BM25 58.75%, neighborhood 56.25%, oracle 100%.
- Narrow padded oracle (~232 tokens, 100% exact-span) did **not** beat long 16K. Extra same-patient text can help beyond the annotated interval.
- The 160 reserved Task-1 items are **no longer an untouched confirmatory set**.

**What it does not support**

- That more context is always better (only two amount points; Task 1 may be easy; no distractor injection).
- That more context is generally harmful (net accuracy **rose** from 2K to 16K).
- A saturation point, a harm point, or a smallest-sufficient budget (cannot locate a plateau from two points).
- That neighborhood expansion is the right way to add “more relevant” tokens.
- Compliant-model behavior (Llama/Granite/etc. not run).
- Energy claims (not measured).

**Why 2K vs 16K cannot answer the professor:** between those points the accuracy difference is only ~5–6 pp, coverage jumps from ~59% to 100% exact-span, and latency jumps ~6×. We cannot see **where** gains accrue, whether they **flatten**, or whether some items **flip from correct to incorrect** as lower-ranked chunks are added. Nested intermediate budgets are required.

**“Questions may be too simple” is empirically plausible from annotation metadata (no question text opened):**

CSV `answer_locations` for Task-1 indices 0–9 only:

| Split | n | Single supporting document | ≥2 documents | Median span count | Median annotated span characters |
|---|---|---|---|---|---|
| Development | 40 | 35 | 5 | 1 | 41.5 |
| Reserved | 160 | 142 | 18 | 1 | 35.5 |

Most Task-1 items have **one note and one short span**. Patient records are still long (reserved total note characters roughly 37k–47k). A small retrieved prefix may already cover many gold spans; extra tokens then mostly add **non-annotated** same-patient text.

---

## 4. Revised research question and hypotheses

**Recommended revised primary question**

How does gradually increasing retrieved same-patient clinical context affect accuracy and computation for a small compliant language model, and can an appropriate context amount be chosen from the information needs of each question without using gold labels at deployment?

**Supporting questions (hypotheses to test, not established facts)**

- H1 (monotonicity): Accuracy does **not** necessarily increase monotonically with BM25 prefix length.
- H2 (saturation): There exists a budget beyond which further prefixes do not improve accuracy beyond noise.
- H3 (harm flips): Some items that are correct at a smaller prefix become incorrect when lower-ranked chunks are added.
- H4 (simple questions): Single-document, short-span items reach near-long-context accuracy at smaller budgets than multi-document items.
- H5 (distributed evidence): Items with ≥2 supporting documents or larger annotated span mass benefit more from larger budgets.
- H6 (scale): The saturating budget differs between a ~1B and a ~3B compliant model.
- H7 (adaptive): A deployable stopping rule can approach the all-available accuracy of the same model while using fewer tokens on average.

---

## 5. Proposed exploratory experiment (not started)

**Label if run on the 160 reserved Task-1 items:**  
**Exploratory post-confirmatory analysis.** Not a new untouched confirmatory test. **Do not** tune a stopping rule on those labels and then report the same items as confirmation.

**Better first exploratory surface (recommended):** development 40 Task-1 items, already used for method work, cheap, still not confirmatory.

**Isolation of amount**

- One frozen **compliant** primary reader (not Qwen). Optional second compliant scale model.
- One frozen BM25 ranking per item (same tokenizer as the reader, or a declared fixed BM25 tokenizer with a documented mismatch).
- Same chunking as Stage 1 unless a new protocol explicitly changes it (256-token chunks, 32-token overlap is the frozen Stage-1 pair).
- Same prompt family and A–E parser, re-validated for the new chat template.
- Same decoding (T=0, greedy, max 64).
- **No** retriever retuning at each budget.
- **Cumulative nested prefixes:** budget *k* is the packed prefix of the **same** ranking used for budget *k+1*.
- Merge contiguous overlapping chunks so counted tokens are **unique text**, not double-counted overlap.
- Log **reader-tokenizer** document tokens and total prompt tokens.

**Recommended budget grid (verify before freeze)**

Candidate document-token targets: **512, 1,024, 2,048, 4,096, 8,192, all-available with a 16,384 cap**.

| Check | Finding |
|---|---|
| Scientific spacing | Log2 spacing is appropriate for a dose-response; 2K and 16K remain comparable to Stage 1. |
| 512 vs 256-chunk packing | 512 is about two Stage-1 chunks. Useful for “small amount may suffice.” May truncate mid-span. Keep it. |
| 1,024 | Four chunks; sits between “tiny” and the old 2K candidate. |
| 2,048 | Direct link to Stage-1 selected packs (different model; not a numeric clone of Qwen accuracy). |
| 4,096 / 8,192 | Missing interior of the old 2K–16K gap. |
| 16,384 vs all-available | Stage-1 long mean was ~13.3k document tokens, so **16K often equals full record**. Protocol should record `min(all_available, 16384)` and flag truncation. |
| Hardware | Prior 3B 4-bit 16K ran on this 16 GB M3. Six nested budgets × 40 dev items is modest; ×160 reserved is a large but previously-scale run. GPT-OSS-20B is still a poor primary on this machine. |
| Tokenizer | Llama official **quantized** 1B/3B instruct is documented at **8K context**. A 16K condition **requires** 128K BF16 (or a local conversion that keeps long context), not Meta’s 8K quant. |

**Do not mix neighborhood expansion into the amount factor.** Neighborhood changes *which* tokens at a fixed budget. Amount isolation uses **BM25 rank prefixes**. Neighborhood can be a later diagnostic, not the primary curve.

**Distinguish three quantities (all logged)**

1. More retrieved information = unique packed tokens from the ranking prefix.  
2. More truly supporting evidence = exact/partial overlap with canonical CSV spans (oracle diagnostic).  
3. More lower-ranked or distracting information = selected tokens **outside** merged gold intervals (and, later, Task-2 distractor notes).

---

## 6. Outcomes, “optimal” rule, and statistics

**Per budget, per item**

- MCQ accuracy; valid-output rate  
- Actual document tokens and total prompt tokens (reader tokenizer)  
- Supporting-document inclusion; corrected exact-span and partial-span coverage  
- Fraction of selected unique characters/tokens **outside** annotated evidence  
- End-to-end latency; TTFT if the backend exposes it; peak Metal/unified memory  
- Accuracy Δ and latency Δ versus the previous nested budget (gain per added token; latency per added token)  
- Correct→incorrect and incorrect→correct flips versus the previous budget  
- Patient-clustered bootstrap intervals on accuracy and on paired Δ  

Energy: **do not claim** unless a later approved measurement exists.

**Prespecified definitions (write into the future protocol before looking)**

- **Saturation point:** smallest budget *k* such that accuracy(*k*) vs all-available has clustered 95% CI lower bound ≥ −δ_sat (propose δ_sat = 5 pp, matching the old engineering margin) **and** both of the next two larger budgets fail to improve point accuracy by ≥2 pp.  
- **Harm point:** first step *k*→*k+1* where net flips are negative **and** the clustered interval for Δ excludes 0 (or Holm-adjusted McNemar for that adjacent pair is significant). If none, report “no detected harm step on this set.”  
- **Smallest sufficient budget:** smallest *k* meeting the saturation rule. If none, report “not observed.”  
- **Pareto frontier:** budgets that are not dominated on (accuracy, median latency) using the same clustered intervals; not a single “winner” picked by peak accuracy.

Do **not** declare an “appropriate” budget only because it had the best point accuracy after the sweep.

**Statistics:** patient-clustered bootstrap (16 reserved clusters or 4 development clusters — **4 clusters are weak**; prefer reporting development as descriptive). Adjacent-budget paired McNemar with Holm across the five steps. Prespecify the family. Do not fish subgroups until the complexity cuts are frozen.

---

## 7. Question-complexity analysis (annotation-based)

**Do not** define difficulty as “the model got it wrong.”

**Can be scored from existing CSV/JSON metadata without reading question stems** (Task-1 0–9 only in this memo):

- One vs multiple supporting `text_id`s  
- Span count and total annotated character mass (small vs large; freeze tertiles on **development** only if used for analysis of reserved)  
- Early vs late: relative offset `(answer_start − text_start) / (text_end − text_start)`  
- Short vs long patient record: total characters or note count (reserved records ~37k–47k characters; 2–13 notes)

**Concentrated vs distributed:** multiple disjoint CSV intervals in one note vs several notes. Operational: `n_merged_intervals` and `n_distinct_text_id`.

**One-event lookup vs multi-event reasoning:** **not** reproducible from offsets alone. Would require reading question content or a new coding guide. **Do not do that in this planning task.** Leave as a later coded variable with two-rater rules, or drop it.

**Task 2/3:** not opened. Task 2 is expected to add distractors (quantity + irrelevance). Task 3 is missing-information/abstention. Complexity for those tasks is deferred.

---

## 8. Untouched confirmation options

| Option | What it tests | Fit to professor’s amount question | Status |
|---|---|---|---|
| A. LongHealth Task 2 | Added distractors / irrelevant notes plus quantity | **Best match** to “more retrieved is not always better” | Untouched (indices 10–19 unused). Do not access now. |
| B. LongHealth Task 3 | Missing information and abstention | Best match to **adaptive stop when evidence is absent**, weaker for “too much retrieved” | Untouched. Do not access now. |
| C. Other public clinical MCQ | Fresh items | Weak match to **long multi-note amount**; different task | Possible supplement, not a substitute |
| D. Real EHR Stage 2 | External validity | Needed later; blocked on access | After approval only |

**Recommendation:** exploratory nested BM25 amount sweep first (dev 40, optionally reserved 160 as post-confirmatory). **Confirmatory:** Task 2 with the same nested budgets **plus** the official distractors, using a protocol written **before** Task-2 items are opened. Task 3 remains the right later test of abstention, not the first confirmation of the amount curve.

The previous Stage-1 synthesis recommended Task 3 next. **This professor comment changes the scientific priority toward an amount curve and Task 2 confirmation.** That is a decision for Nirman/Feng, not an automatic start.

---

## 9. Eventual adaptive policy (brainstorm only)

**Deployable (no gold spans)**

- BM25 score of the next unused chunk; score decay; gap between rank *i* and *i+1*  
- Unique notes/dates already covered (from note ids/timestamps if present in metadata, not from gold)  
- Redundancy: overlap of next chunk with already packed text (character or embedding — BAAI/bge is **policy-blocked**; do not use it)  
- Answer stability: whether the greedy letter changes when the last prefix is added (requires extra forward passes; costly)  
- Marginal utility proxy: BM25 score / extra tokens  

**Oracle-only diagnostic (never in a deployed selector)**

- Exact-span coverage, remaining uncovered gold mass, “stop when coverage = 1”

**Not assumed reliable without a separate calibration study:** token-level model uncertainty / entropy of A–E logits.

Stopping must be frozen on **development or a future training split**, then tested on untouched Task 2. **Never** fit the threshold on reserved Task-1 labels and report those same labels as confirmation.

---

## 10. Model-policy constraint

- No Qwen or other China-origin OSS execution.  
- Historical Qwen/BGE runs: preserved, immutable, **policy-excluded preliminary evidence**.  
- Replacement review is **complete as a plan** (`docs/governance/MODEL_GOVERNANCE.md`, Zotero `PEJZDB5A`) but **models are not finalized**. Do **not** pick Llama/Granite in this memo as an executed choice.  
- Groq unused.

---

## 11. Risks and limitations

- Four development patients: weak clustering for confirmatory statistics.  
- Nested BM25 still injects **same-patient** lower-ranked text, not official Task-2 distractors; harm may be mild on Task 1.  
- Tokenizer change vs Qwen breaks numeric comparability of “2,048 tokens.”  
- Chunk overlap double-counting if unique-token merge is skipped.  
- 16 GB memory / 16K context depends on the **approved** conversion, not on Qwen history.  
- Annotation spans are an incomplete definition of “supporting evidence” (Stage-1 oracle < long).  
- Fictional LongHealth; not clinical validation.

---

## 12. Recommended next action and decisions

**Recommended next single task:** obtain Nirman/Feng agreement that the **next implemented study** is a **nested BM25 context-amount sweep** on a compliant model (protocol freeze after model approval)—not neighborhood retuning, not Qwen, not paper writing.

**Do not implement the sweep in this task.**

**Decisions required**

1. Approve or change the replacement model set (still pending).  
2. Exploratory set: development 40 only vs also reserved 160 as post-confirmatory.  
3. Confirmation path: Task 2 (recommended here) vs Task 3 vs wait for EHR.  
4. Freeze δ_sat (5 pp?) and the smallest-sufficient rule before any new run.  
5. Whether 512 is in or out of the grid.  
6. Whether a second scale model is in the first sweep (doubles cost).
