#!/usr/bin/env python3
"""Check local research environment without printing secrets."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cac.secrets import env_availability  # noqa: E402


def main() -> int:
    gi = (ROOT / ".gitignore").read_text()
    example = (ROOT / ".env.example").read_text().strip()
    report = {
        "python": sys.version.split()[0],
        "gitignore_has_env": ".env" in gi,
        "env_example_empty": example == "GROQ_API_KEY=",
        "groq_key_present": env_availability()["GROQ_API_KEY"],
        "git": (ROOT / ".git").exists(),
    }
    print(json.dumps(report, indent=2))
    return 0 if report["gitignore_has_env"] and report["env_example_empty"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
