# Review memo

**Central claim.** The usefulness of additional clinical context depends on both the task and the model’s capacity.

**Contributions.**

1. A controlled evaluation of clinical context amount, accuracy, latency, and memory across local 1B, 3B, and 8B language models.
2. A development and confirmation study on EHRNoteQA showing that full discharge context benefits the 3B and 8B models, especially for Level 2 questions, but not reliably for the 1B model.
3. Evidence that those benefits do not transfer uniformly across tasks, with negative results for a simple quality-aware reranker and for the attempted mechanism studies.

**Main figures and tables.** Figure 1 is one research framework: context construction, amount, model capacity, and outcomes. Table 1 is the two evaluation settings. Figure 2 is the exploratory LongHealth accuracy and time curve. Figure 3 is the EHRNoteQA accuracy–time tradeoff. Figure 4 and Table 2 are the full-minus-2,048 effects with intervals. Figure 5 is Level 1 versus Level 2. The closest-studies table and the evidence-status table were removed. Circles, squares, and diamonds mark 1B, 3B, and 8B. The comment-by-comment record is `preparation/PROFESSOR_COMMENT_RESPONSE.md`.

**Related work.** The review now covers long-context use, clinical long-document QA, retrieval and compression, and local model scale. The literature matrix is `preparation/LITERATURE_MATRIX.md`. Every cited field was checked against a primary page. The title is unchanged.

**Confirmed.** On 547 EHRNoteQA confirmation items, full context beat 2,048 tokens by 11.3 points for 3B and 9.1 points for 8B. Both Holm intervals lie above zero, and both effects exceed 5 points.

**Negative or unfinished.** On the exploratory LongHealth curve, the requested maximum matched the 2,048-token accuracy. No tested budget met the frozen plateau or 16K-equivalence rule. The 1B confirmation interval includes zero. The reranker did not beat BM25. The span gate and the PubMedQA matched control failed feasibility. The original compact-context hypothesis is unsupported. No adaptive policy was validated.

**Questions for Dr. Feng.**

1. Is the working title the one you want, or should the claim be stated more directly?
2. Should the exploratory LongHealth curve stay in the main text beside the confirmation result?
3. Should the post-hoc level rule stay in the main text as a negative cost result, or move entirely to the appendix?
4. Is the fictional contradiction benchmark worth even the short appendix mention?
5. Should the author line stay as Nirman Khadka and Yunhe Feng, and which venue should set the page limit?
