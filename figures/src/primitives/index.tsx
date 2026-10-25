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
}: {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}) {
  const head = 4.5;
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
        stroke={color.ink}
        strokeWidth={stroke.rule}
        fill="none"
      />
      <polygon points={points} fill={color.ink} stroke="none" />
    </g>
  );
}

export function HRule({ x1, x2, y, weight = stroke.rule }: { x1: number; x2: number; y: number; weight?: number }) {
  return <line x1={x1} y1={y} x2={x2} y2={y} stroke={color.rule} strokeWidth={weight} fill="none" />;
}

export function DocumentStack({ x, y, w, h }: { x: number; y: number; w: number; h: number }) {
  const step = 2.4;
  return (
    <g>
      {[2, 1, 0].map((layer) => (
        <rect
          key={layer}
          x={x + layer * step}
          y={y + (2 - layer) * step}
          width={w}
          height={h}
          fill={color.paper}
          stroke={color.ink}
          strokeWidth={stroke.hairline}
        />
      ))}
      {[0.32, 0.5, 0.68].map((fraction) => (
        <line
          key={fraction}
          x1={x + 4}
          x2={x + w - 4}
          y1={y + 2 * step + h * fraction}
          y2={y + 2 * step + h * fraction}
          stroke={color.hairline}
          strokeWidth={0.6}
          fill="none"
        />
      ))}
    </g>
  );
}

export function RankedNotes({ x, y, w, row }: { x: number; y: number; w: number; row: number }) {
  const fractions = [1, 0.78, 0.56, 0.38];
  return (
    <g>
      {fractions.map((fraction, index) => {
        const top = y + index * row;
        return (
          <g key={fraction}>
            <Label x={x} y={top + 6.2} size={7} weight={700}>
              {String(index + 1)}
            </Label>
            <rect
              x={x + 10}
              y={top}
              width={(w - 10) * fraction}
              height={5.2}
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
              x={x + labelWidth + 4}
              y={baseline - 5.4}
              width={Math.max(3, barWidth * fraction)}
              height={4.6}
              fill={color.bar}
              stroke={color.ink}
              strokeWidth={0.45}
            />
          </g>
        );
      })}
    </g>
  );
}

export function ChronologicalNotes({ x, y }: { x: number; y: number }) {
  const width = 22;
  const height = 26;
  const gap = 14;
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
              strokeWidth={stroke.hairline}
            />
            {[0.34, 0.52, 0.7].map((fraction) => (
              <line
                key={fraction}
                x1={left + 3}
                x2={left + width - 3}
                y1={y + height * fraction}
                y2={y + height * fraction}
                stroke={color.hairline}
                strokeWidth={0.55}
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
  const prefix = w * 0.42;
  return (
    <g>
      <Label x={x} y={y} size={7}>
        Full summary
      </Label>
      <rect x={x} y={y + 3} width={w} height={8} fill={color.paper} stroke={color.ink} strokeWidth={stroke.hairline} />
      <Label x={x} y={y + 24} size={7}>
        2,048-token prefix
      </Label>
      <rect x={x} y={y + 27} width={prefix} height={8} fill={color.prefix} stroke={color.ink} strokeWidth={stroke.hairline} />
      <line
        x1={x + prefix}
        y1={y + 3}
        x2={x + prefix}
        y2={y + 11}
        stroke={color.vermillion}
        strokeWidth={stroke.strong}
        fill="none"
      />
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
