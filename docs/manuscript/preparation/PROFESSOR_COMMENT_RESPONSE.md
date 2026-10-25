# Professor comment response

Revision of 24 October 2026 on `main`. No Overleaf comment was replied to or marked resolved. Scientific values were not recalculated.

The abstract links to `https://github.com/bugsnbytecoder/context-as-computation`. That repository is private. It must be made public before conference or journal submission. See `UNRESOLVED_DECISIONS.md`.

## 1. Research questions are not clearly demonstrated

Selected text: the abstract environment.

Comment: the research questions and their motivations are not clear.

Revision: the abstract now states the decision, the two settings, the two confirmed effects, and the task-and-capacity conclusion. The questions themselves are in the introduction, where there is room to say why each one is hard.

Location: Abstract; Introduction, the enumerated RQ1–RQ3.

Status: addressed.

## 2. Too many details in the abstract

Selected text: the budget-by-budget percentages through “The gain sat in Level 2 questions.”

Comment: the abstract should keep some detail and the key findings, not the full sequence.

Revision: the abstract keeps only the confirmed +11.3 and +9.1 point effects. The LongHealth budget list and the Level 2 wording were removed from the abstract.

Location: Abstract.

Status: addressed.

## 3. Add a GitHub link

Selected text: “The code is available here.”

Comment: add a GitHub link. Keep the repository private for now, and make it public at submission.

Revision: the abstract now links to the existing repository. The public-release step is recorded in the project notes and is not done yet, because the comment says to keep the repository private until submission.

Location: Abstract; `preparation/UNRESOLVED_DECISIONS.md`.

Status: partially addressed. The link is in the manuscript. Making the repository public is deferred until submission, as requested.

## 4. Strengthen the motivation

Selected text: the opening paragraph about a model on one machine.

Comment: the motivation can be enhanced.

Revision: the introduction now starts from the accuracy-versus-computation decision, including irrelevant or competing text and the cost of local inference.

Location: Introduction, first paragraph.

Status: addressed.

## 5. Specific model sizes hurt the general claim

Selected text: “a local 1B, 3B, or 8B model.”

Comment: naming those sizes in the broad motivation may overstate how general the result is.

Revision: the introduction uses “three locally deployed model scales,” “the stronger readers,” and “the smallest reader.” Exact names and parameter counts are in Methods and in the model-specific results.

Location: Introduction; Methods, “Models and decoding.”

Status: addressed.

## 6. Why the open questions are hard

Selected text: the paragraph beginning “What remains unresolved is the joint question.”

Comment: explain why the questions are hard and why other researchers did not answer them.

Revision: the introduction explains that task structure, capacity, and cost move together, and that prior work usually studies them separately.

Location: Introduction, second paragraph, and the sentence under each RQ.

Status: addressed.

## 7. Replace “pooled”

Selected text: “in two settings that were not pooled.”

Comment: replace “pooled” and “pool” throughout the manuscript.

Revision: the paper now says the settings are analyzed separately, reported separately, or not directly combined. A search of the manuscript source finds none of those words.

Location: Introduction, Methods, Results, and Discussion.

Status: addressed.

## 8. Cite EHRNoteQA at first mention

Selected text: “EHRNoteQA.”

Comment: add a citation.

Revision: the first introduction mention cites Kweon et al., now as the NeurIPS 2024 paper.

Location: Introduction, third paragraph.

Status: addressed.

## 9. Too many numbers in the introduction

Selected text: the findings paragraph that listed the confirmation effects and the LongHealth maximum.

Comment: state the key findings without a number list.

Revision: the introduction states the findings in plain language. The confirmed intervals and the budget accuracies are in Results, Figure 2, Figure 4, and Table 2.

Location: Introduction, third paragraph; Results 4.1 and 4.2.

Status: addressed.

## 10. Formulaic disclaimer

Selected text: “We do not claim a new system, a new benchmark, clinical validation, or a proven mechanism.”

Comment: the sentence reads as generated.

Revision: that sentence was deleted. The limits are stated in the Discussion and Limitations.

Location: Discussion; Limitations.

Status: addressed.

## 11. Opening paragraph for Related Work

Selected text: the Related Work heading and the first subsection.

Comment: add an opening paragraph.

Revision: Related Work now opens by explaining why the review is organized around the research questions.

Location: Related Work, first paragraph.

Status: addressed.

## 12. Why these subsections

Selected text: the same Related Work opening.

Comment: justify the four themes.

Revision: the opening paragraph maps long-context behavior to RQ1, clinical benchmarks to the two settings and RQ3, retrieval and compression to the negative reranker, and model scale to RQ2. All four subsections were kept because each has that role.

Location: Related Work, opening paragraph and Sections 2.1–2.4.

Status: addressed.

## 13. Closest-studies table

Selected text: the table caption beginning “Closest studies.”

Comment: the table looks generated. Delete it unless it is necessary.

Revision: the table was deleted. The useful contrasts, including MedAlign’s single hosted model and the difference between retrieved notes and linked summaries, are in the prose.

Location: Related Work, Sections 2.2 and 2.3.

Status: addressed.

## 14. “Unpooled” in Methods

Selected text: “unpooled.”

Comment: replace it with a clear word.

Revision: Methods says the two settings are analyzed separately because the context intervention is different.

Location: Study design and methods, opening paragraph.

Status: addressed.

## 15. Two paths in Figure 1

Selected text: “Two unpooled paths.”

Comment: two paths make the paper look like a course report.

Revision: Figure 1 was redrawn as one framework: construction, amount, capacity, and outcomes. The datasets are two evaluation settings inside that framework.

Location: Figure 1; Methods, opening paragraph.

Status: addressed.

## 16. What is MLX?

Selected text: “MLX.”

Comment: define it.

Revision: Methods defines MLX as the Apple-silicon inference framework used to run the quantized models.

Location: Methods, “Models and decoding.”

Status: addressed.

## 17. What is greedy decoding at temperature 0?

Selected text: “Decoding was greedy at temperature 0.”

Comment: explain the setting.

Revision: the next sentence says the model took the highest-probability token at each step and did not sample, so the same input produces the same continuation.

Location: Methods, “Models and decoding.”

Status: addressed.

## 18. What is Stage C?

Selected text: “Stage C.”

Comment: the label is undefined.

Revision: the main paper uses “LongHealth 16-patient evaluation” and says that curve is exploratory. The internal stage label was removed from the manuscript.

Location: Methods, “Context construction”; Results 4.1; Figure 2.

Status: addressed.

## 19. How is uncertainty interpreted?

Selected text: the “Outcomes and uncertainty” title.

Comment: is uncertainty only a mean and a standard deviation?

Revision: Methods says uncertainty is a paired bootstrap percentile interval for a difference, not the standard deviation of one accuracy. Figure captions state when a bar or point is an observed mean rather than an interval.

Location: Methods, “Outcomes and uncertainty”; Figures 2, 4, and 5.

Status: addressed.

## 20. What is Holm correction?

Selected text: “Holm correction uses family-wise alpha 0.05.”

Comment: explain it.

Revision: Methods says Holm correction controls the family-wise error rate across the two primary comparisons, the 3B and 8B effects, at 0.05.

Location: Methods, “Outcomes and uncertainty.”

Status: addressed.

## 21. Stage C in a results title

Selected text: the results title containing “Stage C.”

Comment: do not put an internal label in a subsection title.

Revision: the subsection is “Context amount and computational cost.”

Location: Results 4.1.

Status: addressed.

## 22. What does “Confirmation” mean in the table?

Selected text: “Confirmation 3B, full minus 2,048.”

Comment: the label is unclear.

Revision: the table says “EHRNoteQA held-out.” Methods defines confirmation as the 770 patients held out from protocol development. Figure 4 uses the same held-out label.

Location: Table 2; Methods, “Context construction”; Figure 4.

Status: addressed.

## 23. “The gain sat in”

Selected text: “gain sat in.”

Comment: the phrase is unclear.

Revision: the sentence is “The benefit was concentrated in Level 2 questions.”

Location: Results 4.3.

Status: addressed.

## 24. Too many Level 1 and Level 2 fractions

Selected text: the four raw fractions for the 3B and 8B models.

Comment: report the finding, not every count.

Revision: the subsection states that Level 1 changed little and Level 2 accounted for most of the improvement. The counts are in Appendix A.

Location: Results 4.3; Appendix A.

Status: addressed.

## 25. A results title is too long

Selected text: “The 1B model did not use the extra EHRNoteQA context reliably.”

Comment: the title is a sentence and is too long.

Revision: that material is in “Model capacity.”

Location: Results 4.2.

Status: addressed.

## 26. Another results title is a sentence

Selected text: “The reranker and the mechanism checks did not yield a general fix.”

Comment: do not use a sentence as a subsection title.

Revision: the subsection is “Retrieval and mechanism tests.”

Location: Results 4.4.

Status: addressed.

## 27. Evidence-status table

Selected text: the table caption beginning “Evidence status.”

Comment: the purpose is unclear and the table looks odd.

Revision: the table was deleted. The evidence boundary is stated in the results sentences, the Discussion, and the Limitations.

Location: Results 4.2 and 4.4; Discussion; Limitations.

Status: addressed.

## 28. The conclusion is one paragraph

Selected text: the one-paragraph conclusion.

Comment: make it a little longer than one paragraph.

Revision: the conclusion is three short paragraphs: the empirical result, the practical interpretation, and the open problem of an automatic policy.

Location: Conclusion.

Status: addressed.

## 29. Fix EHRNoteQA and MedAlign

Selected text: the bibliography command.

Comment: EHRNoteQA is NeurIPS 2024, with PhysioNet doi:10.13026/acga-ht95. MedAlign is AAAI 2024, doi:10.1609/aaai.v38i20.30205. Do not leave either as an arXiv-only citation.

Revision: both entries are conference papers. EHRNoteQA is Advances in Neural Information Processing Systems 37, pages 124575–124611, Datasets and Benchmarks Track, with the PhysioNet dataset DOI in the note. MedAlign is AAAI 2024, volume 38, number 20, pages 22021–22030. Authors, pages, and DOIs were checked against the NeurIPS abstract page, Crossref, and the AAAI proceedings page.

Location: `references.bib`; References in the compiled PDF.

Status: addressed.
