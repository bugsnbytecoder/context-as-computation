# Human review instructions — local blinded annotation interface

Human review is authorized for Nirman Khadka only. The interface **does not assign labels**. Annotation ingestion remains unauthorized.

## Launch

From `Context_as_Computation/`:

```bash
python scripts/run_performance_drop_review.py
```

This starts a local server on `127.0.0.1` and opens the default browser when practical. Use `--no-browser` if you want to paste the printed `local_url` yourself.

## How to review

1. Work one card at a time. Question and unmarked A–E choices stay at the top. Context Block A and Context Block B are separate panels.
2. For every codebook category choose `present`, `absent`, `uncertain`, or `not_applicable`.
3. Choose exactly one **primary** category. A primary is valid only when that category is marked `present`. Optional secondary categories must also be `present`.
4. Set overall `uncertain` to `true` or `false`. Notes are optional.
5. The interface autosaves your selections into the protected annotation CSV after each change.
6. Use Previous, Next, jump, and the card list to move around. Resume continues from the last card.
7. Use **Validate Review** to see remaining card-ID errors.
8. Use **Finish Human Review** only after you have personally reviewed all 44 cards. Confirm that you did not use a hidden identity file or external AI to assign labels.

## Do not

- Upload the packet, CSV, notes, questions, choices, or context
- Open LongHealth, run inference, or load a model
- Ask an AI system to label cards
- Commit protected review files

The codebook is `docs/protocols/PERFORMANCE_DROP_ANNOTATION_CODEBOOK_v1.md`.
