# Performance-drop 44-card blinded packet generation

**Date:** 2026-09-16  
**Starting commit:** `3a52929480cf0d80a8ceaf1b0bec3f6eed32b537`  
**Authorization:** single-use, Nirman Khadka, packet generation only  
**Status after closeout:** `performance_drop_cards_generated_pending_nirman_review`

Generated exactly 44 blinded cards (17 primary, 10 reverse-flip, 17 same-patient stable-correct matches, 0 same-patient fallbacks, 0 stable-unsuccessful). Seed `20260916`. Field-isolated extraction of the six allowed question fields succeeded. Context Block A/B taken from saved 4096 and 4096→8192 nested prefixes. No annotation, no labels, no model load, no inference, questions 10–19 not requested, Tasks 2/3 closed.

The review packet is local and gitignored. Open `review.html` from the packet folder in a browser and record labels only in `annotation_form.csv` in that same folder. Do not commit the packet, mapping, or completed labels with protected text.
