import { color, fontFamily, stroke } from "../design-system/tokens";

type Anchor = "start" | "middle" | "end";
type Weight = 400 | 700;
type Style = "normal" | "italic";

export function Label({
  x,
  y,
  children,
  size,
  weight = 400,
  anchor = "start",
  fontStyle = "normal",
  fill = color.ink,
}: {
  x: number;
  y: number;
  children: string;
  size: number;
  weight?: Weight;
  anchor?: Anchor;
  fontStyle?: Style;
  fill?: string;
}) {
  return (
    <text
      x={x}
      y={y}
      fill={fill}
      fontFamily={fontFamily}
      fontSize={size}
      fontWeight={weight}
      fontStyle={fontStyle}
      textAnchor={anchor}
    >
      {children}
    </text>
  );
}

export function Arrow({
  x1,
  y1,
  x2,
  y2,
  tone = color.ink,
  weight = stroke.rule,
  head = 4.5,
  dashed = false,
}: {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  tone?: string;
  weight?: number;
  head?: number;
  dashed?: boolean;
}) {
  const angle = Math.atan2(y2 - y1, x2 - x1);
  const spread = 0.42;
  const neck = head * 0.72;
  const baseX = x2 - neck * Math.cos(angle);
  const baseY = y2 - neck * Math.sin(angle);
  const left = [x2 - head * Math.cos(angle - spread), y2 - head * Math.sin(angle - spread)];
  const right = [x2 - head * Math.cos(angle + spread), y2 - head * Math.sin(angle + spread)];
  const points = `${x2.toFixed(2)},${y2.toFixed(2)} ${left[0].toFixed(2)},${left[1].toFixed(2)} ${right[0].toFixed(2)},${right[1].toFixed(2)}`;
  return (
    <g>
      <line
        x1={x1}
        y1={y1}
        x2={baseX}
        y2={baseY}
        stroke={tone}
        strokeWidth={weight}
        strokeDasharray={dashed ? "4 2.4" : undefined}
        fill="none"
      />
      <polygon points={points} fill={tone} stroke="none" />
    </g>
  );
}

export function HRule({ x1, x2, y, weight = stroke.rule }: { x1: number; x2: number; y: number; weight?: number }) {
  return <line x1={x1} y1={y} x2={x2} y2={y} stroke={color.rule} strokeWidth={weight} fill="none" />;
}

export function DocumentStack({
  x,
  y,
  w,
  h,
  accent = color.ink,
}: {
  x: number;
  y: number;
  w: number;
  h: number;
  accent?: string;
}) {
  const step = 2.6;
  const frontY = y + 2 * step;
  return (
    <g>
      {[2, 1, 0].map((layer) => (
        <rect
          key={layer}
          x={x + layer * step}
          y={y + (2 - layer) * step}
          width={w}
          height={h}
          fill={layer === 0 ? color.paper : "#F3F3F3"}
          stroke={color.ink}
          strokeWidth={0.7}
        />
      ))}
      <rect x={x + 4} y={frontY + 4} width={w * 0.42} height={2.4} fill={accent} stroke="none" />
      {[0.38, 0.54, 0.7].map((fraction) => (
        <line
          key={fraction}
          x1={x + 4}
          x2={x + w - 5}
          y1={frontY + h * fraction}
          y2={frontY + h * fraction}
          stroke={color.hairline}
          strokeWidth={0.7}
          fill="none"
        />
      ))}
    </g>
  );
}

export function RankedNotes({ x, y, w, row }: { x: number; y: number; w: number; row: number }) {
  const fractions = [1, 0.74, 0.52, 0.34];
  const badge = 9;
  return (
    <g>
      {fractions.map((fraction, index) => {
        const top = y + index * row;
        return (
          <g key={fraction}>
            <rect x={x} y={top} width={badge} height={badge} fill={color.stage} stroke="none" />
            <Label x={x + badge / 2} y={top + 6.8} size={7} weight={700} anchor="middle" fill={color.white}>
              {String(index + 1)}
            </Label>
            <rect
              x={x + badge + 4}
              y={top + 1.8}
              width={(w - badge - 4) * fraction}
              height={5.4}
              fill={color.barStrong}
              stroke="none"
            />
          </g>
        );
      })}
    </g>
  );
}

const BUDGETS: Array<[string, number]> = [
  ["0", 0.05],
  ["512", 0.18],
  ["1,024", 0.32],
  ["2,048", 0.46],
  ["4,096", 0.62],
  ["8,192", 0.8],
  ["max", 1],
];

export function NestedBudgets({
  x,
  y,
  labelWidth,
  barWidth,
  leading,
}: {
  x: number;
  y: number;
  labelWidth: number;
  barWidth: number;
  leading: number;
}) {
  return (
    <g>
      {BUDGETS.map(([label, fraction], index) => {
        const baseline = y + index * leading;
        return (
          <g key={label}>
            <Label x={x + labelWidth} y={baseline} size={7} anchor="end">
              {label}
            </Label>
            <rect
              x={x + labelWidth + 5}
              y={baseline - 5.4}
              width={8 + (barWidth - 8) * fraction}
              height={5}
              fill={color.barStrong}
              stroke="none"
            />
          </g>
        );
      })}
    </g>
  );
}

export function ChronologicalNotes({
  x,
  y,
  noteWidth = 22,
  gap = 14,
}: {
  x: number;
  y: number;
  noteWidth?: number;
  gap?: number;
}) {
  const width = noteWidth;
  const height = 28;
  return (
    <g>
      {[0, 1, 2].map((index) => {
        const left = x + index * (width + gap);
        return (
          <g key={index}>
            <rect
              x={left}
              y={y}
              width={width}
              height={height}
              fill={color.paper}
              stroke={color.ink}
              strokeWidth={0.7}
            />
            <Label x={left + width / 2} y={y + 9} size={7} weight={700} anchor="middle">
              {String(index + 1)}
            </Label>
            {[0.5, 0.68, 0.84].map((fraction) => (
              <line
                key={fraction}
                x1={left + 3}
                x2={left + width - 3}
                y1={y + height * fraction}
                y2={y + height * fraction}
                stroke={color.hairline}
                strokeWidth={0.6}
                fill="none"
              />
            ))}
            {index < 2 ? (
              <Arrow x1={left + width + 1.5} y1={y + height / 2} x2={left + width + gap - 1.5} y2={y + height / 2} />
            ) : null}
          </g>
        );
      })}
    </g>
  );
}

export function PatientSplit({ x, y, w }: { x: number; y: number; w: number }) {
  const gap = 10;
  const box = (w - gap) / 2;
  return (
    <g>
      <rect x={x} y={y} width={box} height={18} fill={color.wash} stroke={color.ink} strokeWidth={stroke.hairline} />
      <rect
        x={x + box + gap}
        y={y}
        width={box}
        height={18}
        fill={color.paper}
        stroke={color.ink}
        strokeWidth={stroke.hairline}
      />
      <Label x={x + box / 2} y={y + 12.4} size={8} weight={700} anchor="middle">
        192
      </Label>
      <Label x={x + box + gap + box / 2} y={y + 12.4} size={8} weight={700} anchor="middle">
        770
      </Label>
    </g>
  );
}

export function PrefixComparison({ x, y, w }: { x: number; y: number; w: number }) {
  const prefix = w * 0.46;
  const bar = 11;
  return (
    <g>
      <Label x={x} y={y} size={7}>
        Full summary
      </Label>
      <Label x={x + prefix} y={y} size={7} weight={700} anchor="middle" fill={color.ehrHeader}>
        2,048
      </Label>
      <rect x={x} y={y + 4} width={w} height={bar} fill={color.paper} stroke={color.ink} strokeWidth={0.7} />
      <line
        x1={x + prefix}
        y1={y + 2}
        x2={x + prefix}
        y2={y + 4 + bar + 2}
        stroke={color.ehrHeader}
        strokeWidth={1.6}
        fill="none"
      />
      <Label x={x} y={y + 30} size={7}>
        2,048-token prefix
      </Label>
      <rect x={x} y={y + 34} width={prefix} height={bar} fill={color.prefix} stroke={color.ink} strokeWidth={0.7} />
    </g>
  );
}

export function ModelChip({
  x,
  y,
  w,
  label,
  marker,
  markerColor,
}: {
  x: number;
  y: number;
  w: number;
  label: string;
  marker: "circle" | "square" | "diamond";
  markerColor: string;
}) {
  const midY = y + 9;
  const cx = x + 9;
  return (
    <g>
      <rect
        x={x}
        y={y}
        width={w}
        height={18}
        rx={1.5}
        ry={1.5}
        fill={color.paper}
        stroke={color.ink}
        strokeWidth={stroke.hairline}
      />
      {marker === "circle" ? (
        <circle cx={cx} cy={midY} r={3.3} fill={markerColor} stroke={color.ink} strokeWidth={0.45} />
      ) : null}
      {marker === "square" ? (
        <rect x={cx - 3.1} y={midY - 3.1} width={6.2} height={6.2} fill={markerColor} stroke={color.ink} strokeWidth={0.45} />
      ) : null}
      {marker === "diamond" ? (
        <polygon
          points={`${cx},${midY - 4.1} ${cx + 3.6},${midY} ${cx},${midY + 4.1} ${cx - 3.6},${midY}`}
          fill={markerColor}
          stroke={color.ink}
          strokeWidth={0.45}
        />
      ) : null}
      <Label x={x + 18} y={midY + 2.6} size={7}>
        {label}
      </Label>
    </g>
  );
}

export function AnalysisBlock({
  x,
  y,
  w,
  title,
  lines,
  lineHeight,
}: {
  x: number;
  y: number;
  w: number;
  title: string;
  lines: string[];
  lineHeight: number;
}) {
  const bodyTop = y + 14;
  const height = 16 + lines.length * lineHeight;
  return (
    <g>
      <rect x={x} y={y} width={w} height={height} fill={color.paper} stroke={color.ink} strokeWidth={stroke.hairline} />
      <rect x={x} y={y} width={2.2} height={height} fill={color.ink} stroke="none" />
      <Label x={x + 6} y={y + 10} size={7.5} weight={700}>
        {title}
      </Label>
      {lines.map((line, index) => (
        <Label key={line} x={x + 6} y={bodyTop + 8 + index * lineHeight} size={7}>
          {line}
        </Label>
      ))}
    </g>
  );
}
