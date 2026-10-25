import type { ReactElement } from "react";

export type FigureDefinition = {
  id: string;
  title: string;
  stem: string;
  widthPt: number;
  heightPt: number;
  Component: () => ReactElement;
};
