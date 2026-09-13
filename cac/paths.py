from __future__ import annotations

from pathlib import Path


def project_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "pyproject.toml").exists() and (parent / "cac" / "__init__.py").exists():
            return parent
    raise RuntimeError("Could not locate Context_as_Computation project root")
