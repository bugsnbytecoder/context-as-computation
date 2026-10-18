#!/usr/bin/env python3
"""Guarded EHRNoteQA context-amount runner. Execution is closed."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cac.ehrnoteqa_context_protocol import AuthorizationError, assert_inference_closed  # noqa: E402

CONFIG = ROOT / "configs" / "ehrnoteqa_context_amount_authorization_v1.json"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--config", type=Path, default=CONFIG)
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    assert_inference_closed(config)
    if args.execute:
        raise AuthorizationError("stage E1 is not authorized")
    print("EHRNOTEQA_CONTEXT_AMOUNT closed", config["status"], flush=True)


if __name__ == "__main__":
    main()
