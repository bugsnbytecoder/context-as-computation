# Local interactive blinded annotation interface

**Date:** 2026-09-16  
**Starting commit:** `e0a787a34a0178452045ffe372be8d431a496bd1`  
**Status:** `performance_drop_human_annotation_authorized_pending_nirman`

Adds a private `127.0.0.1` review interface that displays the 44 blinded cards and writes Nirman’s own selections to the protected annotation CSV. The interface does not generate, recommend, or prefill labels. Development and tests used synthetic fixtures only. The real packet was not opened by the implementation agent.

Launch from `Context_as_Computation/`:

```bash
python scripts/run_performance_drop_review.py
```

Ingestion remains unauthorized. No inference. Live Zotero API not retried (HTTP 401).
