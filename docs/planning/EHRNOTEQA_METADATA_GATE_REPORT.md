# EHRNoteQA metadata-gate report

**Date:** 2026-10-15  
**Decision:** `PASS`  
**Budget:** not frozen  
**Inference:** none  
**Weights loaded:** no

This report counts schema, linkage, and token length. It does not contain questions, choices, answers, notes, or identifiers. Aggregates: `docs/planning/ehrnoteqa_metadata_gate_real_aggregates.json`.

## Dataset identity

EHRNoteQA v1.0.1 and MIMIC-IV-Note v2.2 match their local checksum manifests. The question file columns are category, note count, patient identifier, reviewer, question, choices A–E, and answer. The discharge table columns are the standard MIMIC-IV-Note discharge fields, including note type and text. Radiology tables and the discharge-detail table were hashed and were not used for linkage.

| File | Bytes | SHA-256 |
|---|---:|---|
| EHRNoteQA.jsonl | 803,592 | `627eb58f57598ba8f9b59e4808910294f2815429d3c482e0496a6a5bc888c0e4` |
| EHRNoteQA LICENSE.txt | 2,518 | `26794be6ea7916cd4b4017b45b9c34c3c31f645a03a9cd6c591c529b92435042` |
| EHRNoteQA SHA256SUMS.txt | 164 | `7080e6564f6cb5dd537d849f7068e5342f172d17923746da66e80560df7ca1f3` |
| discharge.csv.gz | 1,139,203,149 | `27bc552edaf81c2af322040cb7e8eb36417173b23c79405bb92fcf73bef2dbc5` |
| discharge_detail.csv.gz | 789,351 | `f35e969dc65805a0e59770ae7784c8c8cdd35595c12f861d3b490aaf9f5ad271` |
| radiology.csv.gz | 781,830,996 | `2c09bc76ee12d5f3b8f572deb7218fbaf3e59b32eccfdae14686e05ae099eebb` |
| radiology_detail.csv.gz | 39,029,846 | `9d3f6c44183c55ef8a0c511a2c72612568ad457fc53c035c8443c28a8cc53773` |
| MIMIC LICENSE.txt | 2,518 | `62fb631c35b70ac8b2e6056bd955199b419d68e65dc03b45541861ef6a80e2af` |
| MIMIC SHA256SUMS.txt | 439 | `f8b75af450715991a49c8c6850add7dcd9405d28d64cf19ed15bcc848d12c7cc` |

## Population and linkage

The file has 962 items and 962 patients, one question per patient. Level 1 is 529 and Level 2 is 433. Items request one note (409), two notes (409), or three notes (144), for 1,659 references. All 1,659 resolved to discharge summaries. Unresolved, ambiguous, duplicate, empty-text, and patient-mismatch counts are zero. No admission identifier was missing. Every multi-note item spans more than one admission, and no one-note item does. That is the structure of the links, not a mismatch.

No split field is present, so no development or confirmation overlap exists to measure. No evidence-span field is present. No contradiction or staleness label is present. Answer letters are 194, 193, 193, 192, and 190 for A through E. Missing required fields, duplicate item identifiers, duplicate question hashes, and duplicate question-and-context hashes are zero.

The question file does not name note identifiers. A link counted as resolved only when the patient’s discharge-summary count equaled the declared note count. Unrelated discharge rows were scanned for the patient key and their text was not retained. The scan covered 331,793 discharge rows.

## Token lengths

The three local tokenizer files for Llama 3.2 1B Instruct, Llama 3.2 3B Instruct, and Llama 3.1 8B Instruct have the same `tokenizer.json` SHA-256, `6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b`. Document token IDs therefore match across the three checkpoints. Each configured context length is 131,072. No model weights were loaded.

Document tokens include the discharge text and, for multi-note packs, the project’s established document separator. Dates and section labels already inside the note count. No extra provenance header was added. Begin and end markers sit outside the document field and count as prompt overhead.

Resolved packs, all three tokenizers, n = 962:

| Statistic | Document tokens | Prompt overhead | Total prompt |
|---|---:|---:|---:|
| Minimum | 576 | 188 | 814 |
| 10th percentile | 1,519.2 | 238 | 1,790.3 |
| 25th percentile | 1,954 | 256 | 2,252.25 |
| Median | 2,356 | 282 | 2,647 |
| Mean | 2,975.06 | 290.79 | 3,265.86 |
| 75th percentile | 4,202 | 315 | 4,515.75 |
| 90th percentile | 5,187.7 | 351 | 5,456.9 |
| 95th percentile | 5,446 | 384.95 | 5,741 |
| 99th percentile | 5,631.46 | 451.17 | 5,930.95 |
| Maximum | 5,791 | 526 | 6,131 |
| Population standard deviation | 1,371.97 | 49.33 | 1,375.71 |

Share of packs reaching each document length: 512 is 100%, 1,024 is 97.61%, 2,048 is 70.89%, 4,096 is 26.72%, and 8,192 and 16,384 are 0%. The smallest remaining context is 124,941 tokens.

Level 1 packs (n = 529) run from 576 to 2,519, median 2,028. None reach 4,096. Level 2 packs (n = 433) run from 2,460 to 5,791, median 4,403, and 59.35% reach 4,096. None reach 8,192. One-note packs have median 2,113. Multi-note packs have median 3,140. Individual notes (n = 1,659) have median 1,560 and maximum 5,507.

The rendered prompt contains the document string once. The isolated document token span is not unchanged after the native chat template, which matches the earlier synthetic check. Document length in this report is the document field itself.

The source description’s 4K and 8K labels are not these measured lengths. No pack is an 8,192-token document. A 4,096-token document is a minority of packs and is absent from Level 1.

## What the dataset can support

It can support a natural context-amount comparison: the 90th percentile is 3,668.5 tokens above the 10th. It can support Level 1 versus Level 2 and one-note versus multi-note comparisons. It can support a later three-model comparison because the items are complete and the three local tokenizers agree. A future patient-level confirmation split is possible because each patient has one question. That split is not in the file and was not created here.

It cannot support contradiction or staleness analysis without new labels. It cannot, by itself, answer the cross-dataset generalization question. PubMedQA already failed the long-context length requirement, and this gate did not score a second dataset. It cannot support an 8,192-token arm or an evidence-span outcome.

## Candidate budget grid

This is a recommendation for the next protocol, not a frozen decision. The opening authorization did not set a minimum fill share.

Quantile candidates on the shared tokenizer, in document tokens: 1,954, 2,356, and 4,202. Round lengths that most packs can fill are 512, 1,024, and 2,048. A 4,096-token arm would describe 26.72% of packs and none of Level 1. An 8,192-token arm would describe no packs.

## Authorization

Nirman Khadka authorized this bounded metadata inspection. The live flags are closed. The protected directories remain gitignored.
