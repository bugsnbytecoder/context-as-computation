from __future__ import annotations

import os
import re
from typing import Any

SECRET_ENV_NAMES = frozenset(
    {
        "GROQ_API_KEY",
        "API_KEY",
        "OPENAI_API_KEY",
        "HF_TOKEN",
        "HUGGING_FACE_HUB_TOKEN",
    }
)
_KEY_RE = re.compile(r"(GROQ_API_KEY|API_KEY|SECRET|TOKEN|PASSWORD)\s*[:=]\s*\S+", re.I)
_GSK_RE = re.compile(r"gsk_[A-Za-z0-9]+")


def env_availability(names: tuple[str, ...] = ("GROQ_API_KEY",)) -> dict[str, bool]:
    """Boolean presence only. Never returns values."""
    return {name: bool(os.environ.get(name)) for name in names}


def redact_text(text: str | None) -> str:
    if not text:
        return ""
    out = _GSK_RE.sub("<redacted>", text)
    out = _KEY_RE.sub(lambda m: f"{m.group(1)}=<redacted>", out)
    return out


def redact(obj: Any, key: str | None = None) -> Any:
    if key and key.upper() in SECRET_ENV_NAMES:
        if isinstance(obj, bool) or obj is None:
            return obj
        if obj == "":
            return obj
        return "<redacted>"
    if isinstance(obj, dict):
        return {k: redact(v, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact(v, key) for v in obj]
    if isinstance(obj, str):
        return redact_text(obj)
    return obj
