# Data locations

Do not commit restricted clinical datasets.

- `manifests/` — committed split and item ID lists without clinical note text
- `external/` — local pointers to LongHealth, future MIMIC/n2c2 (gitignored)
- `processed/` — derived tables (gitignored)

Configure paths in `configs/datasets/`. Never hardcode PHI paths into source.
