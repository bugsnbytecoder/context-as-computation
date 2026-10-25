import { readFileSync } from "node:fs";
import { openSync } from "fontkit";
import type { Box } from "../src/core/geometry";

export type FontFace = "regular" | "bold" | "italic";

type Opened = ReturnType<typeof openSync>;

const cache = new Map<string, Opened>();

export function openFace(file: string): Opened {
  const existing = cache.get(file);
  if (existing) return existing;
  const opened = openSync(file);
  cache.set(file, opened);
  return opened;
}

export function measureWidth(file: string, text: string, size: number): number {
  const font = openFace(file);
  const run = font.layout(text);
  return (run.advanceWidth / font.unitsPerEm) * size;
}

export function textBox(
  file: string,
  text: string,
  x: number,
  y: number,
  size: number,
  anchor: "start" | "middle" | "end",
): Box {
  const font = openFace(file);
  const run = font.layout(text);
  const width = (run.advanceWidth / font.unitsPerEm) * size;
  let min = 0;
  let max = 0;
  for (const glyph of run.glyphs) {
    min = Math.min(min, glyph.bbox.minY);
    max = Math.max(max, glyph.bbox.maxY);
  }
  const top = y - (max / font.unitsPerEm) * size;
  const height = ((max - min) / font.unitsPerEm) * size;
  const left = anchor === "middle" ? x - width / 2 : anchor === "end" ? x - width : x;
  return { x: left, y: top, w: width, h: height || size };
}

export function faceFile(dir: string, weight: string | null, style: string | null): string {
  if (style === "italic") return `${dir}/TeXGyreTermesX-Italic.otf`;
  if (weight === "700" || weight === "bold") return `${dir}/TeXGyreTermesX-Bold.otf`;
  return `${dir}/TeXGyreTermesX-Regular.otf`;
}

export function fontBytes(file: string): Uint8Array {
  return new Uint8Array(readFileSync(file));
}
