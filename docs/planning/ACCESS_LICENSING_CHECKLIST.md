# Access and licensing checklist

**Date:** 2026-09-30. Nothing in this list was signed, downloaded, or stored as a credential.

## EHRNoteQA and MIMIC-IV-Note

Each user completes these steps under that user's own PhysioNet account. A shared login or a copied data directory does not meet the PhysioNet rule that each user obtains access.

1. Create or use a PhysioNet account and submit identity details on the credentialing page.
2. Complete CITI “Data or Specimens Only Research” and submit the completion report on the PhysioNet training page.
3. After both are accepted, sign the Data Use Agreement 1.5.0 on the EHRNoteQA v1.0.1 project page.
4. Sign the same class of agreement for MIMIC-IV-Note v2.2. The questions do not include the discharge-summary text.
5. Keep the files outside git. Do not paste notes, questions, or identifiers into chat, the workbook, or Zotero.
6. Do not send the notes to a cloud model. Local inference is a later protocol, not this audit.
7. Before any budget is frozen, run the metadata gate. The public page gives both “up to 3,000 / 3,000 to 7,000 tokens” and “Level 1 (4k) / Level 2 (8k).” Those sentences disagree, so the token histogram decides whether a shared 1,024 to 8,192 grid is even meaningful.

## Public sets, not downloaded here

- PubMedQA: MIT license on the GitHub repository. Expert set is the only set this roadmap uses.
- MedMCQA: MIT badge on the GitHub README. Test labels are withheld. Optional only, and not the hidden test.
- MedQA: the paper describes a fair-use alteration of exam items. A software license was not stated on the pages opened. Not the next download.

## Sets that need a different agreement

- MedAlign: Stanford Redivis, institutional email, CITI, MedAlign Data Set License 1.0. Wrong endpoint for this study.
- emrQA: n2c2 agreement. Extractive task.
- RadQA: PhysioNet credentialed License 1.5.0. Span task on radiology reports.

## Already used

LongHealth is local and already fully scored. No further LongHealth access is part of this checklist.
