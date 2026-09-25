# Performance-Drop Qualitative Annotation Codebook v1

**Codebook ID:** `performance_drop_annotation_codebook`  
**Version:** 1.0  
**Status:** frozen before protected examples are opened  
**Parent protocol:** `docs/protocols/PERFORMANCE_DROP_ANALYSIS_PROTOCOL_v1.md`

This codebook is for human review of **newly appended nested-BM25 document-context intervals**. Labels are **possible explanations or associations, not proven causes**. The agent must not assign final clinical or qualitative judgments.

---

## Unit of coding

One card = one item × one adjacent transition `k → m`, restricted to the **added token interval** after the smaller prefix.

If no tokens were added, code `no_added_interval` and skip content categories.

---

## Blinding

Where practical, hide from the reviewer:

- Model completion text
- Parsed letter
- Correctness at `k` and `m`
- Which budget pair is primary

Show: sanitized item id, stage (`B`/`C`), patient cluster id, token-interval bounds, and redacted evidence snippets only inside a protected local card. Snippets must not be committed.

---

## Response options for every content category

- `present`
- `absent`
- `uncertain`
- `not_applicable`

Multiple `present` categories may co-occur. Reviewers may also select a **primary** category (one) plus optional secondary categories.

---

## Frozen content categories (added interval)

| Code | Category |
|---|---|
| `irrelevant` | Mostly irrelevant information |
| `redundant` | Repeated or highly redundant information |
| `conflicting_facts` | Conflicting clinical facts |
| `older_competing` | Older information that may compete with newer information |
| `ambiguous_multi_value` | Multiple values, dosages, dates, diagnoses, or procedures that could create ambiguity |
| `lexical_lure` | Text with high lexical similarity to an incorrect answer option |
| `many_notes` | Information from many different notes rather than concentrated evidence |
| `distant_spread` | Evidence spread across distant locations |
| `added_answer_relevant` | Additional answer-relevant evidence |
| `added_partially_relevant` | Additional partially relevant evidence |
| `no_clear_explanation` | No clearly identifiable explanation |
| `position_or_attention` | Possible model-attention or evidence-position effect |

`lexical_lure` uses answer-option text. That overlap is an **oracle diagnostic** when the option string is not available to a retriever before generation. Do not list it as a deployable retrieval signal.

---

## Uncertainty

If the reviewer cannot tell, mark `uncertain`. Uncertain labels are reported in the denominator of uncertainty rates and are **not** recoded as `present` in primary counts.

---

## Commit rule

Commit only sanitized identifiers, feature values, category codes, uncertainty flags, and aggregate counts. Never commit note text, questions, choices, prompts, or completions.
