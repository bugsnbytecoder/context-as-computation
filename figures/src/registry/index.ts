import type { FigureDefinition } from "../core/types";
import { FIGURE1_HEIGHT, FIGURE1_WIDTH, Figure1 } from "../figures/figure1/Figure1";

export const figureRegistry = {
  figure1: {
    id: "figure1",
    title: "Experimental framework",
    stem: "paper_fig1_design",
    widthPt: FIGURE1_WIDTH,
    heightPt: FIGURE1_HEIGHT,
    Component: Figure1,
  },
} as const satisfies Record<string, FigureDefinition>;

export type FigureId = keyof typeof figureRegistry;

export function getFigure(id: string): FigureDefinition {
  if (!(id in figureRegistry)) {
    const known = Object.keys(figureRegistry).join(", ");
    throw new Error(`Unknown figure "${id}". Known figures: ${known}`);
  }
  return figureRegistry[id as FigureId];
}

export function allFigures(): FigureDefinition[] {
  return Object.values(figureRegistry);
}
