# Reproducibility appendix

This appendix lists committed identifiers. It does not list tokens, credentials, question text, notes, or item-level predictions.

## Models

| Model | Repository name in the records | Revision |
|---|---|---|
| Llama 3.2 1B Instruct | meta-llama/Llama-3.2-1B-Instruct | `9213176726f574b556790deb65791e0c5aa438b6` |
| Llama 3.2 3B Instruct | meta-llama/Llama-3.2-3B-Instruct | `0cb88a4f764b7a12671c53f0838cd831a0843b95` |
| Llama 3.1 8B Instruct | meta-llama/Llama-3.1-8B-Instruct | `0e9e39f249a16976918f6564b8830bc894c89659` |

Quantization for the scientific runs: local MLX 4-bit, affine, group size 64. MLX 0.32.2. MLX-LM 0.31.3. The three local tokenizer files used for the later PubMedQA accounting shared hash `6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b`.

## Decoding where a model was run

LongHealth budget sweeps and the scale comparison used the frozen native template, tools off, and greedy decoding. The synthetic benchmark used temperature 0, greedy decoding, and a 64-token generation cap. The PubMedQA protocol, which was not executed, had frozen a 16-token cap and the date string 26 Jul 2024. The frozen EHRNoteQA prompt is `docs/protocols/prompts/ehrnoteqa_context_amount_v1.txt`.

## Protocol hashes that stay unchanged

| Record | Hash |
|---|---|
| EHRNoteQA context-amount protocol | `afddefb8f4a149db3d05e4db485ddf8b027c2feab6196543e891da913ddf2211` |
| PubMedQA protocol v1 | `69b417b529fab5cacac745e3b2d6a193f697d5b817ad53d96a5bb56e54c1cf03` |
| Amendment 1 | `33d342895815d02ab8a6fcab4dcba747b40fc0d08bfd95150a1558fe945df7c4` |
| Amendment 2 | `8abd2fc9ed902274e90b6db026ac29bc323291082abf8d19a52ce5d7e78430bc` |
| Frozen PubMedQA configuration | `2b676304ae5e63def1cea3adb1069c838018d4dc1e93027dcf7a7ef0999c923e` |

## Seeds named in the sanitized records

| Use | Seed |
|---|---|
| Stage B and Stage C clustered intervals | 20260914 |
| Performance-drop card packet | 20260916 |
| Quality-aware contrast | 20260922 |
| 1B scale comparison | 20260925 |
| Synthetic mechanism benchmark | 20260930 |
| PubMedQA protocol | 20261002 |

## Dataset scopes

LongHealth Task 1 setting: 20 patients and 400 questions, all scored. Stage B: 40 items, 4 patients. Stage C: 160 items, 16 other patients. Synthetic benchmark: 60 fictional items, 1,920 accuracy calls. PubMedQA: 1,000 expert items in the public file; 500 confirmation items were not opened for the closeout. EHRNoteQA: confirmation Stage E2 on 770 patients, 4,620 requested labels, 3,951 unique generations. The later cross-dataset synthesis reads those saved rows and does not call a model.

## Call counts recorded in sanitized files

Stage C reports 160 scored items at each of seven budgets. Its timing block reports 80 measured calls at each budget. The synthetic benchmark records 1,920 accuracy calls. The 20-card pilot records 276 calls. The reranker file records 200 items in each of six conditions.

## Checkpoints and authorization

Verified checkpoints were skipped on resume and were not silently overwritten. Protected artifacts stay gitignored. Current flags keep inference, weight loading, confirmation access, and LongHealth reopening false. The EHRNoteQA metadata authorization is closed. PubMedQA status is `pubmedqa_matched_control_feasibility_failed_execution_closed`.

## Committed versus protected

Committed files contain counts, hashes, protocols, and this draft. Question text, abstracts, notes, generated blocks, and item-level predictions stay in gitignored artifact directories and are not reproduced here.
