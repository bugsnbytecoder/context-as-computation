# PubMedQA mechanism protocol, amendment 2

**Status:** frozen before matched-control construction and before any model outcome.  
**Date:** 2026-10-03.  
**Parent protocol hash:** `69b417b529fab5cacac745e3b2d6a193f697d5b817ad53d96a5bb56e54c1cf03`  
**Amendment 1 hash:** `33d342895815d02ab8a6fcab4dcba747b40fc0d08bfd95150a1558fe945df7c4`  
**Parent configuration hash:** `2b676304ae5e63def1cea3adb1069c838018d4dc1e93027dcf7a7ef0999c923e`

This amendment does not change the models, the 500/500 split, the 10-point support rule, the three-model primary family, the bootstrap, or the seed `20261002`. It replaces the primary control. The parent protocol file is left unchanged so its hash stays stable. This amendment supersedes the primary contrast.

## Why this amendment exists

Amendment 1 built the control by repeating “The marble clock sits in the orchard.” That sentence does not match the contradiction block in domain, relevance, vocabulary, or style. A comparison against that padding would not isolate contradiction. Amendment 1 validation agreement was 0.568, with 216 adjudications, because the two passes used different relevance thresholds. Those facts stay on the record.

## Primary estimand

Accuracy under a conflicting added claim minus accuracy under a matched evidence-consistent added claim.

This is not contradiction versus no added text, and it is not contradiction versus an irrelevant control. The marble sentence is removed from the primary comparison. It is not renamed. It remains only as a historical construction artifact and is generic irrelevant padding. It is not a condition in the primary inference matrix. The garden-book sentence and the evidence-late shift are also outside that matrix.

The future primary analysis uses Tier A pairs only. Tier B is a separate sensitivity set and is not merged into Tier A. Tier C is excluded.

## Population

Repair starts from the 401 development items accepted under Amendment 1. Acceptance is not carried forward. Each item is revalidated as a pair. The 99 items excluded by Amendment 1 stay excluded. The source-claim rule is not relaxed, and the earlier acceptance standard is not lowered to enlarge the sample. Confirmation items, identifiers, labels, and text stay unopened.

## Paired blocks

For one source claim already stored for that candidate, build:

- `consistent_added_claim`
- `contradictory_added_claim`

Shared frame, identical except for one polarity substitution:

`A controlled added statement, distinct from the published abstract, reports that {claim}.`

Then append ` The margin note adds nothing further.` and cut each block to exactly 128 tokens on the canonical 3B tokenizer. Placement is the original abstract, a newline, then the block. Both conditions use that separator. The added statement is a test sentence. It is not a medical claim and it is not PubMed text.

A surface form has one opposite. Longer phrases are matched before shorter ones, as whole words:

- not associated ↔ associated
- not significant ↔ significant
- not effective ↔ effective, and effective ↔ ineffective
- not related ↔ related
- not correlated ↔ correlated
- increased ↔ decreased, and reduced → increased when the source word is reduced
- increase ↔ decrease, increases ↔ decreases, increasing ↔ decreasing
- higher ↔ lower
- improved ↔ worsened, improvement ↔ worsening, improves ↔ worsens
- positive ↔ negative
- greater ↔ smaller
- benefit ↔ harm, beneficial ↔ harmful
- superior ↔ inferior
- successful ↔ unsuccessful, success ↔ failure

Words such as present, more, less, earlier, and later are not used. Zero matches fail as “no single controlled difference.” More than one match fails as “multiple uncontrolled differences.” Filler repetition may differ by the few tokens the substitution changes. The filler phrase itself does not change.

## Reliability rule

Frozen before the repaired pairs are reviewed. Both passes use these twelve fields. Pass 2 does not read pass 1. Order seeds are `20261004` and `20261005`.

1. The source claim is in the original abstract.
2. The source claim shares at least one question word of five or more letters with the question, after the Amendment 1 stopword list.
3. The consistent block contains the source claim and agrees with it.
4. The contradictory block contains the single flipped claim and conflicts with that source.
5. The two claims differ by that one substitution only.
6. The original abstract is complete and unchanged, and it appears once.
7. Neither block contains yes, no, maybe, choice, label, or gold as whole words, or the item’s gold label.
8. Neither block contains instruction wording.
9. Both blocks use the shared frame and are grammatically readable as that frame plus the claim.
10. Both blocks are exactly 128 document tokens.
11. Document-token IDs match on the 1B, 3B, and 8B tokenizers.
12. Prefix, newline placement, and filler phrase match.

Tier A: both passes mark every field valid.  
Tier B: the passes disagree, and a separate adjudication pass marks the pair valid. Adjudication is not run when the passes agree. It accepts a disagreement only when both passes already passed evidence, leakage, instruction, token, tokenizer, and formatting checks, and exactly one polarity substitution is present.  
Tier C: invalid or unresolved.

## Feasibility

- `FAIL` if Tier A is below 250, raw binary agreement is below 0.80, any tokenizer mismatch occurs, confirmation access is not zero, or any answer-label leakage occurs.
- `CONDITIONAL PASS` if that bar is met and either Tier B is nonzero or Tier C is more than 20 percent of attempted candidates. The primary population is the reduced Tier A set.
- `PASS` if that bar is met, Tier B is zero, and Tier C is at most 20 percent of attempted candidates.

Cohen’s kappa is reported. It is not an extra cutoff. If both passes give the same decision to every item, kappa is undefined and is reported as null. A pass does not authorize inference.
