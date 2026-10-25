import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { PNG } from "pngjs";
import { DOMParser } from "linkedom";
import { inside, intersects, type Box } from "../src/core/geometry";
import { getFigure } from "../src/registry";
import { exportFigure } from "./export-figures";
import { figuresRoot, fontDir } from "./locate-fonts";
import { faceFile, textBox } from "./text-metrics";

const manuscriptFigures = path.resolve(figuresRoot, "../docs/manuscript/figures");
const repoRoot = path.resolve(figuresRoot, "..");
const python = path.join(repoRoot, ".venv/bin/python");

const REQUIRED = [
  "LongHealth",
  "EHRNoteQA",
  "Fictional same-patient",
  "16 patients",
  "160 questions",
  "BM25 question-to-note ranking",
  "Fixed ranking for each item",
  "512",
  "1,024",
  "2,048",
  "4,096",
  "8,192",
  "max",
  "Llama 3.2 3B",
  "Exploratory",
  "Question-linked",
  "discharge summaries",
  "Chronological order",
  "192",
  "770",
  "Patient-disjoint",
  "2,048-token prefix",
  "Full summary",
  "547 longer items",
  "223 identical short items",
  "Llama 3.2 1B",
  "Llama 3.1 8B",
  "Held-out confirmation",
  "Local 4-bit",
  "MLX inference",
  "One model at a time",
  "on one Mac",
  "Greedy decoding",
  "temperature 0",
  "64-token",
  "generation cap",
  "Multiple-choice",
  "answer parsing",
  "RQ1",
  "RQ2",
  "RQ3",
  "Accuracy",
  "Latency",
  "Peak memory",
  "across context",
  "Full-minus-2,048",
  "token effect",
  "Question level",
  "note count",
  "record length",
  "analyzed separately",
  "different interventions",
  "Shared inference",
];

const FORBIDDEN = ["pooled", "optimal", "confirmed harm", "identical context", "8b longhealth", "16,384"];

function fail(message: string): never {
  throw new Error(message);
}

function groupText(svg: string, id: string): string {
  const document = new DOMParser().parseFromString(svg, "image/svg+xml");
  const node = document.getElementById(id);
  if (!node) fail(`Missing SVG group #${id}`);
  return node.textContent ?? "";
}

function checkText(svg: string, width: number, height: number): void {
  const document = new DOMParser().parseFromString(svg, "image/svg+xml");
  const boxes: Array<{ text: string; box: Box }> = [];
  for (const node of document.querySelectorAll("text")) {
    const el = node as Element;
    const text = el.textContent ?? "";
    const size = Number(el.getAttribute("font-size"));
    if (!Number.isFinite(size) || size < 7) fail(`Text smaller than 7pt: "${text}" (${size})`);
    const box = textBox(
      faceFile(fontDir, el.getAttribute("font-weight"), el.getAttribute("font-style")),
      text,
      Number(el.getAttribute("x")),
      Number(el.getAttribute("y")),
      size,
      (el.getAttribute("text-anchor") as "start" | "middle" | "end" | null) ?? "start",
    );
    if (!inside(box, width, height, 0.2)) {
      fail(`Text clipped: "${text}" at ${box.x.toFixed(1)},${box.y.toFixed(1)} ${box.w.toFixed(1)}×${box.h.toFixed(1)}`);
    }
    boxes.push({ text, box });
  }
  for (let i = 0; i < boxes.length; i += 1) {
    for (let j = i + 1; j < boxes.length; j += 1) {
      if (intersects(boxes[i].box, boxes[j].box, 0.35)) {
        fail(`Text overlap: "${boxes[i].text}" and "${boxes[j].text}"`);
      }
    }
  }
  for (const node of document.querySelectorAll("rect,line,polygon,circle")) {
    const el = node as Element;
    const tag = el.tagName.toLowerCase();
    let box: Box;
    if (tag === "rect") {
      box = { x: Number(el.getAttribute("x")), y: Number(el.getAttribute("y")), w: Number(el.getAttribute("width")), h: Number(el.getAttribute("height")) };
    } else if (tag === "line") {
      const x1 = Number(el.getAttribute("x1"));
      const x2 = Number(el.getAttribute("x2"));
      const y1 = Number(el.getAttribute("y1"));
      const y2 = Number(el.getAttribute("y2"));
      box = { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1) || 0.8, h: Math.abs(y2 - y1) || 0.8 };
    } else if (tag === "circle") {
      const r = Number(el.getAttribute("r"));
      box = { x: Number(el.getAttribute("cx")) - r, y: Number(el.getAttribute("cy")) - r, w: r * 2, h: r * 2 };
    } else {
      const values = (el.getAttribute("points") ?? "").trim().split(/[\s,]+/).map(Number);
      const xs = values.filter((_, index) => index % 2 === 0);
      const ys = values.filter((_, index) => index % 2 === 1);
      box = { x: Math.min(...xs), y: Math.min(...ys), w: Math.max(...xs) - Math.min(...xs), h: Math.max(...ys) - Math.min(...ys) };
    }
    if (!inside(box, width, height, -0.2)) fail(`Shape clipped: ${tag} ${JSON.stringify(box)}`);
  }
}

function checkPng(file: string, widthPt: number, heightPt: number, gray: boolean): void {
  const image = PNG.sync.read(readFileSync(file));
  const expectedW = Math.round((widthPt * 300) / 72);
  const expectedH = Math.round((heightPt * 300) / 72);
  if (image.width !== expectedW || Math.abs(image.height - expectedH) > 1) {
    fail(`${file} is ${image.width}×${image.height}, expected ${expectedW}×${expectedH}`);
  }
  let min = 255;
  let max = 0;
  for (let i = 0; i < image.data.length; i += 4) {
    const r = image.data[i];
    const g = image.data[i + 1];
    const b = image.data[i + 2];
    if (gray && (r !== g || g !== b)) fail(`${file} is not grayscale`);
    min = Math.min(min, r);
    max = Math.max(max, r);
  }
  if (max - min < 40) fail(`${file} has no visible contrast`);
}

function checkPdf(file: string, widthPt: number, heightPt: number): void {
  if (!existsSync(python)) fail(`Missing ${python}`);
  const script = `
from pypdf import PdfReader
r = PdfReader(${JSON.stringify(file)})
assert len(r.pages) == 1, len(r.pages)
box = r.pages[0].mediabox
w, h = float(box.width), float(box.height)
assert abs(w - ${widthPt}) < 0.2, w
assert abs(h - ${heightPt}) < 0.2, h
fonts = set()
page = r.pages[0]
font = page["/Resources"]["/Font"].get_object()
for item in font.values():
    fonts.add(str(item.get_object().get("/BaseFont")))
joined = " ".join(sorted(fonts))
assert "TeXGyreTermesX" in joined, joined
text = page.extract_text() or ""
assert "LongHealth" in text and "EHRNoteQA" in text, text[:200]
xobject = page["/Resources"].get_object().get("/XObject")
if xobject:
    for item in xobject.get_object().values():
        subtype = str(item.get_object().get("/Subtype"))
        assert subtype != "/Image", subtype
print("pdf-ok", round(w, 2), round(h, 2), joined)
`;
  execFileSync(python, ["-c", script], { stdio: "inherit" });
}

function rasterize(pdf: string, png: string, dpi: string): void {
  execFileSync("swift", [path.join(figuresRoot, "scripts/rasterize-pdf.swift"), pdf, png, dpi], { stdio: "inherit" });
}

async function main(): Promise<void> {
  await exportFigure("figure1");
  const figure = getFigure("figure1");
  const stem = path.join(manuscriptFigures, figure.stem);
  const svgPath = `${stem}.svg`;
  const svg = readFileSync(svgPath, "utf8");
  if (svg.includes("/Users/") || svg.includes(".env") || svg.includes("HF_TOKEN")) fail("SVG contains a local path or secret");
  const lowered = svg.toLowerCase();
  for (const phrase of REQUIRED) {
    if (!svg.includes(phrase)) fail(`Missing phrase: ${phrase}`);
  }
  for (const phrase of FORBIDDEN) {
    if (lowered.includes(phrase)) fail(`Forbidden phrase: ${phrase}`);
  }
  const longhealth = groupText(svg, "longhealth").toLowerCase();
  if (longhealth.includes("8b") || longhealth.includes("1b")) fail("LongHealth lane names a 1B or 8B reader");
  checkText(svg, figure.widthPt, figure.heightPt);
  checkPng(`${stem}.png`, figure.widthPt, figure.heightPt, false);
  checkPng(path.join(manuscriptFigures, "grayscale", `${figure.stem}.png`), figure.widthPt, figure.heightPt, true);
  checkPdf(`${stem}.pdf`, figure.widthPt, figure.heightPt);
  const cache = path.join(figuresRoot, ".cache/raster");
  mkdirSync(cache, { recursive: true });
  rasterize(`${stem}.pdf`, path.join(cache, "figure1-from-pdf.png"), "144");
  const roundtrip = PNG.sync.read(readFileSync(path.join(cache, "figure1-from-pdf.png")));
  const expectedW = Math.round((figure.widthPt * 144) / 72);
  if (Math.abs(roundtrip.width - expectedW) > 2) fail(`PDF raster width ${roundtrip.width}`);
  if (statSync(svgPath).size < 2000) fail("SVG is unexpectedly small");
  console.log("figure validation passed");
}

main().catch((error: unknown) => {
  console.error(error);
  process.exit(1);
});
