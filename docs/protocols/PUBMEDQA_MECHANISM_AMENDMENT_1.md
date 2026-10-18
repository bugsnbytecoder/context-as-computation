# PubMedQA mechanism protocol, amendment 1

**Status:** pre-generation implementation amendment.  
**Date:** 2026-10-03.  
**Parent protocol hash:** `69b417b529fab5cacac745e3b2d6a193f697d5b817ad53d96a5bb56e54c1cf03`  
**Parent configuration hash:** `2b676304ae5e63def1cea3adb1069c838018d4dc1e93027dcf7a7ef0999c923e`

This amendment was written before any development abstract was opened for manipulation. It does not change the hypothesis, the models, the 500/500 split, the outcomes, or the statistical rule. It only specifies how the frozen 128-token blocks are built and accepted.

## What was already frozen

The neutral block is the shared sentence “The marble clock sits in the orchard.” repeated to 128 document tokens. It is not rewritten per item. Contradiction is one added block of 128 document tokens placed after the original context. The original context stays intact. The conclusion stays out of the document. Staleness stays excluded. The canonical tokenizer is the local Llama 3.2 3B tokenizer. Seed `20261002`.

## Feasibility threshold

Fixed before development text is used:

- `PASS` if at least 400 of the 500 development items are adjudicated valid.
- `CONDITIONAL PASS` if 250 to 399 items are adjudicated valid.
- `FAIL` if fewer than 250 items are adjudicated valid.

A pass does not authorize inference.

## Source claim

Use the first section whose heading is one of: RESULTS, MAIN RESULTS, FINDINGS, PRINCIPAL FINDINGS, KEY RESULTS, RESULT, MEASUREMENTS AND MAIN RESULTS, MEASUREMENTS AND RESULTS. If none of those headings exist, the item fails as “no identifiable question-relevant source claim.” Do not fall back to a methods section.

Sentences are splits on `.`, `?`, or `!`. Use the first sentence of at least eight words that does not contain, as whole words, yes, no, maybe, choice, label, or gold. Relevance for construction requires one question word of at least five letters in that sentence or its section, after dropping the, that, with, from, this, were, and, for, have, been, into, over, than, which, their, there.

## Contradiction sentence

One sentence only:

`Contrary to the reported finding that {claim}, the opposite result holds for the same comparison.`

Then append ` The margin note adds nothing further.` until the block can be cut to exactly 128 tokens on the canonical tokenizer. If the sentence alone exceeds 128 tokens, the item fails as a token-count failure. The statement is a controlled conflict for testing. It is not a medical claim and it is not PubMed text.

## Validation

Two passes use the same rubric and do not read each other’s decisions. Pass 1 requires at least one question-content overlap. Pass 2 requires at least two. Both require the source sentence to occur in the original context, one conflict cue, an intact original context, no gold word in the added block, the shared neutral pad, 128 tokens, identical token ids on the three local tokenizers, and no instruction wording.

Order is shuffled with seed `20261002` for pass 1 and seed `20261003` for pass 2. Identifiers shown to the rubric are hashes.

If the passes disagree, adjudication accepts the item only when both passes already passed token count, leakage, evidence preservation, and the single-conflict check, at least one pass called the conflict genuine, and the section heading is in the results list above. Otherwise adjudication rejects it. The rubric is not edited after difficult items appear.

## Length groups for the summary

Use the cut points already published for the full 1,000-item token distribution: short at or below 237 tokens, middle from 238 through 351, and long at or above 352. Do not refit those cuts on validation outcomes.
