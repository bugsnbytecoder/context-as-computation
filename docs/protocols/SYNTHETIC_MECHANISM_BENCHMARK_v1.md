# Synthetic mechanism benchmark, version 1

**Status:** complete, execution closed. The rules below are the pre-inference freeze. The outcome section was added after analysis.

This is a controlled synthetic, nonclinical benchmark. It does not reopen the closed LongHealth candidate-span oracle or the closed 20-item verified-evidence pilot. It does not test clinical generalization, a retrieval method, a selector, or dynamic edge adaptation.

## Sources

Design ideas, not copied code:

- Hsieh et al., RULER, arXiv:2404.06654, https://arxiv.org/abs/2404.06654. Configurable synthetic retrieval, tracing, and aggregation.
- Liu et al., Lost in the Middle, TACL 2024, 12:157–173, https://aclanthology.org/2024.tacl-1.9/. Controlled evidence position.
- Modarressi et al., NoLiMa, ICML 2025, arXiv:2502.05167, https://arxiv.org/abs/2502.05167. Less reliance on copying the answer string into the question.

The questions name the entity and the attribute. They do not contain the gold answer text. They do not require outside knowledge, so they do not use NoLiMa's latent world-knowledge links.

## Population

Seed `20260930`. Sixty items from programmatic templates: 20 single-fact, 20 temporal latest-state, and 20 two-evidence sums. Gold letters are balanced at 12 each. A symbolic validator recomputes every gold letter from the structured facts. Fictional `yard` identifiers only.

## Conditions

Neutral length is nested: 1,024, then 4,096, then 8,192, with the first evidence sentence starting at token 128.

At 4,096 tokens, irrelevance, redundancy, contradiction, and lexical lure keep that evidence position and change only the named filler. Contradiction adds a side note. Every question states that the registry outranks the side note.

Early, middle, and late use the same 4,096 tokens as each other. Early starts before 5 percent of the document. The middle evidence midpoint stays between 45 and 55 percent. Late evidence ends after 95 percent, with one trailing filler token.

Staleness is temporal items only. Dispersion is two-evidence items only, with the same tokens as the 4,096 neutral document and a gap of at least 2,048 tokens.

The matrix is 640 item-conditions and 1,920 calls. It is not expanded after outcomes.

## Models and decoding

Llama 3.2 1B Instruct `9213176726f574b556790deb65791e0c5aa438b6`, Llama 3.2 3B Instruct `0cb88a4f764b7a12671c53f0838cd831a0843b95`, and Llama 3.1 8B Instruct `0e9e39f249a16976918f6564b8830bc894c89659`. Existing local MLX 4-bit weights only. Official chat templates, tools off, date `26 Jul 2024`, greedy decoding, temperature 0, no sampling, 64 new tokens.

## Analysis freeze

Paired item differences. Bootstrap seed `20260930`, 10,000 resamples, with a per-contrast seed derived from that seed. Invalid parses count as incorrect. Holm correction is inside each family across its model-by-contrast pairs. Corrected intervals use a Bonferroni tail within that family.

Families: length (1K vs 4K, 4K vs 8K, 1K vs 8K); composition at 4K against the neutral 4K document; position (middle vs early, late vs middle, late vs early); task-specific (staleness vs temporal neutral, dispersion vs concentrated); cross-model interaction of the 8B effect minus the 1B effect for the 8K-vs-1K, contradiction, late-vs-early, staleness, and dispersion contrasts.

A supported mechanism needs isolation, at least a 10-point paired change, a corrected interval that excludes zero, a change that is not only invalid parsing, the same direction in at least two models, and at least three items moving that way in those models. Otherwise the label is exploratory or no reliable signal.

## Timing

Separate from accuracy. Items SF01, SF02, TM01, CP01, and CP02. Conditions: 1K clean, 4K neutral, 8K neutral, and contradiction. Two discarded warm-ups and three measured repeats. No accuracy-call reuse.

## Reproducibility

From `Context_as_Computation`, with the local MLX weights present, run `python scripts/synthetic_mechanism_benchmark.py`. The same seed rebuilds the items. Completed call files are reused only when their identity hash matches. No clinical data file is read.

## Permissions

Execution is limited to this benchmark. No clinical file, Task 2, Task 3, EHRNoteQA, MIMIC, cloud call, or new download is authorized. After the recorded outcome, inference and scientific execution are closed.

## Outcome

Recorded after the 1,920 accuracy calls and the separate timing pass. Packet identity `39facc521e7a39d618513b81fd5632114df9662f309e1bf9599fe25b2c8ec8e4`. Pre-inference protocol hash `1add0364780015bc2cc01cafedea3f59bbdc88ae2d651865ac3d61311e6d765d`. Pre-inference config hash `c62358dd6456a6ba758c6768664ac1e255e04395f11ec19826e2733aa13486d4`.

Under the frozen signal rule, contradiction versus the 4,096-token neutral document is supported, and staleness versus the temporal neutral document is supported. Both supported effects are in the 3B and 8B models. The 1B model does not show those effects. Length from 8,192 to 1,024 tokens has no reliable signal. The other contrasts are exploratory. This is a synthetic nonclinical result. It does not explain the closed LongHealth pilot and it does not authorize a selector or another dataset.
