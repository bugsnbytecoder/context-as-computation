# Performance-drop card-sampling amendment 1 (planning only)

**Date:** 2026-09-16  
**Starting commit:** `05558a0b34d3850a98d9012179dda193c47ac80c`  
**Protected artifacts opened:** no  
**LongHealth opened:** no  
**Cards with protected content created:** no  

Freezes the first human-review packet at 44 cards: census of 17 primary 4096→8192 correct→incorrect cases, census of 10 reverse flips, and 17 matched stable-correct controls (same-stage, same-patient when possible, then supporting-document distance, tertiles, seed `20260916`). Stable-unsuccessful cases are not carded. Question-field extraction remains unauthorized.

Live Zotero API not retried (HTTP 401 administrative).
