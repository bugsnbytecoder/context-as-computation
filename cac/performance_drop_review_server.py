from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from cac.performance_drop_protocol import (
    PerformanceDropAuthorizationError,
    PerformanceDropProtocolError,
)
from cac.performance_drop_review import ReviewSession

UI_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Review</title>
<style>
:root {
  --bg:#f4f1ea; --fg:#1b1b1b; --muted:#5c5c5c; --panel:#fff; --line:#d4d0c8;
  --accent:#1f4b3a; --ok:#1f7a3a; --warn:#8a3b12; --sticky:#f4f1eaee;
}
:root[data-theme="dark"] {
  --bg:#161616; --fg:#ece8e1; --muted:#b3ada4; --panel:#222; --line:#3a3a3a;
  --accent:#8fbfae; --ok:#7dce97; --warn:#e08a5e; --sticky:#161616ee;
}
* { box-sizing:border-box; }
html,body { margin:0; height:100%; background:var(--bg); color:var(--fg);
  font-family:Georgia, "Times New Roman", serif; }
body { display:grid; grid-template-columns:15rem 1fr; min-height:100vh; }
aside { border-right:1px solid var(--line); padding:0.8rem; overflow:auto; background:var(--panel); }
main { display:flex; flex-direction:column; min-width:0; }
.top { position:sticky; top:0; z-index:4; background:var(--sticky); border-bottom:1px solid var(--line); padding:0.8rem 1rem; }
.meta { display:flex; flex-wrap:wrap; gap:0.6rem 1rem; align-items:center; font-family:system-ui,sans-serif; font-size:0.92rem; }
button,select,textarea,input[type="search"] {
  font:inherit; color:var(--fg); background:var(--panel); border:1px solid var(--line); border-radius:0.3rem; padding:0.25rem 0.5rem;
}
button.primary { background:var(--accent); color:#fff; border-color:transparent; }
.question p { margin:0.4rem 0 0; font-size:1.08rem; }
ol.opts { list-style:upper-alpha; margin:0.4rem 0 0; padding-left:1.4rem; }
.workspace { display:grid; grid-template-columns:1fr 22rem; min-height:0; flex:1; }
.blocks { display:grid; grid-template-columns:1fr 1fr; gap:0.8rem; padding:0.8rem 1rem; min-height:0; }
.block { background:var(--panel); border:1px solid var(--line); min-height:12rem; display:flex; flex-direction:column; }
.block h3 { margin:0; padding:0.5rem 0.7rem; border-bottom:1px solid var(--line); font-family:system-ui,sans-serif; font-size:0.95rem; }
.block pre { margin:0; padding:0.7rem; white-space:pre-wrap; overflow:auto; flex:1; max-height:calc(100vh - 22rem); }
.annotate { border-left:1px solid var(--line); overflow:auto; padding:0.8rem; background:var(--panel); }
.cat { border:1px solid var(--line); margin:0.45rem 0; padding:0.45rem; }
.cat label { font-family:system-ui,sans-serif; font-size:0.86rem; margin-right:0.5rem; }
details { color:var(--muted); font-family:system-ui,sans-serif; font-size:0.82rem; }
.checklist button { display:block; width:100%; text-align:left; margin:0.15rem 0; }
.checklist button.done { color:var(--ok); }
.status-ok { color:var(--ok); }
.status-bad { color:var(--warn); }
.notes { width:100%; min-height:6rem; }
.errors { color:var(--warn); font-family:system-ui,sans-serif; }
.find { margin-top:0.4rem; }
mark { background:#ffe08a; color:inherit; }
@media (max-width:1100px) {
  body { grid-template-columns:1fr; }
  .workspace { grid-template-columns:1fr; }
  .blocks { grid-template-columns:1fr; }
  aside { display:none; }
}
</style>
</head>
<body>
<aside>
  <h2>Cards</h2>
  <p id="progress" class="meta"></p>
  <div class="checklist" id="checklist"></div>
</aside>
<main>
  <section class="top">
    <div class="meta">
      <strong id="card-id"></strong>
      <span id="count"></span>
      <span id="save-state">Saved</span>
      <span id="save-time"></span>
      <button type="button" id="prev">Previous</button>
      <button type="button" id="next">Next</button>
      <label>Jump <select id="jump"></select></label>
      <button type="button" id="smaller">A-</button>
      <button type="button" id="larger">A+</button>
      <button type="button" id="theme">Theme</button>
      <input id="find" class="find" type="search" placeholder="Find in this card">
    </div>
    <div class="question">
      <h3>Question</h3>
      <p id="question"></p>
      <h3>Choices</h3>
      <ol class="opts" id="choices"></ol>
    </div>
  </section>
  <div class="workspace">
    <div class="blocks">
      <section class="block"><h3>Context Block A</h3><pre id="block-a"></pre></section>
      <section class="block"><h3>Context Block B</h3><pre id="block-b"></pre></section>
    </div>
    <section class="annotate" id="annotate"></section>
  </div>
</main>
<script>
const state = { boot:null, card:null, dirty:false, saving:false, idx:0 };
function $(id){ return document.getElementById(id); }
async function api(path, body){
  const opts = body === undefined ? {} : { method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body) };
  const res = await fetch(path, opts);
  const data = await res.json();
  if (!res.ok || data.error) throw new Error(data.error || "request failed");
  return data;
}
function applyFont(){
  const scale = (state.boot && state.boot.ui && state.boot.ui.font_scale) || 1;
  document.documentElement.style.fontSize = (18 * scale) + "px";
}
function setTheme(theme){
  document.documentElement.setAttribute("data-theme", theme);
}
function renderProgress(){
  const p = state.boot.progress;
  $("progress").textContent = p.n_complete + " of " + p.n_cards + " complete";
  $("count").textContent = (state.idx + 1) + " of " + p.n_cards;
  const box = $("checklist");
  box.innerHTML = "";
  state.boot.card_ids.forEach(function(id, i){
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = id;
    if ((p.completed_ids || []).indexOf(id) >= 0) b.className = "done";
    b.onclick = function(){ go(i); };
    box.appendChild(b);
  });
}
function payloadFromForm(){
  const cats = {};
  state.boot.categories.forEach(function(code){
    const el = document.querySelector('input[name="st-'+code+'"]:checked');
    cats[code] = el ? el.value : "";
  });
  const second = [];
  document.querySelectorAll("input[name=secondary]:checked").forEach(function(el){ second.push(el.value); });
  const unc = document.querySelector("input[name=uncertain]:checked");
  return {
    card_id: state.card.card_id,
    categories: cats,
    primary_category: $("primary").value,
    secondary_categories: second,
    uncertain: unc ? unc.value : "",
    reviewer_notes: $("notes").value
  };
}
function renderAnnotate(){
  const a = state.card.annotation;
  const help = state.boot.category_help;
  let html = "<h3>Annotation</h3>";
  html += "<p>Mark every category. Choose one primary. Optional secondary categories must also be present.</p>";
  state.boot.categories.forEach(function(code){
    html += '<div class="cat"><strong>'+code+'</strong>';
    ["present","absent","uncertain","not_applicable"].forEach(function(v){
      const chk = a.categories[code] === v ? " checked" : "";
      html += '<label><input type="radio" name="st-'+code+'" value="'+v+'"'+chk+'> '+v+'</label>';
    });
    html += '<label><input type="checkbox" name="secondary" value="'+code+'"'+(a.secondary_categories.indexOf(code)>=0?" checked":"")+'> secondary</label>';
    html += "<details><summary>Definition</summary><p>"+help[code]+"</p></details></div>";
  });
  html += '<p>Primary <select id="primary"><option value=""></option>';
  state.boot.categories.forEach(function(code){
    html += '<option value="'+code+'"'+(a.primary_category===code?" selected":"")+'>'+code+'</option>';
  });
  html += "</select></p>";
  html += '<p>Overall uncertain: <label><input type="radio" name="uncertain" value="true"'+(a.uncertain==="true"?" checked":"")+'> true</label>';
  html += '<label><input type="radio" name="uncertain" value="false"'+(a.uncertain==="false"?" checked":"")+'> false</label></p>';
  html += '<p>Reviewer notes</p><textarea class="notes" id="notes"></textarea>';
  html += '<p><button type="button" id="validate">Validate Review</button> <button type="button" class="primary" id="finish">Finish Human Review</button></p>';
  html += '<div class="errors" id="errors"></div>';
  $("annotate").innerHTML = html;
  $("notes").value = a.reviewer_notes || "";
  $("annotate").onchange = markDirty;
  $("notes").oninput = markDirty;
  $("validate").onclick = validateReview;
  $("finish").onclick = finishReview;
}
function markDirty(){
  state.dirty = true;
  $("save-state").textContent = "Unsaved";
  $("save-state").className = "status-bad";
  queueSave();
}
let timer = null;
function queueSave(){
  clearTimeout(timer);
  timer = setTimeout(saveNow, 150);
}
async function saveNow(){
  if (!state.card) return;
  state.saving = true;
  try {
    const out = await api("/api/save", payloadFromForm());
    state.boot.progress = out.progress;
    state.dirty = false;
    $("save-state").textContent = "Saved";
    $("save-state").className = "status-ok";
    $("save-time").textContent = out.saved_at || "";
    renderProgress();
  } catch (err) {
    $("save-state").textContent = "Save failed";
    $("save-state").className = "status-bad";
    $("errors").textContent = String(err.message || err);
  } finally {
    state.saving = false;
  }
}
async function ensureSaved(){
  if (state.dirty) await saveNow();
  if (state.dirty) throw new Error("changes remain unsaved");
}
function renderCard(){
  const c = state.card;
  $("card-id").textContent = c.card_id;
  $("question").textContent = c.question;
  $("block-a").textContent = c.block_a;
  $("block-b").textContent = c.block_b;
  const ol = $("choices");
  ol.innerHTML = "";
  ["A","B","C","D","E"].forEach(function(letter){
    const li = document.createElement("li");
    li.textContent = c.choices[letter] || "";
    ol.appendChild(li);
  });
  renderAnnotate();
  $("jump").value = c.card_id;
  renderProgress();
  applyFind();
}
async function go(i){
  try { await ensureSaved(); }
  catch (err) { $("errors").textContent = String(err.message || err); return; }
  state.idx = Math.max(0, Math.min(state.boot.card_ids.length - 1, i));
  const id = state.boot.card_ids[state.idx];
  state.card = await api("/api/card/"+id);
  await api("/api/ui-state", { last_card_id: id });
  renderCard();
}
function applyFind(){
  const q = $("find").value;
  ["question","block-a","block-b"].forEach(function(id){
    const el = $(id);
    const raw = id === "question" ? state.card.question : (id === "block-a" ? state.card.block_a : state.card.block_b);
    if (!q) { el.textContent = raw; return; }
    el.textContent = raw;
    const text = el.textContent;
    const idx = text.toLowerCase().indexOf(q.toLowerCase());
    if (idx < 0) return;
    const before = text.slice(0, idx);
    const hit = text.slice(idx, idx + q.length);
    const after = text.slice(idx + q.length);
    el.textContent = "";
    el.appendChild(document.createTextNode(before));
    const mark = document.createElement("mark");
    mark.textContent = hit;
    el.appendChild(mark);
    el.appendChild(document.createTextNode(after));
  });
}
async function validateReview(){
  await ensureSaved();
  const out = await api("/api/validate");
  $("errors").textContent = out.ok ? "All 44 cards are complete." : (out.errors || []).join("\\n");
  state.boot.progress = out.progress;
  renderProgress();
}
async function finishReview(){
  await ensureSaved();
  const personal = window.confirm("Confirm that you personally reviewed all 44 cards.");
  if (!personal) return;
  const noAi = window.confirm("Confirm that no hidden identity file and no external AI were used to assign labels.");
  if (!noAi) return;
  const out = await api("/api/finish", { personal_review_confirmed:true, no_mapping_or_external_ai_confirmed:true });
  if (!out.ok) {
    $("errors").textContent = (out.errors || []).join("\\n");
    return;
  }
  $("errors").textContent = "Review finished. Ingestion remains unauthorized.";
}
window.addEventListener("beforeunload", function(ev){
  if (state.dirty) { ev.preventDefault(); ev.returnValue = ""; }
});
async function start(){
  state.boot = await api("/api/bootstrap");
  setTheme(state.boot.ui.theme || "light");
  applyFont();
  const jump = $("jump");
  state.boot.card_ids.forEach(function(id){
    const opt = document.createElement("option");
    opt.value = id; opt.textContent = id; jump.appendChild(opt);
  });
  jump.onchange = function(){ go(state.boot.card_ids.indexOf(jump.value)); };
  $("prev").onclick = function(){ go(state.idx - 1); };
  $("next").onclick = function(){ go(state.idx + 1); };
  $("smaller").onclick = async function(){
    const next = Math.max(0.85, (state.boot.ui.font_scale || 1) - 0.1);
    state.boot.ui = await api("/api/ui-state", { font_scale: next });
    applyFont();
  };
  $("larger").onclick = async function(){
    const next = Math.min(1.6, (state.boot.ui.font_scale || 1) + 0.1);
    state.boot.ui = await api("/api/ui-state", { font_scale: next });
    applyFont();
  };
  $("theme").onclick = async function(){
    const next = (state.boot.ui.theme === "dark") ? "light" : "dark";
    state.boot.ui = await api("/api/ui-state", { theme: next });
    setTheme(next);
  };
  $("find").oninput = applyFind;
  const startId = state.boot.ui.last_card_id || "CARD-001";
  state.idx = Math.max(0, state.boot.card_ids.indexOf(startId));
  await go(state.idx);
}
start().catch(function(err){ document.body.textContent = "Unable to start review interface."; });
</script>
</body>
</html>
"""


def _json_bytes(payload: dict[str, Any], status: int = 200) -> tuple[int, bytes]:
    return status, json.dumps(payload).encode("utf-8")


def make_handler(session: ReviewSession):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            message = fmt % args if args else str(fmt)
            lowered = message.lower()
            if "question" in lowered or "context" in lowered or "notes" in lowered:
                return
            super().log_message("%s", "ok")

        def _host_ok(self) -> bool:
            host = (self.headers.get("Host") or "").split(":")[0]
            return host in {"127.0.0.1", "localhost"}

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            data = json.loads(raw.decode("utf-8") or "{}")
            if not isinstance(data, dict):
                raise PerformanceDropProtocolError("invalid json")
            return data

        def do_GET(self) -> None:  # noqa: N802
            if not self._host_ok():
                self._send(403, b'{"error":"local host only"}', "application/json")
                return
            path = urlparse(self.path).path
            try:
                if path == "/":
                    self._send(200, UI_HTML.encode("utf-8"), "text/html; charset=utf-8")
                    return
                if path == "/api/bootstrap":
                    status, body = _json_bytes(session.bootstrap())
                    self._send(status, body, "application/json")
                    return
                if path.startswith("/api/card/"):
                    card_id = path.rsplit("/", 1)[-1]
                    status, body = _json_bytes(session.card(card_id))
                    self._send(status, body, "application/json")
                    return
                self._send(404, b'{"error":"not found"}', "application/json")
            except (PerformanceDropProtocolError, PerformanceDropAuthorizationError, KeyError, json.JSONDecodeError) as exc:
                self._send(400, json.dumps({"error": "request failed"}).encode(), "application/json")
                del exc

        def do_POST(self) -> None:  # noqa: N802
            if not self._host_ok():
                self._send(403, b'{"error":"local host only"}', "application/json")
                return
            path = urlparse(self.path).path
            try:
                data = self._read_json()
                if path == "/api/save":
                    card_id = str(data.get("card_id") or "")
                    status, body = _json_bytes(session.save_card(card_id, data))
                    self._send(status, body, "application/json")
                    return
                if path == "/api/ui-state":
                    status, body = _json_bytes(session.save_ui_state(data))
                    self._send(status, body, "application/json")
                    return
                if path == "/api/validate":
                    status, body = _json_bytes(session.validate_review())
                    self._send(status, body, "application/json")
                    return
                if path == "/api/finish":
                    status, body = _json_bytes(
                        session.finish(
                            personal_review_confirmed=bool(data.get("personal_review_confirmed")),
                            no_mapping_or_external_ai_confirmed=bool(data.get("no_mapping_or_external_ai_confirmed")),
                        )
                    )
                    self._send(status, body, "application/json")
                    return
                self._send(404, b'{"error":"not found"}', "application/json")
            except (PerformanceDropProtocolError, PerformanceDropAuthorizationError, KeyError, json.JSONDecodeError, ValueError):
                self._send(400, json.dumps({"error": "request failed"}).encode(), "application/json")

    return Handler


def serve_review(session: ReviewSession, *, host: str = "127.0.0.1", port: int = 0) -> ThreadingHTTPServer:
    if host != "127.0.0.1":
        raise PerformanceDropAuthorizationError("review server must bind only to 127.0.0.1")
    httpd = ThreadingHTTPServer((host, port), make_handler(session))
    bound_host, _bound_port = httpd.server_address
    if bound_host != "127.0.0.1":
        httpd.server_close()
        raise PerformanceDropAuthorizationError("review server must bind only to 127.0.0.1")
    return httpd


def local_url(httpd: ThreadingHTTPServer) -> str:
    host, port = httpd.server_address
    return f"http://{host}:{port}/"
