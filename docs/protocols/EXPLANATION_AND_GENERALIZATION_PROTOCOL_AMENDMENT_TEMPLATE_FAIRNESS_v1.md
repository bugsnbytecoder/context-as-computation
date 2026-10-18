# Amendment: native chat-template fairness

**Amendment ID:** template_fairness_v1  
**Date:** 2026-09-28  
**Decision:** `native_template_fairness_frozen`  
**Parent protocol SHA-256:** `60a4de3bd17eb4aa5e14c2eee2046b8854d7d1fa175ef6bf1e5cf60a845eddf2`  
**Parent config SHA-256:** `73fcad33a176a16c14182097ef42c6e6ee1e2b95f837a6061524c88b6bf59ca0`

This amendment does not authorize inference or a scientific comparison.

## Frozen rule

Each model uses its official native chat template. The semantic message stays the same: system instruction, task instruction, document, question, choices, and answer format. Tools stay off. The changing date is turned off by passing `date_string="26 Jul 2024"`, which is the template's own fallback date. Decoding stays greedy, temperature 0, and at most 64 new tokens.

A different wrapper is not treated as unfair by itself. On the audited message, the three rendered prompts were byte-identical, so the wrappers did not differ after the date was pinned.

## What the audit found

Llama 3.2 1B and 3B share template SHA-256 `5816fce10444e03c2e9ee1ef8a4a1ea61ae7e69e438613f3b17b69d0426223a4`. Llama 3.1 8B uses template SHA-256 `e10ca381b1ccc5cf9db52e371f3b6651576caee0a630b452e2816b2d404d4b65`. The 3.2 template can insert today's date through `strftime_now`. With the date left unset, that date was `28 Sep 2026`, while the 8B template would keep `26 Jul 2024`. Pinning the date removes that difference.

Both templates also contain optional tool text. Tools were not passed, and the renders contained no tool or environment block. Each template still inserts one fixed line, `Cutting Knowledge Date: December 2023`, and one pinned line, `Today Date: 26 Jul 2024`. Those lines are identical across the three models.

Canonical message SHA-256: `5b24007453bb8dd7dc33fa79d8afc02569da701dc7dd82d26a4bfc2868049f9f`.

Rendered prompt SHA-256 for every model: `9fe3672e4b4c9e4e94d885c6a4c8def536d57aae88e3c6a3797e6b67b1437903`.

Prompt overhead on that audit message: 182 tokens for each model. Document token IDs matched. The short audit sentence is not a pure slice of the prompt tokens, because the boundary can merge with the wrapper. The full prompt token IDs still matched.

No template was chosen because it produced a better answer. No model was loaded for generation.
