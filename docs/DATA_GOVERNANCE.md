# Data governance

- **LongHealth** is fictional but restricted. Do not publish benchmark examples. Do not use it as training data. Do not paste question or note text into Zotero or public reports.
- **MIMIC / n2c2 / PHI** stay outside Git (`data/external/`, gitignored) and must never go to Groq or other public APIs.
- Dataset path is `configs/longhealth.json`, not hardcoded in algorithms.
- Dev split seed `20260912`: `patient_02`, `patient_04`, `patient_07`, `patient_14`. The other 16 patients are reserved.
- Local clone: `inspection/LongHealth/data/benchmark_v5.json` at `479922279ce8fa528fe2cd87d854c6a2f8365d21` (gitignored).
- Reserved benchmark payloads may be opened only after `unlock_reserved_execution` returns a sealed `ReservedExecutionContext`. Ordinary `LongHealthAdapter.load` remains development-only. Do not open `benchmark_v5.json` or `answer_locations.csv` from tests, imports, `--help`, readiness, or unauthorized `execute-reserved`.
- The production reader loads only the two pinned local MLX revisions. It must not call Groq or any other remote generation API.
- Canonical span-oracle context is built from CSV exclusive offsets only. JSON is not an alternate construction path.
- Item-level predictions, selected contexts, and reserved note text stay local and gitignored. Do not commit them. Do not paste them into Zotero or the workbook.
- After reserved unblinding, do not change evaluation code to chase a result. Defects that would alter the scientific procedure require a documented stop, not a silent patch.
