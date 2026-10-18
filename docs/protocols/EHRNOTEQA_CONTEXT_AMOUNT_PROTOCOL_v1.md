# EHRNoteQA context-amount and model-scale protocol

**Document ID:** ehrnoteqa_context_amount_v1  
**Version:** 1.0  
**Status:** `ehrnoteqa_context_amount_protocol_frozen_pending_stage_e1_authorization`  
**Date:** 2026-10-16  
**Starting commit:** `e99cd7d`  
**Machine config:** `configs/ehrnoteqa_context_amount_protocol_v1.json`  
**Authorization:** `configs/ehrnoteqa_context_amount_authorization_v1.json`  
**Prompt:** `docs/protocols/prompts/ehrnoteqa_context_amount_v1.txt`

This protocol freezes the study design. It does not authorize Stage E1, Stage E2, model loading, inference, retrieval, or accuracy calculation. Every inference flag in the authorization file is false.

The study follows Dr. Yunhe Feng’s direction to examine explanation and generalization across models and datasets. It asks whether accuracy changes as the same question receives more of its own discharge-summary context, whether that change differs for the local 1B, 3B, and 8B Llama models, whether the 3B direction resembles the saved LongHealth context-amount pattern, and what latency and memory tradeoffs appear. It is not a retrieval, contradiction, staleness, evidence-span, or clinical-validation study.

## Population

Source: the sanitized metadata gate, `docs/planning/ehrnoteqa_metadata_gate_real_aggregates.json`.

EHRNoteQA v1.0.1 has 962 questions and 962 patients, one question per patient. Level 1 is 529 and Level 2 is 433. One-note items are 409, two-note items are 409, and three-note items are 144. All 1,659 discharge-summary references resolved in MIMIC-IV-Note v2.2. Required fields, duplicate identities, evidence spans, contradiction labels, and staleness labels are absent or zero as recorded in that gate.

Measured pack length on the shared local tokenizer: minimum 576, median 2,356, mean 2,975, maximum 5,791. Shares reaching 1,024, 2,048, 4,096, and 8,192 tokens are 97.61%, 70.89%, 26.72%, and 0%. Level 1 maximum is 2,519. Level 2 median is 4,403. Those level names are not 4K or 8K lengths.

## Models

Use the existing local MLX 4-bit affine group-64 conversions. Do not download weights and do not load them under this protocol version.

| Model | Revision | Recorded local weight SHA-256 |
|---|---|---|
| `meta-llama/Llama-3.2-1B-Instruct` | `9213176726f574b556790deb65791e0c5aa438b6` | `69dedb12a33e97738dc79622fb4bb79d55b5ea7557f9e2181b18c9791a84f877` |
| `meta-llama/Llama-3.2-3B-Instruct` | `0cb88a4f764b7a12671c53f0838cd831a0843b95` | `69111688464f655efd55cd444df44ecd265ac4c2d27d9d77741c53f141f3c395` |
| `meta-llama/Llama-3.1-8B-Instruct` | `0e9e39f249a16976918f6564b8830bc894c89659` | `fe36d962309a5c379bc203996f56a6dde228652d0bb3ed78d4bf60dc9ea7da6c` |

The three local `tokenizer.json` files share SHA-256 `6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b`. The Llama 3.2 chat-template file recorded for the 1B and 3B conversions is `5816fce10444e03c2e9ee1ef8a4a1ea61ae7e69e438613f3b17b69d0426223a4`. The official 8B embedded template recorded at download is `e10ca381b1ccc5cf9db52e371f3b6651576caee0a630b452e2816b2d404d4b65`. Each model uses its own native chat template. The date string is pinned to `26 Jul 2024`. Tools stay off. The canonical system and task text stay semantically identical. Document token IDs matched across the three local tokenizers in the metadata gate.

## Label-blind split

Seed `20261016`. Development is exactly 192 patients. Confirmation is exactly 770 patients. Confirmation stays untouched until a separate written authorization.

Stratification uses only Level 1 versus Level 2 and one, two, or three linked notes. Gold letters, question text, note text, model output, correctness, and latency are not inputs. There is no Level 1 three-note stratum.

Within each stratum, patients are ranked by SHA-256 of `20261016|ehrnoteqa_context_amount_v1|split|<internal key>`. Development seats use the largest-remainder method so the seats sum to 192. Everyone else is confirmation. The split is not rebalanced by answer label.

| Stratum | Population | Development | Confirmation |
|---|---:|---:|---:|
| Level 1, one note | 264 | 52 | 212 |
| Level 1, two notes | 265 | 53 | 212 |
| Level 2, one note | 145 | 29 | 116 |
| Level 2, two notes | 144 | 29 | 115 |
| Level 2, three notes | 144 | 29 | 115 |
| Total | 962 | 192 | 770 |

Overlap of patients, items, and question identities is zero. The mapping file is gitignored. Its SHA-256 is `5eeeddf359f3886ee1e8b07ff15da406e7310a52b35fbec1b7e87ff9a1b7d5f9`. The development membership hash is `45685901772d64a23f591077b629a4d1aecdab2fd310395971043c464e95e963`. The confirmation membership hash is `075aadf0ca26abdbe15b4087f4941f5a880e7e2472f25533abb785c38f4df8b0`. Counts are in `docs/planning/ehrnoteqa_context_amount_split_v1.json`.

## Canonical note order

The order is chronological, not an invented rank.

EHRNoteQA’s published construction prompt states that multiple discharge summaries are given in chronological order and that the earlier note comes before the later note (arXiv:2402.16040). MIMIC-IV-Note defines `note_seq` as the monotonically increasing integer that chronologically sorts notes within a note type.

The frozen stream sorts an item’s resolved discharge summaries by `note_seq` ascending. `charttime` is the chart date named in the construction prompt. Before any prompt is built in a future stage, the runner must check that `charttime` is non-decreasing along `note_seq`. A tie or an inversion is a technical failure for that item. The runner must not replace the order with a new rule.

Notes are joined with the project’s frozen separator:

`\n\n-------------- NEW DOCUMENT --------------\n\n`

Separators and labels already inside the note text count as document tokens. The stream is not padded, summarized, retrieved, reranked, or chosen using the gold answer. The paper’s data-construction markers are not added on top of the note text.

`P_k` is the first `min(k, full_document_tokens)` tokens of that stream. `P_full` is the complete stream. Every smaller condition is an exact token prefix. There is no 8,192-token condition.

If two requested labels have the same token stream, the future runner executes that deterministic prompt once and reuses the result. Those labels are not independent observations. Reports must show both the requested label and the effective document-token count.

## Conditions

Development, 192 patients, all three models: `P_512`, `P_1024`, `P_2048`, `P_4096`, `P_full`.

Confirmation, 770 patients, all three models: `P_2048` and `P_full` only.

`P_512`, `P_1024`, and `P_4096` are development-only descriptive conditions.

## Outcomes

Primary outcome: exact multiple-choice accuracy. An invalid or unparseable output is unsuccessful. There is no manual reinterpretation. The parser is `cac.parse.parse_letter`, including think-tag stripping.

Primary contrast: `accuracy(P_full) − accuracy(P_2048)`.

Primary eligible population: confirmation items whose full stream is longer than 2,048 tokens. Shorter items stay in descriptive tables and do not enter this contrast, because the two conditions are the same stream.

Primary models: 3B and 8B. The 1B result is required and secondary.

Interpretation, using Holm-corrected 95% intervals within the two-model primary family:

- Common long-context harm: both effects are at most −5 percentage points, both corrected intervals lie below zero, and both move in the same direction.
- Common long-context benefit: both effects are at least +5 percentage points, both corrected intervals lie above zero, and both move in the same direction.
- Mixed model response: the 3B and 8B directions disagree, or only one model meets its rule.
- Neutral or inconclusive: neither common rule is met.

The 5-point margin is not changed after development results are seen.

Secondary: correct-to-incorrect flips, incorrect-to-correct flips, invalid parses, Level 1 versus Level 2, one-note versus multi-note, full-context length, latency, peak Metal memory, prompt throughput, generation throughput, the model-by-context interaction, and the descriptive development curve.

The interaction is `[8B(P_full) − 8B(P_2048)] − [3B(P_full) − 3B(P_2048)]`, with a paired bootstrap interval. It does not replace the primary contrast. 1B interactions are secondary.

## Statistics

Each patient contributes one item, so a patient cluster and an item pair are the same unit. State that whenever an interval is reported.

Bootstrap seed `20261016`, 10,000 paired repetitions, 95% intervals. Failure counts as unsuccessful. Holm adjustment applies to the two primary 3B and 8B contrasts. There is no complete-case replacement, no post-hoc threshold change, and no declaration that the empirical best budget is the primary result.

## LongHealth comparison

Do not reopen LongHealth. The saved Stage C 3B table is the descriptive reference: accuracy at 2,048 tokens is 0.70625, and accuracy at the maximum-available label (requested 16,384, mean effective 11,346.5875 tokens, maximum 12,642) is also 0.70625. The saved point difference is zero. EHRNoteQA’s maximum measured pack is 5,791 tokens, so “full context” is not the same length in the two datasets. Do not pool items.

A similar pattern means the direction of the paired 3B effect agrees. Different percentages are allowed. If one result is neutral or the directions disagree, the pattern did not replicate. The EHRNoteQA confirmation set can support a cross-dataset description. It does not make the earlier LongHealth analysis confirmatory.

## Stages

Stage E1, not authorized here: 192 development patients, three models, five requested conditions. It may validate prompts, the parser, checkpoints, and runtime. Results are descriptive. It may not change hypotheses, the split, thresholds, decoding, or confirmation conditions.

Stage E2, not authorized here: 770 confirmation patients, three models, `P_2048` and `P_full` only. It requires a separate written authorization. After development, only a technical correction that does not depend on outcomes may be documented.

## Prompt and decoding

The same question and A–E choices are used at every condition. The native template, pinned date, and disabled tools are above. Decoding is greedy, temperature 0, no sampling, and at most 64 generated tokens. The prompt does not receive the gold answer, an explanation, the level, the note count, or the split name.

## Timing

Timing is a separate development-only subset. It is not taken from accuracy generations, and KV-cache state is not reused.

Select 18 development items with seed `20261016` and domain `timing`. From each non-empty Level × note-count stratum, take three items: the shortest full stream, the middle full stream, and the longest full stream. Ties use the timing hash. Level 1 with three notes has no items. That leaves 15 selections. Fill the remaining three seats from unused development items whose lengths are farthest from the population median of 2,356, again breaking ties with the timing hash. If a future stratum has fewer than three development items, take all of them and continue with this same fill rule.

Measure `P_1024`, `P_2048`, and `P_full` for each selected item and each model. Discard 2 warm-ups. Record 3 repetitions. Record context-construction time separately from model time. Record time to first token, end-to-end latency, prompt throughput, generation throughput, and peak Metal memory.

## Checkpoints

The future runner uses atomic item-condition checkpoints, one identity hash per prompt, resume without overwrite, and reuse of an identical deterministic prompt. Technical failures stay explicit. Requested and effective token counts are both stored. Truncation is never silent. No external service is called. Model files stay offline. Predictions and prompts stay in gitignored storage. Interim confirmation outcomes stay hidden until that stage is complete.

## Call and runtime planning

These are planning ranges from saved local timings. This protocol did not time a new call.

Requested accuracy labels, before identical-stream reuse: development 192 × 5 × 3 = 2,880; confirmation 770 × 2 × 3 = 4,620; maximum 7,500. Using the full-population length shares as an approximation, about 2,276 development calls and 3,948 confirmation calls are unique, about 6,224 in total. Timing adds 18 × 3 × 3 × 5 = 810 calls, including discarded warm-ups.

Saved 1B and 3B times at 2,048 tokens were about 3.5 and 10 seconds. Saved 8B times rose from about 7 seconds near 1,024 tokens to about 80 seconds at 8,192. EHRNoteQA prompts are shorter than that 8,192 case. A planning band for confirmation, one model, 1,540 requested calls, is about 2–3 hours for 1B, 5–7 hours for 3B, and 12–16 hours for 8B. Development is smaller but has more conditions. Identical-stream reuse reduces the unique count. These bands are not a budget freeze and not a measured result.

## Close

Stage E1 remains unauthorized.
