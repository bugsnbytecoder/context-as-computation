import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { intersects, inside } from "../src/core/geometry";
import { FIGURE1_HEIGHT, FIGURE1_WIDTH } from "../src/figures/figure1/Figure1";
import { allFigures, getFigure } from "../src/registry";

describe("figure registry", () => {
  it("lists figure 1 at the manuscript text width", () => {
    const figure = getFigure("figure1");
    expect(figure.stem).toBe("paper_fig1_design");
    expect(figure.widthPt).toBe(468);
    expect(figure.widthPt).toBe(FIGURE1_WIDTH);
    expect(figure.heightPt).toBe(FIGURE1_HEIGHT);
    expect(allFigures().map((item) => item.id)).toContain("figure1");
  });

  it("rejects an unknown figure id", () => {
    expect(() => getFigure("figure9")).toThrow(/Unknown figure/);
  });
});

describe("figure 1 claims", () => {
  const svg = renderToStaticMarkup(createElement(getFigure("figure1").Component));

  it("states the separation of the two interventions", () => {
    expect(svg).toContain("analyzed separately");
    expect(svg).toContain("different interventions");
    expect(svg.toLowerCase()).not.toContain("pooled");
    expect(svg.toLowerCase()).not.toContain("optimal");
    expect(svg).not.toContain("16,384");
  });

  it("keeps the LongHealth lane on the 3B budget curve", () => {
    const start = svg.indexOf('id="longhealth"');
    const end = svg.indexOf('id="ehrnoteqa"');
    expect(start).toBeGreaterThan(0);
    expect(end).toBeGreaterThan(start);
    const lane = svg.slice(start, end).toLowerCase();
    expect(lane).toContain("llama 3.2 3b");
    expect(lane).not.toContain("8b");
    expect(lane).not.toContain("1b");
    expect(lane).toContain("exploratory");
  });
});

describe("geometry helpers", () => {
  it("detects separated and overlapping boxes", () => {
    expect(intersects({ x: 0, y: 0, w: 10, h: 10 }, { x: 12, y: 0, w: 5, h: 5 }, 0.5)).toBe(false);
    expect(intersects({ x: 0, y: 0, w: 10, h: 10 }, { x: 9, y: 0, w: 5, h: 5 }, 0.5)).toBe(true);
    expect(inside({ x: 1, y: 1, w: 10, h: 10 }, 20, 20)).toBe(true);
    expect(inside({ x: -1, y: 1, w: 10, h: 10 }, 20, 20)).toBe(false);
  });
});
