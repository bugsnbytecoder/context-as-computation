#!/usr/bin/env python3
"""Generate the 44 blinded performance-drop review cards. No inference. No annotation."""

from __future__ import annotations

import json

from cac.performance_drop_packet import generate_card_packet


def main() -> int:
    payload = generate_card_packet()
    print(json.dumps(payload, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
