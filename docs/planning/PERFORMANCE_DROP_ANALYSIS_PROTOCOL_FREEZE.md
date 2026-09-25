# Performance-Drop Analysis Protocol Freeze v1 (planning only)

**Date:** 2026-09-16  
**Status:** `frozen_pending_analysis_authorization`  
**Starting commit:** `9fd487f4ddbddb7e5f671ac23b974bc26d66de40`  
**Analysis executed:** no  
**Protected Stage B/C artifacts opened:** no  
**LongHealth opened:** no  
**Model loaded:** no  
**Inference:** no  
**Tasks 2/3:** not accessed  

Professor direction: investigate why the performance drop to obtain signals for retrieving high-quality data.

This freeze defines analysis rules for already-generated outputs from a custom nested-BM25 context-budget experiment based on LongHealth’s same-patient Task 1 setting, using question indices 0–9 from each of 20 patients. It is not the complete official LongHealth Task 1 benchmark.

Population: Stage B 4 patients / 40 questions; Stage C 16 patients / 160 questions; optional pooled 20-patient view approved only as exploratory/descriptive.

Primary transition: 4096→8192. P_0 kept separate. Added-context unit is the newly appended nested prefix interval.

Live Zotero API was not retried (existing HTTP 401 administrative issue). Local note draft: `docs/planning/zotero_performance_drop_protocol_v1_note.md`.

Expected next task: written authorization for Existing-Run Performance-Drop Diagnostic Analysis on already-generated protected Stage B/C artifacts only. No new inference, no new LongHealth questions, no Tasks 2/3.
