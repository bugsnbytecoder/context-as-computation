#!/usr/bin/env python3
"""Local blinded annotation interface. Does not assign labels. No inference."""

from __future__ import annotations

import argparse
import webbrowser

from cac.performance_drop_protocol import assert_performance_drop_human_review_allowed
from cac.performance_drop_review import open_review_session
from cac.performance_drop_review_server import local_url, serve_review
from cac.paths import project_root


def main() -> int:
    parser = argparse.ArgumentParser(description="Start the local blinded review interface.")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    exe = assert_performance_drop_human_review_allowed()
    if exe.get("execute_inference") or exe.get("load_model"):
        raise SystemExit("inference remains unauthorized")
    root = project_root()
    packet = root / "artifacts" / "performance_drop" / "review_packet_v1"
    session = open_review_session(packet)
    httpd = serve_review(session, host="127.0.0.1", port=args.port)
    url = local_url(httpd)
    print(f"local_url={url}")
    print("n_cards=44")
    print("bind=127.0.0.1")
    print("inference=false")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("stopped")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
