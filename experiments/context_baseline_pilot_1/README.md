# LongHealth development BM25 pilot

Recorded development run on the same 40 LongHealth items used for the first Qwen2.5-1.5B comparison. The reader was `mlx-community/Qwen2.5-1.5B-Instruct-4bit`, revision `8b403126fc14f14cfc99bb4cfa72ecbc129ea677`.

LongHealth does not provide a BM25 implementation. This pilot ranks same-patient 256-token chunks with Okapi BM25 (`k1=1.5`, `b=0.75`). The query is the question text. Chunk overlap is 32 tokens. Repository document order is `text_0`, `text_1`, and so on. It is not a validated chronological order.

## Files

| Path | Role |
|---|---|
| `src/` | Pilot source, including `run_pilot.py` |
| `configs/pilot1.json` | Pilot configuration |
| `splits/dev_reserved_split.json` | Patient split used by the pilot |
| `manifests/` | Item and document-order manifests |
| `results/aggregate.json` | Recorded aggregate output |
| `logs/warmup.json` | Recorded warmup log |

`results/aggregate.json` and `logs/warmup.json` are outputs from the recorded run.

## Rerun

`src/run_pilot.py` imports code from `experiments/oracle_gate_1_qwen25_1p5b/src/` and reads the local LongHealth checkout. That checkout is not in the repository. The public test suite does not run this pilot. Do not commit benchmark text, and do not send it to an external service.

Inference in the recorded run was local MLX. A remote generation API was not used. The policy note is [`docs/GROQ_USAGE_POLICY.md`](../../docs/GROQ_USAGE_POLICY.md).
