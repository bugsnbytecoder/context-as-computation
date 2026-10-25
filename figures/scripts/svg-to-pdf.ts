import { execFileSync } from "node:child_process";
import { mkdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import path from "node:path";
import { figuresRoot } from "./locate-fonts";

const source = path.join(figuresRoot, "scripts/svg-to-pdf.swift");
const binary = path.join(figuresRoot, ".cache/svg-to-pdf");

function ensureBinary(): void {
  mkdirSync(path.dirname(binary), { recursive: true });
  const sourceTime = statSync(source).mtimeMs;
  let binaryTime = 0;
  try {
    binaryTime = statSync(binary).mtimeMs;
  } catch {
    binaryTime = 0;
  }
  if (binaryTime >= sourceTime) return;
  execFileSync("swiftc", ["-O", "-o", binary, source], { stdio: "inherit" });
}

function freezeDates(file: string): void {
  const fixed = Buffer.from("D:20260101000000Z");
  const original = readFileSync(file);
  const next = Buffer.from(original.toString("latin1").replace(/D:\d{14}Z/g, fixed.toString("latin1")), "latin1");
  if (!next.equals(original)) writeFileSync(file, next);
}

export async function svgToPdf(svg: string, regular: string, bold: string, italic: string): Promise<Uint8Array> {
  ensureBinary();
  const dir = path.join(figuresRoot, ".cache");
  mkdirSync(dir, { recursive: true });
  const svgPath = path.join(dir, "export.svg");
  const pdfPath = path.join(dir, "export.pdf");
  writeFileSync(svgPath, svg);
  execFileSync(binary, [svgPath, pdfPath, regular, bold, italic], { stdio: "inherit" });
  freezeDates(pdfPath);
  return new Uint8Array(readFileSync(pdfPath));
}
