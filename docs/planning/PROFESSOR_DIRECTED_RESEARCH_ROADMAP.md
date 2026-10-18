# Professor-directed research roadmap

**Date:** 2026-09-27  
**Direction:** explanation and generalization.  
**Protocol:** `docs/protocols/EXPLANATION_AND_GENERALIZATION_PROTOCOL_DRAFT_v1.md`  
**This roadmap does not start Stage 1.**

On 2026-09-27 the Llama 3.1 8B synthetic feasibility gate verified official access and pinned revision `0e9e39f249a16976918f6564b8830bc894c89659`. Download and measurement did not start because the Mac was on battery power. Stage 1 is still not complete.

## Why this order

Explanation has to come before another selector. The tested reranker failed, and the qualitative codes are not causes. A new retrieval rule that is not tied to a supported factor would repeat that failure.

Generalization across models needs one larger model whose memory fit is still unmeasured. Generalization across datasets needs access that Nirman has not requested. Those two checks are Stage 1 because they can stop the plan before any clinical run.

An oracle check comes before a strong retrieval claim because the Research Journey Plan requires it, and because the existing span annotations are not established as sufficient.

## Stages

### Stage 1 — access and feasibility

Nirman may complete PhysioNet credentialing. The metadata gate then measures note length without saving question text. A separate synthetic test may measure the 8B-class model on invented text. No clinical inference.

**Stop** if access is not granted, or if the notes cannot support a short-versus-long contrast, or if the larger model does not fit in 16 GB on synthetic prompts.

### Stage 2 — oracle and benchmark validation

Review about 30 to 50 items. Confirm the gold answer and whether the annotated span is sufficient. Run the eight oracle conditions only under a new authorization. LongHealth items are not an untouched population; any LongHealth oracle result stays exploratory unless the evidence review is itself the claim.

**Stop** if fewer than 30 items have sufficient evidence.

### Stage 3 — explanation pilot

On that validated subset, apply the frozen factors that are not blocked. Include a length-matched control. Use 1B, 3B, and the selected larger model only if Stage 1 passed.

**Stop** if the control cannot be built, or if the pilot cannot separate length from composition.

### Stage 4 — cross-model experiment

Repeat the frozen factors on the same items and the same contexts. Add latency and peak memory. Do not retune intensities after seeing the pilot.

### Stage 5 — cross-dataset generalization

Apply the prespecified short-versus-long contrast, and any factor the metadata gate says can be built, to the independent dataset. Do not edit the LongHealth results. Do not choose the reported pattern after seeing the external outcomes.

### Stage 6 — selector and device budget

Only if a factor shows a paired accuracy change against its length-matched control. Design a selector around that factor. Compare a fixed budget with a budget that changes when memory or latency headroom changes. Do not revive the failed reranker unchanged.

## RQ mapping

| Question | Evidence now | What the new direction adds | Still missing | Next experiment | Data | Models | Authorization | Compute | Stop |
|---|---|---|---|---|---|---|---|---|---|
| RQ1 | Length curves; flip codes are associations | Controlled factors instead of one long-versus-short contrast | Assigned irrelevance, redundancy, position, dispersion, lure; dates for staleness; verified contradictions | Stage 3 pilot | Validated base items; later an independent set | 1B, 3B, then the larger model | Separate | Planning only: the saved 3B 8192-token calls took on the order of 40 seconds of model time each on the timing subset. A 40-item pilot with several conditions and three models is hours, not a new measurement | Stop if length and composition cannot be separated |
| RQ2 | Reranker did not beat BM25 | No new selector until a mechanism is supported | A selector whose parts match a supported factor, plus matched baselines | Stage 6, only after Stage 3 | Same validated items | Same set | Separate | Not estimated | Do not start if no factor is supported |
| RQ3 | Exploratory 1B versus 3B on used questions | A larger model and an independent dataset, plus a gap-closed definition that is not yet calculated | Substantially larger model, frozen margin, untouched patients | Stages 1, 4, and 5 | EHRNoteQA after access; LongHealth remains exploratory | 1B, 3B, Llama 3.1 8B Instruct if the feasibility test passes | Separate, including license acceptance | 8B memory is an estimate only | Stop if the 8B model does not fit or the margin is not frozen first |
| RQ4 | Resource curves on one laptop | Still not a dynamic policy | A second resource setting and a fixed-versus-dynamic comparison | Stage 6 | Whatever set Stage 5 used | The model that fits the device | Separate | Not estimated | Do not start before explanatory evidence |

## Decision gates

Gates 3, 4, 5, 6, and 7 are unchanged in status. The draft adds procedures. It does not add evidence.
