from __future__ import annotations

from pathlib import Path
from typing import Any

from cac.paths import project_root


def markdown_kv_table(rows: list[tuple[str, Any]]) -> str:
    lines = ["| Field | Value |", "|---|---|"]
    for k, v in rows:
        lines.append(f"| {k} | {v} |")
    return "\n".join(lines) + "\n"


def summarize_metrics(metrics: dict[str, Any], title: str = "Run summary") -> str:
    return f"# {title}\n\nCorrect: {metrics.get('n_correct')}/{metrics.get('n')}\nAccuracy: {metrics.get('accuracy')}\n"


def workbook_path() -> Path:
    return project_root() / "Context_as_Computation_Literature_Matrix.xlsx"


def write_kv_sheet(path: Path, sheet_name: str, rows: list[tuple[str, Any]]) -> None:
    from openpyxl import load_workbook

    wb = load_workbook(path)
    if sheet_name in wb.sheetnames:
        raise RuntimeError(f"Workbook sheet already exists: {sheet_name}")
    ws = wb.create_sheet(sheet_name)
    ws.append(["Field", "Value"])
    for k, v in rows:
        ws.append([k, v])
    wb.save(path)


def replace_kv_sheet(path: Path, sheet_name: str, rows: list[tuple[str, Any]]) -> None:
    from openpyxl import load_workbook

    wb = load_workbook(path)
    if sheet_name in wb.sheetnames:
        idx = wb.sheetnames.index(sheet_name)
        wb.remove(wb[sheet_name])
        ws = wb.create_sheet(sheet_name, idx)
    else:
        ws = wb.create_sheet(sheet_name)
    ws.append(["Field", "Value"])
    for k, v in rows:
        ws.append([k, v])
    wb.save(path)
