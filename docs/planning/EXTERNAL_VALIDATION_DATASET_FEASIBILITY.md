# External validation dataset feasibility

**Access date:** 2026-09-27  
**Search type:** metadata only  
**Machine matrix:** `docs/planning/dataset_candidate_matrix.json`

This is not a new literature review. Existing project records already rejected further LongHealth splits, including official Tasks 2 and 3, as an untouched population. The search looked for a different dataset that could supply new patients and at least one unresolved claim.

No patient records were downloaded. No data-use agreement was accepted. No credentialed account was created.

## Why LongHealth cannot confirm the open claims

The local benchmark has 20 patients and 400 five-choice questions. Question indices 0–9 were used in the context-budget sweeps. Indices 10–19 were scored in the quality-aware evaluation and again as a secondary RQ3 slice. Official Tasks 2 and 3 reuse the same questions under a different document design. There is no unused patient and no unused question.

## Candidates

| Dataset | Patients / items | Task fit | Access | Recommendation |
|---|---|---|---|---|
| LongHealth | 20 / 400 | Exact current task | Already used | not viable |
| EHRNoteQA | 962 / 962 | Multiple choice on discharge summaries | PhysioNet credentialed license 1.5.0 | conditionally viable |
| MedAlign | 275 records / 983 instructions | Instruction following; 303 reference responses | Stanford Redivis DUA | not viable |
| emrQA | patient count not stated / 1,957,835 QA pairs | Extractive template questions | n2c2 agreement | not viable |
| RadQA | 100 / 3,074 questions | Span answers on radiology reports | PhysioNet credentialed license 1.5.0 | not viable |

### EHRNoteQA

Official pages opened: the NeurIPS 2024 paper PDF, PhysioNet version 1.0.1, and the official GitHub README. Peer reviewed. Authors: Sunjun Kweon, Jiyoun Kim, Heeyoung Kwak, Dongchul Cha, Hangyul Yoon, Kwanghyun Kim, Jeewon Yang, Seunghyun Won, and Edward Choi. Dataset DOI stated by the paper: https://doi.org/10.13026/acga-ht95. arXiv: 2402.16040.

The PhysioNet 1.0.1 page, reopened later on 2026-09-27, confirms 962 clinician-reviewed questions, one for each of 962 patients. The listed file fields are a level, a note count, a patient key, a reviewer code, the question, five choices, and a correct letter. No evidence-span field is listed. Some patients have one discharge summary. Others have two or three. The methods section says Level 1 is up to 3,000 tokens and Level 2 is 3,000 to 7,000 tokens. A later sentence on the same page says Level 1 (4k tokens) and Level 2 (8k tokens). Those official sentences conflict. Multiple-choice and open-ended formats both exist. Gold evidence spans were not in the schema.

The files use the PhysioNet Credentialed Health Data License 1.5.0. Download requires the matching data-use agreement and CITI training. The notes themselves come from MIMIC-IV-Note. This is not an open download. Local scoring is allowed only after that access, and the notes must not be sent to a cloud model.

This can support a later protocol for new-patient multiple-choice accuracy and a model-scale comparison. It does not by itself supply an 8,192-token nested budget for every patient, an assigned corruption experiment, evidence-span recall, or a dynamic memory policy. One question per patient means a patient cluster contains one item.

**Recommendation: conditionally viable.** The condition is advisor approval, completed credentialing, and a new protocol that states which claim is being tested. This audit does not authorize the download.

### MedAlign

Official pages opened: the project GitHub, the Stanford Redivis dataset page, and the dataset-access page. Peer reviewed at AAAI 2024. DOI: https://doi.org/10.1609/aaai.v38i20.30205. The Redivis page lists 983 instructions, 275 longitudinal EHRs, and reference responses for 303 instructions, version 1.3, dataset DOI https://doi.org/10.57761/5b7c-pm72. Access requires a verified institutional email, an encryption attestation, the MedAlign Data Set License 1.0, a research description, and CITI training.

The task is instruction following. It does not provide a deterministic gold answer for the current accuracy endpoint.

**Recommendation: not viable** for the unresolved claims in this project.

### emrQA

Official pages opened: the dataset GitHub README and the project homepage. The paper is an arXiv preprint, 1809.00732. The README table lists 1,957,835 question-answer pairs and 2,425 clinical notes across i2b2 challenges. A patient count was not stated. Access is through the n2c2 portal after an agreement. Answers are evidence text and logical forms generated from templates.

Using emrQA would replace the multiple-choice context-budget question with extractive QA.

**Recommendation: not viable.**

### RadQA

Official pages opened: the LREC 2022 paper and the PhysioNet 1.0.0 page. Authors: Sarvesh Soni, Meghana Gudala, Atieh Pajouhi, and Kirk Roberts. DOI: https://doi.org/10.13026/ckkp-6y19. The paper reports 3,074 questions, 1,009 radiology reports, and 100 patients, with physician-marked answer spans. Access is credentialed under PhysioNet License 1.5.0.

The documents are single reports. The score is span overlap. That design does not test the long-note budget claim.

**Recommendation: not viable.**

## Decision

No candidate is ready for a protocol today. EHRNoteQA is the only dataset that is both independent and close enough to the current multiple-choice question to deserve an access request. It still needs Dr. Feng's approval, credentialed access, and a written protocol before any file is downloaded.

If that access is declined or the notes prove too short for the intended budgets, the honest alternatives are to write the current LongHealth work as an exploratory study, or to treat external validation as future work. A weak dataset should not be forced into the project.

New inference is not justified now.
