# Llama 3.1 8B synthetic feasibility gate

**Date:** 2026-09-28  
**Status:** `conditional_pass`  
**Starting commit:** `36b06191d1bed4140bd9019f2277b69bca4fd6c1`

Earlier the same day, official file access returned HTTP 403. After Nirman accepted the Llama 3.1 Community License on the the licensed account, a later weight-file check succeeded. This run used only `meta-llama/Llama-3.1-8B-Instruct` revision `0e9e39f249a16976918f6564b8830bc894c89659`.

## Snapshot

Official download succeeded. Total recorded bytes: 16,069,698,719. Source weights:

- `model-00001-of-00004.safetensors`, 4,976,698,672 bytes, SHA-256 `2b1879f356aed350030bb40eb45ad362c89d9891096f79a3ab323d3ba5607668`
- `model-00002-of-00004.safetensors`, 4,999,802,720 bytes, SHA-256 `09d433f650646834a83c580877bd60c6d1f88f7755305c12576b5c7058f9af15`
- `model-00003-of-00004.safetensors`, 4,915,916,176 bytes, SHA-256 `fc1cdddd6bfa91128d6e94ee73d0ce62bfcdb7af29e978ddcab30c66ae9ea7fa`
- `model-00004-of-00004.safetensors`, 1,168,138,808 bytes, SHA-256 `92ecfe1a2414458b4821ac8c13cf8cb70aed66b5eea8dc5ad9eeb4ff309d6d7b`

Embedded chat-template SHA-256 `e10ca381b1ccc5cf9db52e371f3b6651576caee0a630b452e2816b2d404d4b65`. Tokenizer and config hashes are in `docs/planning/llama31_8b_synthetic_feasibility_sanitized.json`. Weights stay gitignored.

## Conversion

Local MLX 0.32.2 / MLX-LM 0.31.3, 4-bit affine, group size 64. Runtime 11.83 seconds. Converted weight `model.safetensors`, 4,517,489,554 bytes, SHA-256 `fe36d962309a5c379bc203996f56a6dde228652d0bb3ed78d4bf60dc9ea7da6c`. Config SHA-256 `c04abd4ff9e86be6468d19a40a217360b2a2e59c987e30e8fd9c32f0031fc040`. No quantization change and no community conversion.

## Tokenizer

Compared with local Llama 3.2 1B and 3B. Vocabulary, special tokens, and BOS/EOS match, and the sampled synthetic strings encode to the same IDs. The chat template text does not match. Class: `token_ids_compatible_but_files_differ` for both pairs. Exact tokenizer-file equality is not claimed.

## Synthetic calls

Fictional town-garden text only. Each of 1,024, 4,096, and 8,192 document tokens had one warm-up and three measured greedy calls. Prompt overhead was 183 tokens. Tokenizer and reported prompt counts agreed. No silent truncation. No call errored.

Peak Metal memory at 8,192 tokens was 5.7072 GB, below the 10 GB pass line. Memory pressure was not critical. The 8,192-token calls finished in 79.45, 79.79, and 81.32 seconds.

Optional 16,384-token smoke ran because the 8K peak was under 10 GB, pressure was not critical, and free disk was above 10 GB. It completed without truncation. Peak Metal memory was 6.6838 GB. End-to-end time was 185.09 seconds.

## Decision

`CONDITIONAL PASS`. Access, conversion, token accounting, and the memory thresholds passed. The condition is the tokenizer-file and chat-template difference. This is not a scientific result.

## Flags

Download, conversion, synthetic execution, scientific execution, and clinical access are false.
