# Larger-model feasibility shortlist

**Date:** 2026-09-27  
**Mode:** metadata only. No weights downloaded, no license accepted, no login, no conversion, no load, and no smoke test.

The current readers are Llama 3.2 1B and 3B Instruct. The future study needs one substantially larger compliant model that might run on a 16 GB M3 Mac, preferably in the 7B–8B class. Community MLX conversions were not used as sources.

Memory and runtime figures below are **planning estimates**. They are not measurements.

## Primary recommendation

**Repository:** `meta-llama/Llama-3.1-8B-Instruct`  
**Role:** primary candidate, not authorized for download.

Verified on the official Hugging Face model card, opened 2026-09-27:

- Developer: Meta. Hugging Face region tag: United States.
- Access: `gated: manual`. This task did not log in or accept the license.
- License: Llama 3.1 Community License. License text is shown before download. A separate commercial term applies above 700 million monthly active users. That term does not describe this project, but the license still has to be accepted by Nirman later.
- Parameters: the safetensors metadata lists 8,030,261,248 BF16 parameters.
- Architecture: Llama 3.1 auto-regressive transformer. The card table lists grouped-query attention and a 128k context length.
- Release date on the license: 23 July 2024.
- Exact git revision: **not pinned**. Weights were not fetched, so no commit hash is recorded.
- Tokenizer and chat template: the card includes a Llama chat template with extra system fields for tools and a date. The existing project prompt was written for Llama 3.2. Compatibility is plausible and **not verified**.
- Official weights are required. A community 4-bit file is not an acceptable substitute.

**Estimate, not a measurement.** Four-bit storage is on the order of half a byte per parameter before overhead, so the 8B weights are roughly 4 GB plus tokenizer and runtime overhead. The saved 3B run used about 3.5 GB peak at the longest budget on this laptop. An 8B 4-bit model will use more. Whether 1024, 4096, and 8192 token prompts fit in 16 GB unified memory, and how slow they are, is unknown until a synthetic feasibility test that uses no clinical text.

Why this is the primary candidate: it is in the requested size range, the context length is officially 128k, and it is the same model family as the 1B and 3B readers, which makes a shared prompt more realistic than a different tokenizer family.

## Fallback

**Repository:** `ibm-granite/granite-3.3-8b-instruct`  
**Role:** fallback, not authorized for download.

Verified on the official Hugging Face model card and IBM’s Granite 3.3 announcement, opened 2026-09-27:

- Developers: Granite Team, IBM.
- License: Apache 2.0.
- Parameters: the card says 8 billion. An exact tensor count was not copied because the weights were not fetched.
- Context length: 128k, stated on the model card.
- Release date on the card: 16 April 2025.
- Architecture: dense Granite 3.3 model. The card says it can emit separate reasoning tags. That behavior can break a fixed A–E parser and must be checked on synthetic text.
- Access gate: the card text that was retrieved did not show a manual gate. Confirm that on the day of any future download.
- Exact revision: not pinned.
- Tokenizer: not the Llama tokenizer. Identical token IDs across the 1B, 3B, and Granite models should not be assumed. Budgets would be matched by token count, not by the same token sequence.
- Memory: same class of unverified 4-bit estimate as the 8B Llama candidate.

Why it is the fallback: the license is Apache 2.0 and the size and context length meet the request. It is not primary because a different tokenizer and reasoning tags would weaken the identical-pack comparison.

## Reviewed and not selected

**Repository:** `mistralai/Mistral-7B-Instruct-v0.3`

Verified on the official README front matter, opened 2026-09-27:

- Developer: Mistral AI.
- License field: `apache-2.0`.
- The README says it is an instruct fine-tune of Mistral-7B-v0.3, with vocabulary size 32768, a v3 tokenizer, and function calling.
- Hugging Face labels the model size as 7B and the tensor type as BF16.
- An extra gated description is present, so download may require an account step. This task did not accept it.
- The instruct card that was opened does **not** state a context length. That number is therefore not recorded.
- The tokenizer is not the Llama tokenizer. The existing A–E prompt cannot be assumed to transfer.

It stays off the recommended pair until an official context length is recorded from the model card or the base-model config without downloading weights for inference.

## Authorization

Both the primary and the fallback need a separate feasibility authorization. That authorization, if given later, is limited to synthetic non-clinical prompts, local official weights, and a memory measurement. It is not included in this commit.
