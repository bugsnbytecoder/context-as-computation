from __future__ import annotations

import argparse
import json
from pathlib import Path

from cac.config import ConfigError, load_config
from cac.data import load_split
from cac.paths import project_root
from cac.registry import get_run, list_runs
from cac.run import prepare_run
from cac.secrets import env_availability


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cac")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_vc = sub.add_parser("validate-config")
    p_vc.add_argument("--config", required=True)
    p_vd = sub.add_parser("validate-data")
    p_vd.add_argument("--config", required=True)
    p_run = sub.add_parser("run")
    p_run.add_argument("--config", required=True)
    p_eval = sub.add_parser("evaluate")
    p_eval.add_argument("--run-id", required=True)
    p_ver = sub.add_parser("verify-run")
    p_ver.add_argument("--run-id", required=True)
    sub.add_parser("list-runs")
    p_diag = sub.add_parser("run-diagnostic")
    p_diag.add_argument("--config", required=True)
    p_dense = sub.add_parser("run-dense-pilot")
    p_dense.add_argument("--config", required=True)
    p_nb = sub.add_parser("run-neighborhood-pilot")
    p_nb.add_argument("--config", required=True)
    p_3b = sub.add_parser("run-3b-reader-pilot")
    p_3b.add_argument("--config", required=True)
    p_ap = sub.add_parser("run-anchor-preserving-pilot")
    p_ap.add_argument("--config", required=True)
    p_cn = sub.add_parser("run-capped-neighbor-pilot")
    p_cn.add_argument("--config", required=True)
    args = parser.parse_args(argv)
    if args.cmd == "validate-config":
        cfg = load_config(Path(args.config))
        print(json.dumps({"ok": True, "experiment_id": cfg.experiment_id, "groq_key_present": env_availability()["GROQ_API_KEY"]}))
        return 0
    if args.cmd == "validate-data":
        cfg = load_config(Path(args.config))
        split = load_split(_resolve(cfg.split_manifest))
        print(json.dumps({"ok": True, "dev_patients": split["dev_patients"], "n_reserved": len(split["reserved_patients"])}))
        return 0
    if args.cmd == "run":
        cfg = load_config(Path(args.config))
        dest = prepare_run(cfg, dry_run=True)
        print(json.dumps({"ok": True, "run_dir": str(dest), "inference": False}))
        return 0
    if args.cmd == "evaluate":
        row = get_run(args.run_id)
        print(json.dumps({"ok": True, "run_id": args.run_id, "metrics_path": row.get("metrics_path"), "status": row.get("status")}))
        return 0
    if args.cmd == "verify-run":
        row = get_run(args.run_id)
        path = _resolve(row["artifact_path"])
        required = ["status.json", "metrics.json", "config.yaml"]
        ok = path.is_dir() and all((path / name).exists() for name in required)
        print(json.dumps({"ok": ok, "run_id": args.run_id, "artifact_path": str(path)}))
        return 0 if ok else 1
    if args.cmd == "list-runs":
        print(json.dumps(list_runs(), indent=2))
        return 0
    if args.cmd == "run-diagnostic":
        from cac.execute_diagnostic import execute_failure_attribution

        dest = execute_failure_attribution(Path(args.config))
        print(json.dumps({"ok": True, "run_dir": str(dest), "groq_called": False}))
        return 0
    if args.cmd == "run-dense-pilot":
        from cac.execute_dense import execute_dense_pilot

        dest = execute_dense_pilot(Path(args.config))
        print(json.dumps({"ok": True, "run_dir": str(dest), "groq_called": False}))
        return 0
    if args.cmd == "run-neighborhood-pilot":
        from cac.execute_neighborhood import execute_neighborhood_pilot

        dest = execute_neighborhood_pilot(Path(args.config))
        print(json.dumps({"ok": True, "run_dir": str(dest), "groq_called": False}))
        return 0
    if args.cmd == "run-3b-reader-pilot":
        from cac.execute_reader_comparison import execute_reader_comparison

        dest = execute_reader_comparison(Path(args.config))
        print(json.dumps({"ok": True, "run_dir": str(dest), "groq_called": False}))
        return 0
    if args.cmd == "run-anchor-preserving-pilot":
        from cac.execute_anchor_preserving import execute_anchor_preserving_pilot

        dest = execute_anchor_preserving_pilot(Path(args.config))
        print(json.dumps({"ok": True, "run_dir": str(dest), "groq_called": False}))
        return 0
    if args.cmd == "run-capped-neighbor-pilot":
        from cac.execute_capped_neighbor import execute_capped_neighbor_pilot

        dest = execute_capped_neighbor_pilot(Path(args.config))
        print(json.dumps({"ok": True, "run_dir": str(dest), "groq_called": False}))
        return 0
    raise ConfigError(f"unknown command {args.cmd}")


def _resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else project_root() / p
