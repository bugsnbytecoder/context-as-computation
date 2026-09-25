from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import shutil
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from cac.checkpoints import atomic_write_bytes, atomic_write_json
from cac.performance_drop_cards import N_CARDS
from cac.performance_drop_protocol import (
    ALLOWED_CATEGORY_STATUS,
    ALLOWED_UNCERTAIN_OVERALL,
    ANNOTATION_CATEGORIES,
    CODEBOOK_DOCUMENT,
    EXECUTION_CONFIG,
    HUMAN_REVIEW_COMPLETE_STATUS,
    HUMAN_REVIEW_LIVE_STATUS,
    HUMAN_REVIEW_SCOPE,
    INTERFACE_VERSION,
    PerformanceDropAuthorizationError,
    PerformanceDropProtocolError,
    assert_performance_drop_human_review_allowed,
)
from cac.paths import project_root

EXPECTED_CARD_IDS = tuple(f"CARD-{i:03d}" for i in range(1, N_CARDS + 1))
CATEGORY_COLUMNS = {code: f"{code}_present_absent_uncertain_na" for code in ANNOTATION_CATEGORIES}
CSV_HEADERS = (
    ["card_id"]
    + [CATEGORY_COLUMNS[c] for c in ANNOTATION_CATEGORIES]
    + ["primary_category", "secondary_categories", "uncertain", "reviewer_notes"]
)
CARD_ID_RE = re.compile(r"^CARD-(?:0[0-3]\d|044)$")
CODEBOOK_TABLE_RE = re.compile(r"^\|\s*`([^`]+)`\s*\|\s*([^|]+?)\s*\|")
LEAK_NEEDLES = (
    "patient_",
    "stage_b",
    "stage_c",
    "stage b",
    "stage c",
    "correct_to_incorrect",
    "incorrect_to_correct",
    "stable_correct",
    "stable_incorrect",
    "gold_letter",
    "parsed_letter",
    "requested_budget",
    "item_id",
    "question_no",
    "comparison_group",
    "n_supporting_documents",
    "artifacts/stage",
    "benchmark_v5",
)


def expected_csv_headers() -> list[str]:
    return list(CSV_HEADERS)


def category_column(code: str) -> str:
    if code not in CATEGORY_COLUMNS:
        raise PerformanceDropProtocolError("unknown annotation category")
    return CATEGORY_COLUMNS[code]


def load_codebook_category_help(text: str | None = None) -> dict[str, str]:
    raw = text if text is not None else (project_root() / CODEBOOK_DOCUMENT).read_text()
    found: dict[str, str] = {}
    in_table = False
    for line in raw.splitlines():
        if line.startswith("| Code |"):
            in_table = True
            continue
        if in_table and line.startswith("|---"):
            continue
        if in_table:
            if not line.startswith("|"):
                break
            match = CODEBOOK_TABLE_RE.match(line)
            if match:
                found[match.group(1).strip()] = match.group(2).strip()
    if tuple(found) != ANNOTATION_CATEGORIES:
        raise PerformanceDropProtocolError("codebook category table mismatch")
    return found


def parse_secondary_categories(raw: str) -> list[str]:
    text = (raw or "").strip()
    if not text:
        return []
    parts = [p.strip() for p in text.replace(";", ",").split(",")]
    return [p for p in parts if p]


def format_secondary_categories(codes: list[str]) -> str:
    return ",".join(codes)


def empty_annotation(card_id: str) -> dict[str, str]:
    row = {h: "" for h in CSV_HEADERS}
    row["card_id"] = card_id
    return row


def annotation_from_payload(card_id: str, payload: dict[str, Any]) -> dict[str, str]:
    if card_id not in EXPECTED_CARD_IDS:
        raise PerformanceDropProtocolError("unknown card id")
    row = empty_annotation(card_id)
    cats = payload.get("categories") or {}
    if not isinstance(cats, dict):
        raise PerformanceDropProtocolError("categories must be an object")
    for code in ANNOTATION_CATEGORIES:
        value = str(cats.get(code, "") or "").strip()
        if value and value not in ALLOWED_CATEGORY_STATUS:
            raise PerformanceDropProtocolError(f"{card_id}: invalid category status")
        row[category_column(code)] = value
    primary = str(payload.get("primary_category", "") or "").strip()
    if primary and primary not in ANNOTATION_CATEGORIES:
        raise PerformanceDropProtocolError(f"{card_id}: invalid primary category")
    row["primary_category"] = primary
    secondary = payload.get("secondary_categories", [])
    if isinstance(secondary, str):
        codes = parse_secondary_categories(secondary)
    elif isinstance(secondary, list):
        codes = [str(x).strip() for x in secondary if str(x).strip()]
    else:
        raise PerformanceDropProtocolError(f"{card_id}: invalid secondary categories")
    for code in codes:
        if code not in ANNOTATION_CATEGORIES:
            raise PerformanceDropProtocolError(f"{card_id}: invalid secondary category")
    row["secondary_categories"] = format_secondary_categories(codes)
    uncertain = str(payload.get("uncertain", "") or "").strip().lower()
    if uncertain in {"1", "yes", "true"}:
        uncertain = "true"
    elif uncertain in {"0", "no", "false"}:
        uncertain = "false"
    if uncertain and uncertain not in ALLOWED_UNCERTAIN_OVERALL:
        raise PerformanceDropProtocolError(f"{card_id}: invalid uncertain value")
    row["uncertain"] = uncertain
    notes = str(payload.get("reviewer_notes", "") or "")
    if len(notes) > 8000:
        raise PerformanceDropProtocolError(f"{card_id}: notes exceed allowed length")
    row["reviewer_notes"] = notes
    return row


def card_is_complete(row: dict[str, str]) -> bool:
    return not card_validation_errors(row)


def card_validation_errors(row: dict[str, str]) -> list[str]:
    cid = row.get("card_id", "")
    errors: list[str] = []
    statuses: dict[str, str] = {}
    for code in ANNOTATION_CATEGORIES:
        value = (row.get(category_column(code)) or "").strip()
        if value not in ALLOWED_CATEGORY_STATUS:
            errors.append(f"{cid}: {code} must be present, absent, uncertain, or not_applicable")
        else:
            statuses[code] = value
    primary = (row.get("primary_category") or "").strip()
    if primary not in ANNOTATION_CATEGORIES:
        errors.append(f"{cid}: exactly one primary category is required")
    elif statuses.get(primary) != "present":
        errors.append(f"{cid}: primary category must be marked present")
    secondaries = parse_secondary_categories(row.get("secondary_categories") or "")
    seen = set()
    for code in secondaries:
        if code not in ANNOTATION_CATEGORIES:
            errors.append(f"{cid}: secondary category is not a frozen codebook code")
        elif code == primary:
            errors.append(f"{cid}: secondary categories must not repeat the primary")
        elif statuses.get(code) != "present":
            errors.append(f"{cid}: secondary category must be marked present")
        elif code in seen:
            errors.append(f"{cid}: duplicate secondary category")
        seen.add(code)
    uncertain = (row.get("uncertain") or "").strip().lower()
    if uncertain not in ALLOWED_UNCERTAIN_OVERALL:
        errors.append(f"{cid}: overall uncertain must be true or false")
    extra = [k for k in row if k not in CSV_HEADERS]
    if extra:
        errors.append(f"{cid}: unexpected fields are not permitted")
    return errors


def load_annotation_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != CSV_HEADERS:
            raise PerformanceDropProtocolError("annotation csv headers mismatch")
        rows = [{k: (row.get(k) or "") for k in CSV_HEADERS} for row in reader]
    if [r["card_id"] for r in rows] != list(EXPECTED_CARD_IDS):
        raise PerformanceDropProtocolError("annotation csv card ids mismatch")
    if len(rows) != N_CARDS:
        raise PerformanceDropProtocolError("annotation csv must contain exactly 44 rows")
    return rows


def dump_annotation_csv(rows: list[dict[str, str]]) -> bytes:
    if [r["card_id"] for r in rows] != list(EXPECTED_CARD_IDS):
        raise PerformanceDropProtocolError("cannot write csv with missing or reordered card ids")
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_HEADERS, lineterminator="\n", extrasaction="raise")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: row.get(k, "") for k in CSV_HEADERS})
    return buf.getvalue().encode("utf-8")


class _PacketParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.cards: list[dict[str, Any]] = []
        self._card: dict[str, Any] | None = None
        self._section = ""
        self._capture = False
        self._buf: list[str] = []
        self._in_choices = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {k: v or "" for k, v in attrs}
        if tag == "article":
            cid = attr.get("id", "")
            if cid not in EXPECTED_CARD_IDS:
                raise PerformanceDropProtocolError("packet card id mismatch")
            self._card = {
                "card_id": cid,
                "question": "",
                "choices": {},
                "block_a": "",
                "block_b": "",
            }
            self._section = ""
            return
        if self._card is None:
            return
        if tag == "h3":
            self._flush()
            self._section = "heading"
            self._capture = True
            self._buf = []
            return
        if tag == "p" and self._section == "question":
            self._capture = True
            self._buf = []
            return
        if tag == "ol" and self._section == "choices":
            self._in_choices = True
            return
        if tag == "li" and self._in_choices:
            self._capture = True
            self._buf = []
            return
        if tag == "pre" and self._section in {"block_a", "block_b"}:
            self._capture = True
            self._buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "article" and self._card is not None:
            self._flush()
            if len(self._card["choices"]) != 5:
                raise PerformanceDropProtocolError("each card must have unmarked A-E choices")
            self.cards.append(self._card)
            self._card = None
            self._section = ""
            return
        if self._card is None:
            return
        if tag == "h3":
            heading = "".join(self._buf).strip().lower()
            self._capture = False
            self._buf = []
            if heading == "question":
                self._section = "question"
            elif heading == "choices":
                self._section = "choices"
            elif heading == "context block a":
                self._section = "block_a"
            elif heading == "context block b":
                self._section = "block_b"
            else:
                self._section = ""
            return
        if tag == "p" and self._section == "question" and self._capture:
            self._card["question"] = "".join(self._buf)
            self._capture = False
            self._buf = []
            return
        if tag == "li" and self._in_choices and self._capture:
            letter = "ABCDE"[len(self._card["choices"])]
            self._card["choices"][letter] = "".join(self._buf)
            self._capture = False
            self._buf = []
            return
        if tag == "ol":
            self._in_choices = False
            return
        if tag == "pre" and self._section in {"block_a", "block_b"} and self._capture:
            self._card[self._section] = "".join(self._buf)
            self._capture = False
            self._buf = []

    def handle_data(self, data: str) -> None:
        if self._capture:
            self._buf.append(data)

    def _flush(self) -> None:
        self._capture = False
        self._buf = []


def parse_review_html(html_text: str) -> list[dict[str, Any]]:
    parser = _PacketParser()
    parser.feed(html_text)
    parser.close()
    ids = [c["card_id"] for c in parser.cards]
    if ids != list(EXPECTED_CARD_IDS):
        raise PerformanceDropProtocolError("packet must contain CARD-001 through CARD-044 once")
    return parser.cards


def audit_safe_text(text: str) -> None:
    lowered = text.lower()
    for needle in LEAK_NEEDLES:
        if needle in lowered:
            raise PerformanceDropProtocolError("interface leak")


def csv_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ReviewSession:
    def __init__(
        self,
        packet_dir: Path,
        *,
        execution: dict[str, Any] | None = None,
        execution_path: Path | None = None,
        html_name: str = "review.html",
        csv_name: str = "annotation_form.csv",
    ) -> None:
        self.execution = assert_performance_drop_human_review_allowed(execution)
        if self.execution.get("load_model") or self.execution.get("execute_inference"):
            raise PerformanceDropAuthorizationError("inference must stay closed")
        self.packet_dir = Path(packet_dir)
        self.execution_path = Path(execution_path) if execution_path is not None else project_root() / EXECUTION_CONFIG
        self.html_path = self.packet_dir / html_name
        self.csv_path = self.packet_dir / csv_name
        self.state_path = self.packet_dir / "review_ui_state.json"
        self.backup_dir = self.packet_dir / "backups"
        self.receipt_path = self.packet_dir / "completion_receipt.json"
        self._backup_created = False
        if not self.html_path.is_file() or not self.csv_path.is_file():
            raise PerformanceDropProtocolError("review packet files are missing")
        self.cards = parse_review_html(self.html_path.read_text(encoding="utf-8"))
        self.rows = load_annotation_csv(self.csv_path)
        self.help_text = load_codebook_category_help()
        self._by_id = {c["card_id"]: c for c in self.cards}

    def card(self, card_id: str) -> dict[str, Any]:
        if card_id not in self._by_id:
            raise PerformanceDropProtocolError("unknown card id")
        rec = self._by_id[card_id]
        row = next(r for r in self.rows if r["card_id"] == card_id)
        return {
            "card_id": card_id,
            "question": rec["question"],
            "choices": rec["choices"],
            "block_a": rec["block_a"],
            "block_b": rec["block_b"],
            "annotation": self._public_annotation(row),
            "complete": card_is_complete(row),
        }

    def _public_annotation(self, row: dict[str, str]) -> dict[str, Any]:
        return {
            "categories": {c: row[category_column(c)] for c in ANNOTATION_CATEGORIES},
            "primary_category": row["primary_category"],
            "secondary_categories": parse_secondary_categories(row["secondary_categories"]),
            "uncertain": row["uncertain"],
            "reviewer_notes": row["reviewer_notes"],
        }

    def progress(self) -> dict[str, Any]:
        completed = [r["card_id"] for r in self.rows if card_is_complete(r)]
        return {
            "n_cards": N_CARDS,
            "n_complete": len(completed),
            "completed_ids": completed,
            "incomplete_ids": [r["card_id"] for r in self.rows if r["card_id"] not in completed],
        }

    def load_ui_state(self) -> dict[str, Any]:
        if not self.state_path.is_file():
            return {
                "interface_version": INTERFACE_VERSION,
                "last_card_id": "CARD-001",
                "theme": "light",
                "font_scale": 1.0,
            }
        data = json.loads(self.state_path.read_text(encoding="utf-8"))
        last = data.get("last_card_id") or "CARD-001"
        if last not in EXPECTED_CARD_IDS:
            last = "CARD-001"
        return {
            "interface_version": INTERFACE_VERSION,
            "last_card_id": last,
            "theme": "dark" if data.get("theme") == "dark" else "light",
            "font_scale": float(data.get("font_scale") or 1.0),
        }

    def save_ui_state(self, payload: dict[str, Any]) -> dict[str, Any]:
        state = self.load_ui_state()
        last = str(payload.get("last_card_id") or state["last_card_id"])
        if last not in EXPECTED_CARD_IDS:
            raise PerformanceDropProtocolError("unknown card id")
        state["last_card_id"] = last
        if payload.get("theme") in {"light", "dark"}:
            state["theme"] = payload["theme"]
        if payload.get("font_scale") is not None:
            scale = float(payload["font_scale"])
            state["font_scale"] = min(1.6, max(0.85, scale))
        atomic_write_json(self.state_path, state)
        return state

    def _ensure_backup(self) -> None:
        if self._backup_created:
            return
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        dest = self.backup_dir / f"annotation_form.{stamp}.csv"
        shutil.copy2(self.csv_path, dest)
        self._backup_created = True

    def save_card(self, card_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        incoming = annotation_from_payload(card_id, payload)
        updated = []
        found = False
        for row in self.rows:
            if row["card_id"] == card_id:
                updated.append(incoming)
                found = True
            else:
                updated.append(row)
        if not found or len(updated) != N_CARDS:
            raise PerformanceDropProtocolError("refusing partial annotation overwrite")
        if [r["card_id"] for r in updated] != list(EXPECTED_CARD_IDS):
            raise PerformanceDropProtocolError("refusing reordered annotation overwrite")
        blob = dump_annotation_csv(updated)
        self._ensure_backup()
        atomic_write_bytes(self.csv_path, blob)
        self.rows = updated
        saved_at = datetime.now(timezone.utc).isoformat()
        self.save_ui_state({"last_card_id": card_id})
        return {
            "ok": True,
            "card_id": card_id,
            "saved_at": saved_at,
            "complete": card_is_complete(incoming),
            "progress": self.progress(),
        }

    def validate_review(self) -> dict[str, Any]:
        errors: list[str] = []
        if [r["card_id"] for r in self.rows] != list(EXPECTED_CARD_IDS):
            errors.append("card order changed")
        for row in self.rows:
            errors.extend(card_validation_errors(row))
        return {
            "ok": not errors,
            "errors": errors,
            "progress": self.progress(),
        }

    def finish(self, *, personal_review_confirmed: bool, no_mapping_or_external_ai_confirmed: bool) -> dict[str, Any]:
        if not personal_review_confirmed or not no_mapping_or_external_ai_confirmed:
            raise PerformanceDropProtocolError("finish confirmations are required")
        report = self.validate_review()
        if not report["ok"]:
            return {"ok": False, "errors": report["errors"], "progress": report["progress"]}
        blob = dump_annotation_csv(self.rows)
        self._ensure_backup()
        atomic_write_bytes(self.csv_path, blob)
        digest = hashlib.sha256(blob).hexdigest()
        completed_at = datetime.now(timezone.utc).isoformat()
        receipt = {
            "interface_version": INTERFACE_VERSION,
            "n_cards": N_CARDS,
            "completed_cards": N_CARDS,
            "csv_sha256": digest,
            "completed_at": completed_at,
            "reviewer": "Nirman Khadka",
            "personal_review_confirmed": True,
            "no_mapping_or_external_ai_confirmed": True,
            "ingestion_authorized": False,
            "labels_generated_by_interface": False,
        }
        audit_safe_text(json.dumps(receipt))
        atomic_write_json(self.receipt_path, receipt)
        self._close_execution(completed_at, digest)
        return {"ok": True, "receipt": receipt, "progress": self.progress()}

    def _close_execution(self, completed_at: str, digest: str) -> None:
        if not self.execution_path.is_file():
            return
        exe = json.loads(self.execution_path.read_text(encoding="utf-8"))
        if not isinstance(exe, dict):
            return
        history = dict(exe.get("human_review_history") or {})
        history.update(
            {
                "authorized_by": "Nirman Khadka",
                "human_reviewer": "Nirman Khadka",
                "authorization_scope": HUMAN_REVIEW_SCOPE,
                "authorization_status": "consumed_and_closed",
                "completed_at": completed_at,
                "n_cards": N_CARDS,
                "csv_sha256": digest,
                "ingestion_authorized": False,
            }
        )
        exe.update(
            {
                "performance_drop_protocol_status": HUMAN_REVIEW_COMPLETE_STATUS,
                "status": HUMAN_REVIEW_COMPLETE_STATUS,
                "performance_drop_human_review_authorized": False,
                "open_protected_review_packet_by_human": False,
                "annotation_ingestion_authorized": False,
                "open_card_to_item_mapping": False,
                "authorized_by": None,
                "authorization_scope": "none_live_execution_closed",
                "human_review_history": history,
            }
        )
        atomic_write_json(self.execution_path, exe)

    def bootstrap(self) -> dict[str, Any]:
        state = self.load_ui_state()
        return {
            "interface_version": INTERFACE_VERSION,
            "card_ids": list(EXPECTED_CARD_IDS),
            "categories": list(ANNOTATION_CATEGORIES),
            "category_help": self.help_text,
            "allowed_status": list(ALLOWED_CATEGORY_STATUS),
            "progress": self.progress(),
            "ui": state,
            "reviewer": "Nirman Khadka",
        }


def open_review_session(
    packet_dir: Path,
    *,
    execution: dict[str, Any] | None = None,
    execution_path: Path | None = None,
) -> ReviewSession:
    return ReviewSession(packet_dir, execution=execution, execution_path=execution_path)
