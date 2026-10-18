"""Launch the local evidence-sufficiency review. Offline after the packet exists."""

from __future__ import annotations

import argparse
from pathlib import Path

from cac.evidence_sufficiency_server import serve

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "artifacts" / "oracle_evidence_review"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--packet-dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    serve(args.packet_dir, "127.0.0.1", args.port)


if __name__ == "__main__":
    main()
