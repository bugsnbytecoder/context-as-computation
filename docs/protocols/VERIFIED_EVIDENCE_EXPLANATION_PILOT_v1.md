# Verified-evidence explanation pilot, version 1

**Status:** complete, execution closed. This was an exploratory mechanism pilot on 20 usable cards. It is not an oracle for the full dataset and it is not a generalization test. The pre-inference protocol hash is stored in the validation record.

The 50-card candidate-span oracle is closed as **FAIL** (25 sufficient, 20 insufficient, 5 uncertain, 16 poor boundaries).

## Subset

The 20 cards are exactly those labeled sufficient, complete, and good span boundary, without using model outcomes. Card identity is frozen. If that identity cannot be reconstructed, the pilot stops before inference.

## Models and decoding

Llama 3.2 1B Instruct, Llama 3.2 3B Instruct, and Llama 3.1 8B Instruct at revision `0e9e39f249a16976918f6564b8830bc894c89659`, each from the existing local MLX 4-bit weights. Each model uses its official chat template. `date_string` is `26 Jul 2024`. Tools stay off. The semantic message is identical. Decoding is greedy, temperature 0, no sampling, and at most 64 new tokens.

Document context is exactly 4,096 tokens in every condition. Document-token identity is checked across the three tokenizers before any model weights are loaded.

## Conditions

Each condition keeps the question, the five choices, and the verified evidence tokens unchanged.

1. Evidence-focused control. Evidence is a prefix. The remaining tokens are the least distracting same-record windows: lowest overlap with a wrong choice, then lowest overlap with the question, then earliest position.
2. Irrelevance. Same-record windows with no question-content overlap, taken from the far end of the record. Text from another patient is forbidden.
3. Redundancy. A real same-record window is repeated until the budget is filled. No new clinical statement is written.
4. Evidence position. The control tokens are reordered so the same evidence sits late. Only order changes. One real token stays after the evidence so the span remains intact.
5. Evidence dispersion. The same tokens are reordered so the evidence token pieces are separated. Token content stays the same. The contiguous evidence string is not required, because separation is the manipulation.
6. Lexical lure. Existing same-record text that contains a non-gold choice and has no question-content overlap. The gold letter is used only to avoid choosing the correct option as the lure. This is a diagnostic corruption, not a retrieval method.

Staleness and contradiction stay blocked. The notes do not provide an automatic, unambiguous superseded fact or a genuine conflict that can be checked before outcomes are viewed. Those facts are not invented.

A condition that fails length, evidence preservation, patient separation, or isolation is excluded before inference. A control that cannot be built for any frozen item stops the pilot before inference.

## Analysis

For each validated manipulation versus its matched control: paired accuracy difference, correct-to-incorrect count, incorrect-to-correct count, and invalid-answer changes. Cross-model comparisons use the same items. Paired intervals are descriptive. Unadjusted exact tests, if computed, belong to one family and are Holm-adjusted. They are not discoveries.

An exploratory explanation signal requires a shared non-zero direction in at least two models, preserved evidence, a valid-parse flip, and passed validation. A flat result is acceptable. Corruptions are not changed after answers are seen.

n=20. The subset is biased toward concentrated, low-evidence-mass, mostly single-document items. This does not confirm a clinical effect or a dataset-level long-context effect.

## Timing

Timing is secondary. It uses the control and the late-evidence condition on one prespecified item, with one discarded warm-up and two measured repeats, and no reuse of accuracy calls.

## Outcome

The run is complete and execution is closed. Control accuracy on the 20 items was 8/20, 16/20, and 16/20 for the 1B, 3B, and 8B models. No manipulation met every signal criterion after item-level inspection. Holm-adjusted tests were not significant. The result does not authorize another dataset or another selector.

## Permissions

Inference in this protocol is limited to this pilot. Execution permissions are closed. No other dataset, Task 2, Task 3, or new retrieval method is authorized.
