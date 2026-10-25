import type { ReactNode } from "react";
import { color, fontFamily } from "../design-system/tokens";

type FigureCanvasProps = {
  width: number;
  height: number;
  title: string;
  description: string;
  children: ReactNode;
};

export function FigureCanvas({ width, height, title, description, children }: FigureCanvasProps) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width={`${width}pt`}
      height={`${height}pt`}
      viewBox={`0 0 ${width} ${height}`}
      role="img"
      aria-labelledby="figure-title figure-desc"
    >
      <title id="figure-title">{title}</title>
      <desc id="figure-desc">{description}</desc>
      <rect width={width} height={height} fill={color.paper} />
      <g fontFamily={fontFamily} fill={color.ink}>
        {children}
      </g>
    </svg>
  );
}
