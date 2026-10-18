# Synthetic explanation runner validation

**Date:** 2026-09-28  
**Status:** `conditional_pass`  
**Starting commit:** `36b06191d1bed4140bd9019f2277b69bca4fd6c1`

This run checks whether the controlled-context pipeline can be built and executed. It is not a scientific experiment. Parsed letters are operational records. They are not evidence about clinical long-context behavior.

## Models

Official local Llama 3.2 1B Instruct MLX 4-bit, Llama 3.2 3B Instruct MLX 4-bit, and Llama 3.1 8B Instruct MLX 4-bit. The 8B model was added only after its separate feasibility gate returned `CONDITIONAL PASS` for a non-memory reason: context token IDs match, and the chat-template file differs. Peak 8K memory was 5.7072 GB, so the extra calls were safe to run. One model was loaded at a time. The earlier 36 calls were not rerun.

## Fixtures

Eighteen deterministic conditions from seed `20260928`. All eight manipulation families passed isolation. Gold remains A. Documents are fictional and nonclinical.

## Tokenizer fairness

All 18 frozen contexts encode to the same token IDs on 1B, 3B, and 8B, so those IDs were used. The chat template file still differs, so the feasibility class remains `token_ids_compatible_but_files_differ`. Exact tokenizer-file equality is not claimed. This check does not change the scientific protocol.

## Generations

Fifty-four greedy calls: 18 conditions times 3 models. The first 36 were already complete. This continuation added 18 Llama 3.1 8B calls. Temperature 0, no sampling, maximum 64 new tokens. Every 8B call finished with the requested document-token count, 183 tokens of prompt overhead, no silent truncation, and a stop finish. A resume kept the verified 8B files and the earlier 1B and 3B files.

Peak Metal memory on the 8B explanation calls was 5.7072 GB. Summed 8B generation latency was 778.63 seconds.

On these synthetic items, 1B parsed D on `lure_modified`, 3B parsed B on `lure_modified`, and 8B parsed A on every condition. The fixture gold stayed A. Those letters are not a scientific finding.

## Decision

`CONDITIONAL PASS`. Fixtures, evidence, gold labels, token accounting, truncation checks, and resume all held for the three models. The remaining condition is the tokenizer-file and chat-template difference.

## Flags

Scientific execution, clinical access, LongHealth, EHRNoteQA, MIMIC, and further synthetic execution are false.
