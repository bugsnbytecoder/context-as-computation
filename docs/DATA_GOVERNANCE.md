# Data governance

- **LongHealth** is fictional but restricted. Do not publish benchmark examples. Do not use it as training data. Do not paste question or note text into Zotero or public reports.
- **MIMIC / n2c2 / PHI** stay outside Git (`data/external/`, gitignored) and must never go to Groq or other public APIs.
- Dataset path is `configs/longhealth.json`, not hardcoded in algorithms.
- Dev split seed `20260912`: `patient_02`, `patient_04`, `patient_07`, `patient_14`. The other 16 patients are reserved.
- Local clone: `inspection/LongHealth/data/benchmark_v5.json` at `479922279ce8fa528fe2cd87d854c6a2f8365d21` (gitignored).
