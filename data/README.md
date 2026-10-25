# Data

Split records for the research package. Clinical note text is not stored here. See the [root README](../../README.md) for the data-access statement.

| Path | Contents |
|---|---|
| `manifests/dev_reserved_split.json` | Committed LongHealth patient split. Development patients and the other 16 patients are listed by benchmark identifier. No note text. |
| `external/` | Gitignored. Local dataset files, if obtained independently, stay here. |
| `processed/` | Gitignored. Local derived tables stay here. |

The LongHealth path used by the package is set in `configs/longhealth.json`. EHRNoteQA and MIMIC-IV-Note are not included and are not downloaded by this repository.
