export type Box = { x: number; y: number; w: number; h: number };

export function intersects(a: Box, b: Box, minGap = 0): boolean {
  const separated =
    a.x + a.w + minGap <= b.x ||
    b.x + b.w + minGap <= a.x ||
    a.y + a.h + minGap <= b.y ||
    b.y + b.h + minGap <= a.y;
  return !separated;
}

export function inside(box: Box, width: number, height: number, pad = 0.4): boolean {
  return box.x >= pad && box.y >= pad && box.x + box.w <= width - pad && box.y + box.h <= height - pad;
}
