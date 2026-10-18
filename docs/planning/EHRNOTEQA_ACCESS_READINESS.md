# EHRNoteQA access readiness

**Date:** 2026-09-27  
**Status:** checklist only. No account, training, agreement, or download was started.

Official pages opened on this date:

- https://physionet.org/content/ehr-notes-qa-llms/1.0.1/
- https://physionet.org/content/ehr-notes-qa-llms/view-dua/1.0.1/
- https://physionet.org/about/citi-course/
- https://physionet.org/about/faqs/
- https://physionet.org/news/post/llm-responsible-use/
- Official GitHub link cited by PhysioNet: https://github.com/ji-youn-kim/EHRNoteQA

## Verified dataset facts

PhysioNet version 1.0.1, published 26 June 2024. DOI https://doi.org/10.13026/acga-ht95. Authors on that page: Sunjun Kweon, Jiyoun Kim, Heeyoung Kwak, Dongchul Cha, Hangyul Yoon, Kwang Hyun Kim, Jeewon Yang, Seunghyun Won, and Edward Choi.

The page states 962 questions and 962 distinct patients. The listed JSON fields are category, note count, patient identifier, reviewer code, question, choices A through E, and the correct letter. No evidence-span field is listed. One question per patient.

The methods section says Level 1 is up to 3,000 tokens and Level 2 is 3,000 to 7,000 tokens, after a whitespace reduction. A later sentence on the same page says Level 1 (4k tokens) and Level 2 (8k tokens). Both sentences are official and they do not match. The post-access gate must measure length with the study tokenizer. The earlier audit used the methods sentence. That sentence remains the construction description. The 4k/8k sentence is an additional, conflicting label and is not a reason to freeze an 8,192-token budget.

The abstract says eight topics. The category table lists ten categories. That discrepancy is recorded and not resolved here.

Notes are not in the EHRNoteQA file. The page says they come from MIMIC-IV discharge summaries and points to MIMIC-IV-Note version 2.2, DOI https://doi.org/10.13026/1n74-ne17. The note file needs its own access check. This task did not open that project page beyond the citation.

License: PhysioNet Credentialed Health Data License 1.5.0. Agreement: PhysioNet Credentialed Health Data Use Agreement 1.5.0. Required training named on the project page: CITI Data or Specimens Only Research.

## Checklist for Nirman

1. **PhysioNet account.** Create it yourself at PhysioNet. An academic email or ORCID can shorten review, according to the official FAQ.
2. **Credentialed-user status.** Finish the credentialing profile at https://physionet.org/settings/profile/. Approval often takes several business days and can take longer. If it stays pending for more than a week, a reference may have mail from credentialing@physionet.org.
3. **CITI course.** Use the CITI Program course “Data or Specimens Only Research.” Affiliate as “Massachusetts Institute of Technology Affiliates,” which PhysioNet says is free and does not require an MIT address. Also complete the Conflicts of Interest module as the CITI instructions require. Upload the training report, not the completion certificate, to PhysioNet.
4. **Identity.** The pages opened here require an account, an institutional email where possible, and a reference who may be asked to respond. They do not describe a government-ID upload. Do not send identification to anyone except the official PhysioNet flow.
5. **Data-use agreement.** After credentialing, sign the EHRNoteQA agreement yourself. Also confirm whether MIMIC-IV-Note version 2.2 requires a separate signature before the discharge file can be downloaded. The ten DUA duties are on the view-dua page, including no re-identification, no sharing of access, secure storage, research-only use, and continued duties after termination.
6. **Approval process.** Credentialing and CITI approval come first. The project DUA is signed after that. There is no expedite beyond an academic email or ORCID.
7. **Access page.** https://physionet.org/content/ehr-notes-qa-llms/1.0.1/
8. **Redistribution.** The DUA forbids sharing access. The FAQ says each person needs individual rights and that team sharing is not allowed. Individual clinical notes must not be published as examples.
9. **Cloud services.** The 24 September 2025 PhysioNet notice says the DUA prohibits sending credentialed data through APIs or online platforms. Local models are strongly recommended. If a cloud service’s retention cannot be verified, do not use it. This project additionally forbids sending clinical text to a cloud model.
10. **Local storage.** The DUA requires reasonable physical and electronic security. Keep files outside git. Do not copy them into chat, logs, or the workbook.
11. **Citation.** Use the PhysioNet citation for version 1.0.1, DOI 10.13026/acga-ht95, and cite MIMIC-IV-Note if the notes are used.
12. **Advisor or institution.** PhysioNet does not say an advisor must sign. This project still requires Dr. Feng’s approval before a scope change. Whether the university requires an IRB determination is not answered on the PhysioNet pages. Ask the advisor.
13. **What this agent must not do.** Create the account, take CITI, upload identification, name a reference, accept the agreement, or request the files.

Access is not granted by this checklist.
