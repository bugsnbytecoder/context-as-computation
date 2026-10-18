"""Local-only sufficiency review. No network assets and no inference."""

from __future__ import annotations

import csv
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from cac.evidence_sufficiency import (
    REQUIRED_FIELDS,
    annotation_complete,
    atomic_json,
    empty_annotation,
    loopback_only,
)

UI_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Evidence review</title>
<style>
:root { --bg:#f4f1ea; --fg:#1b1b1b; --muted:#5c5c5c; --panel:#fff; --line:#d4d0c8; --accent:#1f4b3a; --ok:#1f7a3a; --warn:#8a3b12; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--fg); font-family:Georgia, "Times New Roman", serif; }
header { position:sticky; top:0; background:var(--bg); border-bottom:1px solid var(--line); padding:0.8rem 1rem; display:flex; flex-wrap:wrap; gap:0.6rem; align-items:center; font-family:system-ui,sans-serif; }
main { max-width:52rem; margin:0 auto; padding:1rem; }
section { background:var(--panel); border:1px solid var(--line); padding:0.8rem 1rem; margin:0 0 0.8rem; }
button,select,textarea { font:inherit; }
button { background:var(--panel); border:1px solid var(--line); border-radius:0.3rem; padding:0.35rem 0.7rem; }
button.primary { background:var(--accent); color:#fff; border-color:transparent; }
.exact { background:#fff3bf; }
.added { color:var(--muted); }
.gold { border-color:var(--accent); }
label { display:block; font-family:system-ui,sans-serif; font-size:0.95rem; margin:0.45rem 0; }
.warn { color:var(--warn); font-family:system-ui,sans-serif; }
.ok { color:var(--ok); font-family:system-ui,sans-serif; }
textarea { width:100%; min-height:5rem; }
@media (max-width:700px) { header { position:static; } }
</style>
</head>
<body>
<header>
  <strong id="card-id">Card</strong>
  <span id="progress"></span>
  <span id="save">Saved</span>
  <button type="button" id="prev">Previous</button>
  <button type="button" id="next" class="primary">Next</button>
  <label>Jump <select id="jump"></select></label>
  <button type="button" id="final">Final check</button>
</header>
<main id="app"></main>
<script>
const state = { cards: [], index: 0, row: null, card: null };
const $ = (id) => document.getElementById(id);
async function api(path, body) {
  const opts = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const res = await fetch(path, opts);
  const data = await res.json();
  if (!res.ok || data.error) throw new Error(data.error || "request failed");
  return data;
}
function field(name, label, options) {
  const current = state.row[name] || "";
  const choices = options.map((value) => `<option ${value===current?"selected":""}>${value}</option>`).join("");
  return `<label>${label}<select data-field="${name}"><option value="">Choose</option>${choices}</select></label>`;
}
function render() {
  const card = state.card;
  $("card-id").textContent = card.card_id;
  const done = state.cards.filter((item) => item.complete).length;
  $("progress").textContent = `Card ${state.index + 1} of ${state.cards.length} · ${done} finished`;
  const blocks = (card.blocks || []).map((block) => {
    if (block.structurally_incomplete) return `<p class="warn">This marked passage could not be checked. ${ (block.issues||[]).join(", ") }</p>`;
    return `<p><span class="added">${escapeText(block.prefix)}</span><mark class="exact">${escapeText(block.exact)}</mark><span class="added">${escapeText(block.suffix)}</span></p><p class="ok">${block.added_characters} added characters around the marked passage</p>`;
  }).join("");
  const warning = card.structurally_incomplete ? `<p class="warn">This card is structurally incomplete.</p>` : "";
  $("app").innerHTML = `
    <section><h2>Question</h2><p>${escapeText(card.question)}</p></section>
    <section><h2>Choices</h2><ol type="A">${["A","B","C","D","E"].map((letter)=>`<li>${escapeText(card.choices[letter])}</li>`).join("")}</ol></section>
    <section class="gold"><h2>Answer key for this review</h2><p>${escapeText(card.gold_letter || "Not available")}: ${escapeText(card.gold_text || "")}</p></section>
    <section><h2>Marked passages</h2><p>${card.source_document_count} source documents</p>${warning}${blocks}</section>
    <section><h2>Your review</h2>
      ${field("candidate_evidence_sufficient","Is this enough to justify the answer?",["yes","no","uncertain"])}
      ${field("gold_answer_supported","Does the answer follow from this text?",["yes","no","uncertain"])}
      ${field("evidence_complete","Is the supporting text complete?",["yes","partial","no","uncertain"])}
      ${field("requires_outside_clinical_knowledge","Does this need outside medical knowledge?",["yes","no","uncertain"])}
      ${field("requires_temporal_ordering","Does the order of events matter?",["yes","no","uncertain"])}
      ${field("contains_competing_or_conflicting_information","Is there a competing statement?",["yes","no","uncertain"])}
      ${field("span_boundary_quality","Do the marked boundaries look right?",["exact","usable_with_padding","incomplete","incorrect","uncertain"])}
      ${field("supporting_evidence_concentrated_or_distributed","Is the support in one place or spread out?",["concentrated","distributed","uncertain"])}
      ${field("review_confidence","How sure are you?",["low","medium","high"])}
      <label>Note<textarea id="note">${escapeText(state.row.reviewer_note || "")}</textarea></label>
      <p id="missing" class="warn"></p>
    </section>`;
  document.querySelectorAll("select[data-field]").forEach((node) => node.addEventListener("change", save));
  $("note").addEventListener("change", save);
}
function escapeText(value) {
  return String(value ?? "").replace(/[&<>]/g, (ch) => ({"&":"&amp;","<":"&lt;",">":"&gt;"}[ch]));
}
async function save() {
  $("save").textContent = "Saving";
  const row = { ...state.row, reviewer_note: $("note").value };
  document.querySelectorAll("select[data-field]").forEach((node) => { row[node.dataset.field] = node.value || null; });
  const data = await api("/api/save", row);
  state.row = data.annotation;
  state.cards[state.index].complete = data.complete;
  $("save").textContent = "Saved";
  const missing = data.missing || [];
  const slot = $("missing");
  if (slot) slot.textContent = missing.length ? "Still needed before this card is finished." : "";
}
async function openIndex(index) {
  state.index = index;
  const data = await api("/api/card?i=" + index);
  state.card = data.card;
  state.row = data.annotation;
  render();
  $("jump").value = String(index);
}
async function boot() {
  const data = await api("/api/boot");
  state.cards = data.cards;
  $("jump").innerHTML = state.cards.map((card, index) => `<option value="${index}">${card.card_id}</option>`).join("");
  await openIndex(data.resume_index);
}
$("prev").onclick = () => openIndex(Math.max(0, state.index - 1));
$("next").onclick = () => openIndex(Math.min(state.cards.length - 1, state.index + 1));
$("jump").onchange = (event) => openIndex(Number(event.target.value));
$("final").onclick = async () => {
  const data = await api("/api/final");
  $("app").innerHTML = `<section><h2>Final check</h2><p>${data.complete_count} of ${data.card_count} cards are finished.</p><p class="warn">${data.incomplete_ids.join(", ") || "None left."}</p><button type="button" id="export" class="primary">Export</button></section>`;
  $("export").onclick = async () => { await api("/api/export"); $("save").textContent = "Exported"; };
};
boot();
</script>
</body>
</html>
"""


class ReviewStore:
    def __init__(self, directory: Path):
        self.directory = directory
        self.cards = json.loads((directory / "cards.json").read_text(encoding="utf-8"))
        annotation_path = directory / "annotations.json"
        if annotation_path.is_file():
            self.annotations = json.loads(annotation_path.read_text(encoding="utf-8"))
        else:
            self.annotations = {card["card_id"]: empty_annotation(card["card_id"]) for card in self.cards}
            atomic_json(annotation_path, self.annotations)

    def save(self, row: dict) -> dict:
        card_id = row.get("card_id")
        if card_id not in self.annotations:
            raise KeyError(card_id)
        stored = empty_annotation(card_id)
        for field in REQUIRED_FIELDS:
            value = row.get(field)
            stored[field] = value or None
        stored["reviewer_note"] = str(row.get("reviewer_note") or "")
        self.annotations[card_id] = stored
        atomic_json(self.directory / "annotations.json", self.annotations)
        missing = [field for field in REQUIRED_FIELDS if not stored.get(field)]
        return {"annotation": stored, "complete": annotation_complete(stored), "missing": missing}

    def resume_index(self) -> int:
        for index, card in enumerate(self.cards):
            if not annotation_complete(self.annotations[card["card_id"]]):
                return index
        return 0

    def export(self) -> None:
        atomic_json(self.directory / "annotations_export.json", self.annotations)
        path = self.directory / "annotations_export.csv"
        temporary = path.with_suffix(".csv.tmp")
        fields = ["card_id", *REQUIRED_FIELDS, "reviewer_note"]
        with temporary.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for card in self.cards:
                writer.writerow({key: self.annotations[card["card_id"]].get(key, "") for key in fields})
            handle.flush()
        temporary.replace(path)


def make_handler(store: ReviewStore):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:
            return

        def _json(self, code: int, payload: dict) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/":
                raw = UI_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            if parsed.path == "/api/boot":
                cards = [{"card_id": card["card_id"], "complete": annotation_complete(store.annotations[card["card_id"]])} for card in store.cards]
                self._json(200, {"cards": cards, "resume_index": store.resume_index()})
                return
            if parsed.path == "/api/card":
                index = int(parse_qs(parsed.query).get("i", ["0"])[0])
                card = store.cards[index]
                safe = {key: card[key] for key in ("card_id", "question", "choices", "gold_letter", "gold_text", "source_document_count", "blocks", "structurally_incomplete", "issues")}
                self._json(200, {"card": safe, "annotation": store.annotations[card["card_id"]]})
                return
            if parsed.path == "/api/final":
                incomplete = [card["card_id"] for card in store.cards if not annotation_complete(store.annotations[card["card_id"]])]
                self._json(200, {"card_count": len(store.cards), "complete_count": len(store.cards) - len(incomplete), "incomplete_ids": incomplete})
                return
            self._json(404, {"error": "not found"})

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length else b"{}"
            if self.path == "/api/export":
                store.export()
                self._json(200, {"exported": True})
                return
            if self.path != "/api/save":
                self._json(404, {"error": "not found"})
                return
            try:
                payload = json.loads(raw.decode("utf-8"))
                self._json(200, store.save(payload))
            except KeyError:
                self._json(400, {"error": "unknown card"})

    return Handler


def serve(directory: Path, host: str = "127.0.0.1", port: int = 8765) -> None:
    loopback_only(host)
    store = ReviewStore(directory)
    server = ThreadingHTTPServer((host, port), make_handler(store))
    print(f"Review at http://{host}:{port}/", flush=True)
    server.serve_forever()
