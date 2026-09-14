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


def _print_reserved_progress(event: dict) -> None:
    if "accuracy" in event or "correct" in event:
        raise RuntimeError("Progress must not include accuracy")
    cond = event.get("condition")
    completed = event.get("completed")
    total = event.get("total")
    tech = event.get("technical_error_count")
    elapsed = float(event.get("elapsed_s") or 0.0)
    remaining = event.get("estimated_remaining_s")
    rem = ""
    if remaining is not None:
        rem = f"  remaining_this_condition={float(remaining)/60:.1f} min"
    print(
        f"[reserved] {cond}  items={completed}/{total}  tech_errors={tech}  "
        f"elapsed={elapsed/60:.1f} min{rem}",
        flush=True,
    )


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
    p_ready = sub.add_parser("reserved-readiness")
    p_ready.add_argument("--execution-config", default="configs/stage1_task1_reserved_execution.json")
    p_ex = sub.add_parser("execute-reserved")
    p_ex.add_argument("--execution-config", default="configs/stage1_task1_reserved_execution.json")
    p_ex.add_argument("--dry-run", action="store_true")
    p_ex.add_argument("--run-dir")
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
    if args.cmd == "reserved-readiness":
        from cac.execute_reserved import reserved_readiness

        report = reserved_readiness(Path(args.execution_config))
        print(json.dumps(report, indent=2, default=str))
        return 0
    if args.cmd == "execute-reserved":
        from cac.authorization import AuthorizationError, RESERVED_RUN_ID
        from cac.execute_reserved import execute_reserved
        from cac.paths import project_root

        if args.dry_run:
            from cac.execute_reserved import reserved_readiness

            report = reserved_readiness(Path(args.execution_config))
            report["dry_run"] = True
            report["dataset_opened"] = False
            print(json.dumps(report, indent=2, default=str))
            return 0
        dest = Path(args.run_dir) if args.run_dir else project_root() / "artifacts" / "runs" / RESERVED_RUN_ID
        print(
            f"[reserved] starting run_id={RESERVED_RUN_ID} dest={dest} "
            "(progress is condition counts only; no accuracy)",
            flush=True,
        )
        try:
            result = execute_reserved(
                Path(args.execution_config),
                run_dir=dest,
                require_power=False,
                progress_sink=_print_reserved_progress,
            )
        except AuthorizationError as exc:
            print(json.dumps({"ok": False, "blocked": True, "error": str(exc), "dataset_opened": False}))
            return 2
        print(json.dumps({"ok": True, "run_dir": result["run_dir"], "synthetic": result["synthetic"]}, default=str))
        return 0
    raise ConfigError(f"unknown command {args.cmd}")


def _resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else project_root() / p
