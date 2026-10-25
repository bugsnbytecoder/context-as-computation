import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
import { Resvg } from "@resvg/resvg-js";
import { PNG } from "pngjs";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { allFigures, getFigure } from "../src/registry";
import { ensureFonts, figuresRoot } from "./locate-fonts";
import { svgToPdf } from "./svg-to-pdf";

const manuscriptFigures = path.resolve(figuresRoot, "../docs/manuscript/figures");
const grayscaleDir = path.join(manuscriptFigures, "grayscale");

export function renderFigureSvg(id: string): string {
  const figure = getFigure(id);
  const markup = renderToStaticMarkup(createElement(figure.Component));
  return `<?xml version="1.0" encoding="UTF-8"?>\n${markup}\n`;
}

function grayscalePng(png: Buffer): Buffer {
  const image = PNG.sync.read(png);
  for (let i = 0; i < image.data.length; i += 4) {
    const y = Math.round(0.2126 * image.data[i] + 0.7152 * image.data[i + 1] + 0.0722 * image.data[i + 2]);
    image.data[i] = y;
    image.data[i + 1] = y;
    image.data[i + 2] = y;
  }
  return PNG.sync.write(image);
}

export async function exportFigure(id: string): Promise<void> {
  const figure = getFigure(id);
  const fonts = ensureFonts();
  const svg = renderFigureSvg(id);
  mkdirSync(manuscriptFigures, { recursive: true });
  mkdirSync(grayscaleDir, { recursive: true });
  const stem = path.join(manuscriptFigures, figure.stem);
  writeFileSync(`${stem}.svg`, svg);
  const pdf = await svgToPdf(svg, fonts[0], fonts[1], fonts[2]);
  writeFileSync(`${stem}.pdf`, pdf);
  const widthPx = Math.round((figure.widthPt * 300) / 72);
  const rendered = new Resvg(svg, {
    font: {
      fontFiles: fonts,
      loadSystemFonts: false,
      defaultFontFamily: "TeXGyreTermesX",
    },
    fitTo: { mode: "width", value: widthPx },
    background: "white",
  }).render();
  const png = Buffer.from(rendered.asPng());
  writeFileSync(`${stem}.png`, png);
  writeFileSync(path.join(grayscaleDir, `${figure.stem}.png`), grayscalePng(png));
  console.log(`${figure.id} ${figure.widthPt}pt × ${figure.heightPt}pt → ${stem}.{svg,pdf,png}`);
}

async function main(): Promise<void> {
  const flag = process.argv.indexOf("--figure");
  const ids = flag >= 0 ? [process.argv[flag + 1]] : allFigures().map((figure) => figure.id);
  if (flag >= 0 && !process.argv[flag + 1]) throw new Error("Missing figure id after --figure");
  for (const id of ids) await exportFigure(id);
}

if (process.argv[1] && process.argv[1].endsWith("export-figures.ts")) {
  main().catch((error: unknown) => {
    console.error(error);
    process.exit(1);
  });
}
