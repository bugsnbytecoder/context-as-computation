import type { ReactNode } from "react";
import { FigureCanvas } from "../../core/canvas";
import { color, type } from "../../design-system/tokens";
import {
  Arrow,
  ChronologicalNotes,
  DocumentStack,
  Label,
  NestedBudgets,
  PrefixComparison,
  RankedNotes,
} from "../../primitives";

export const FIGURE1_WIDTH = 468;
export const FIGURE1_HEIGHT = 552;

const FRAME = { x: 4, w: 460 };

const COL = {
  construction: { x: 8, w: 102, a: "1. Context", b: "construction", c: "build the input" },
  intervention: { x: 120, w: 158, a: "2. Context", b: "intervention", c: "change its amount" },
  readers: { x: 288, w: 82, a: "3. Local", b: "readers", c: "read it locally" },
  analysis: { x: 380, w: 78, a: "4. Measurement", b: "and analysis", c: "record the result" },
} as const;

const LH = { top: 50, height: 194, cardY: 70, cardH: 168 };
const EHR = { top: 260, height: 174, cardY: 280, cardH: 148 };
const SHARED = { top: 444, height: 58 };

const SEPARATION = [
  "The settings are analyzed separately because retrieved prefixes and",
  "question-linked discharge summaries are different interventions.",
] as const;

function Card({
  x,
  y,
  w,
  h,
  title,
  bar,
  children,
}: {
  x: number;
  y: number;
  w: number;
  h: number;
  title: string;
  bar: string;
  children?: ReactNode;
}) {
  return (
    <g>
      <rect x={x} y={y} width={w} height={h} fill={color.white} stroke={bar} strokeWidth={1} />
      <rect x={x + 0.5} y={y + 0.5} width={w - 1} height={15} fill={bar} stroke="none" />
      <Label x={x + w / 2} y={y + 10.8} size={7.5} weight={700} anchor="middle" fill={color.white}>
        {title}
      </Label>
      {children}
    </g>
  );
}

function Marker({
  kind,
  cx,
  cy,
  fill,
}: {
  kind: "circle" | "square" | "diamond";
  cx: number;
  cy: number;
  fill: string;
}) {
  if (kind === "circle") {
    return <circle cx={cx} cy={cy} r={3.6} fill={fill} stroke={color.ink} strokeWidth={0.5} />;
  }
  if (kind === "square") {
    return <rect x={cx - 3.3} y={cy - 3.3} width={6.6} height={6.6} fill={fill} stroke={color.ink} strokeWidth={0.5} />;
  }
  return (
    <polygon
      points={`${cx},${cy - 4.4} ${cx + 3.8},${cy} ${cx},${cy + 4.4} ${cx - 3.8},${cy}`}
      fill={fill}
      stroke={color.ink}
      strokeWidth={0.5}
    />
  );
}

function ScreenIcon({ x, y, tone }: { x: number; y: number; tone: string }) {
  return (
    <g>
      <rect x={x} y={y} width={11} height={7.2} fill="none" stroke={tone} strokeWidth={0.85} />
      <line x1={x + 5.5} y1={y + 7.2} x2={x + 5.5} y2={y + 9} stroke={tone} strokeWidth={0.85} />
      <line x1={x + 3.2} y1={y + 9} x2={x + 7.8} y2={y + 9} stroke={tone} strokeWidth={0.85} />
    </g>
  );
}

function CheckIcon({ x, y, tone }: { x: number; y: number; tone: string }) {
  return (
    <g>
      <line x1={x} y1={y + 3.4} x2={x + 2.3} y2={y + 6.2} stroke={tone} strokeWidth={1.15} />
      <line x1={x + 2.3} y1={y + 6.2} x2={x + 7.2} y2={y + 0.8} stroke={tone} strokeWidth={1.15} />
    </g>
  );
}

function ClockIcon({ x, y, tone }: { x: number; y: number; tone: string }) {
  return (
    <g>
      <circle cx={x + 3.6} cy={y + 3.6} r={3.4} fill="none" stroke={tone} strokeWidth={0.85} />
      <line x1={x + 3.6} y1={y + 3.6} x2={x + 3.6} y2={y + 1.5} stroke={tone} strokeWidth={0.85} />
      <line x1={x + 3.6} y1={y + 3.6} x2={x + 5.6} y2={y + 4.8} stroke={tone} strokeWidth={0.85} />
    </g>
  );
}

function ChipIcon({ x, y, tone }: { x: number; y: number; tone: string }) {
  return (
    <g>
      <rect x={x} y={y + 1.2} width={8} height={5.4} fill="none" stroke={tone} strokeWidth={0.85} />
      <line x1={x + 2.6} y1={y + 1.2} x2={x + 2.6} y2={y + 6.6} stroke={tone} strokeWidth={0.7} />
      <line x1={x + 5.2} y1={y + 1.2} x2={x + 5.2} y2={y + 6.6} stroke={tone} strokeWidth={0.7} />
    </g>
  );
}

function flowArrows(y: number, tone: string) {
  const pairs = [
    [COL.construction, COL.intervention],
    [COL.intervention, COL.readers],
    [COL.readers, COL.analysis],
  ] as const;
  return pairs.map(([left, right]) => (
    <Arrow
      key={`${tone}-${right.x}`}
      x1={left.x + left.w + 1.4}
      y1={y}
      x2={right.x - 1.4}
      y2={y}
      tone={tone}
      weight={1.25}
      head={5.4}
    />
  ));
}

function stageHeaders() {
  return (
    <g id="stages">
      {Object.values(COL).map((col) => (
        <g key={col.a}>
          <rect x={col.x} y={0} width={col.w} height={34} fill={color.stage} stroke="none" />
          <Label x={col.x + col.w / 2} y={11} size={8} weight={700} anchor="middle" fill={color.white}>
            {col.a}
          </Label>
          <Label x={col.x + col.w / 2} y={20.6} size={8} weight={700} anchor="middle" fill={color.white}>
            {col.b}
          </Label>
          <Label x={col.x + col.w / 2} y={29.4} size={7} anchor="middle" fill={color.white}>
            {col.c}
          </Label>
        </g>
      ))}
    </g>
  );
}

function longHealth() {
  const { top, height, cardY, cardH } = LH;
  const bar = color.lhHeader;
  return (
    <g id="longhealth">
      <rect x={FRAME.x} y={top} width={FRAME.w} height={height} fill={color.lhWash} stroke={bar} strokeWidth={1} />
      <rect x={FRAME.x} y={top} width={FRAME.w} height={16} fill={bar} stroke="none" />
      <Label x={FRAME.x + 8} y={top + 11.4} size={9} weight={700} fill={color.white}>
        LongHealth
      </Label>
      <Label x={FRAME.x + FRAME.w - 8} y={top + 11.4} size={7.5} weight={700} anchor="end" fill={color.white}>
        Exploratory
      </Label>

      <Card x={COL.construction.x} y={cardY} w={COL.construction.w} h={cardH} title="Records" bar={bar}>
        <DocumentStack x={COL.construction.x + 22} y={cardY + 22} w={50} h={34} accent={bar} />
        <Label x={COL.construction.x + COL.construction.w / 2} y={cardY + 74} size={7} anchor="middle">
          Fictional same-patient
        </Label>
        <Label x={COL.construction.x + COL.construction.w / 2} y={cardY + 84} size={7} anchor="middle">
          records
        </Label>
        <rect x={COL.construction.x + 6} y={cardY + 94} width={COL.construction.w - 12} height={66} fill={color.lhWash} stroke="none" />
        <rect x={COL.construction.x + 6} y={cardY + 94} width={3} height={66} fill={bar} stroke="none" />
        <Label x={COL.construction.x + 16} y={cardY + 118} size={7.5} weight={700}>
          16 patients
        </Label>
        <Label x={COL.construction.x + 16} y={cardY + 138} size={7.5} weight={700}>
          160 questions
        </Label>
      </Card>

      <Card x={COL.intervention.x} y={cardY} w={COL.intervention.w} h={cardH} title="BM25 prefixes" bar={bar}>
        <Label x={COL.intervention.x + 8} y={cardY + 31} size={7} weight={700}>
          Q
        </Label>
        <Arrow
          x1={COL.intervention.x + 18}
          y1={cardY + 28.4}
          x2={COL.intervention.x + 30}
          y2={cardY + 28.4}
          tone={bar}
        />
        <RankedNotes x={COL.intervention.x + 32} y={cardY + 24} w={118} row={12} />
        <Label x={COL.intervention.x + 8} y={cardY + 80} size={7}>
          BM25 question-to-note ranking
        </Label>
        <Label x={COL.intervention.x + 8} y={cardY + 90} size={7}>
          Fixed ranking for each item
        </Label>
        <Label x={COL.intervention.x + 8} y={cardY + 104} size={7} weight={700}>
          Token budgets
        </Label>
        <NestedBudgets x={COL.intervention.x + 8} y={cardY + 116} labelWidth={28} barWidth={108} leading={7.6} />
      </Card>

      <Card x={COL.readers.x} y={cardY} w={COL.readers.w} h={cardH} title="3B reader" bar={bar}>
        <rect
          x={COL.readers.x + 0.6}
          y={cardY + 15.6}
          width={COL.readers.w - 1.2}
          height={cardH - 16.2}
          fill={color.lhWash}
          stroke="none"
        />
        <Marker kind="square" cx={COL.readers.x + COL.readers.w / 2} cy={cardY + 48} fill={color.vermillion} />
        <Label x={COL.readers.x + COL.readers.w / 2} y={cardY + 70} size={8} weight={700} anchor="middle">
          Llama 3.2 3B
        </Label>
        <Label x={COL.readers.x + COL.readers.w / 2} y={cardY + 88} size={7} anchor="middle">
          reads every budget
        </Label>
        <Label x={COL.readers.x + COL.readers.w / 2} y={cardY + 112} size={7.5} weight={700} anchor="middle">
          Budget curve
        </Label>
        <Label x={COL.readers.x + COL.readers.w / 2} y={cardY + 130} size={7.5} weight={700} anchor="middle">
          0 through max
        </Label>
      </Card>

      <Card x={COL.analysis.x} y={cardY} w={COL.analysis.w} h={cardH} title="RQ1" bar={bar}>
        <Label x={COL.analysis.x + 6} y={cardY + 30} size={7}>
          across context
        </Label>
        <Label x={COL.analysis.x + 6} y={cardY + 40} size={7}>
          amounts
        </Label>
        {(
          [
            ["Accuracy", CheckIcon],
            ["Latency", ClockIcon],
            ["Peak memory", ChipIcon],
          ] as const
        ).map(([line, Icon], index) => (
          <g key={line}>
            <rect
              x={COL.analysis.x + 5}
              y={cardY + 50 + index * 36}
              width={COL.analysis.w - 10}
              height={30}
              fill={color.lhWash}
              stroke="none"
            />
            <rect x={COL.analysis.x + 5} y={cardY + 50 + index * 36} width={3} height={30} fill={bar} stroke="none" />
            <Icon x={COL.analysis.x + 12} y={cardY + 60 + index * 36} tone={bar} />
            <Label x={COL.analysis.x + 23} y={cardY + 68.5 + index * 36} size={7.5} weight={700}>
              {line}
            </Label>
          </g>
        ))}
      </Card>
      {flowArrows(cardY + 44, bar)}
    </g>
  );
}

function ehrNoteQa() {
  const { top, height, cardY, cardH } = EHR;
  const bar = color.ehrHeader;
  const readers = [
    { label: "Llama 3.2 1B", kind: "circle" as const, fill: color.blue },
    { label: "Llama 3.2 3B", kind: "square" as const, fill: color.vermillion },
    { label: "Llama 3.1 8B", kind: "diamond" as const, fill: color.green },
  ];
  return (
    <g id="ehrnoteqa">
      <rect x={FRAME.x} y={top} width={FRAME.w} height={height} fill={color.ehrWash} stroke={bar} strokeWidth={1} />
      <rect x={FRAME.x} y={top} width={FRAME.w} height={16} fill={bar} stroke="none" />
      <Label x={FRAME.x + 8} y={top + 11.4} size={9} weight={700} fill={color.white}>
        EHRNoteQA
      </Label>
      <Label x={FRAME.x + FRAME.w - 8} y={top + 11.4} size={7.5} weight={700} anchor="end" fill={color.white}>
        Held-out confirmation
      </Label>

      <Card x={COL.construction.x} y={cardY} w={COL.construction.w} h={cardH} title="Summaries" bar={bar}>
        <ChronologicalNotes x={COL.construction.x + 8} y={cardY + 20} noteWidth={20} gap={12} />
        <Label x={COL.construction.x + 8} y={cardY + 58} size={7}>
          Question-linked
        </Label>
        <Label x={COL.construction.x + 8} y={cardY + 68} size={7}>
          discharge summaries
        </Label>
        <Label x={COL.construction.x + 8} y={cardY + 78} size={7}>
          Chronological order
        </Label>
        <rect x={COL.construction.x + 6} y={cardY + 86} width={COL.construction.w - 12} height={54} fill={color.ehrWash} stroke="none" />
        <rect x={COL.construction.x + 6} y={cardY + 86} width={3} height={54} fill={bar} stroke="none" />
        <Label x={COL.construction.x + 14} y={cardY + 100} size={7} weight={700}>
          192 development patients
        </Label>
        <Label x={COL.construction.x + 14} y={cardY + 112} size={7} weight={700}>
          770 held-out patients
        </Label>
        <Label x={COL.construction.x + 14} y={cardY + 124} size={7} weight={700}>
          Patient-disjoint
        </Label>
      </Card>

      <Card x={COL.intervention.x} y={cardY} w={COL.intervention.w} h={cardH} title="Prefix contrast" bar={bar}>
        <PrefixComparison x={COL.intervention.x + 8} y={cardY + 24} w={COL.intervention.w - 16} />
        <Label x={COL.intervention.x + 8} y={cardY + 82} size={7}>
          Exact prefix comparison
        </Label>
        <rect
          x={COL.intervention.x + 6}
          y={cardY + 88}
          width={COL.intervention.w - 12}
          height={48}
          fill={color.ehrWash}
          stroke="none"
        />
        <Label x={COL.intervention.x + 12} y={cardY + 106} size={8} weight={700}>
          547 longer items
        </Label>
        <Label x={COL.intervention.x + 12} y={cardY + 122} size={7.5}>
          223 identical short items
        </Label>
      </Card>

      <Card x={COL.readers.x} y={cardY} w={COL.readers.w} h={cardH} title="Readers" bar={bar}>
        {readers.map((reader, index) => {
          const y = cardY + 22 + index * 40;
          return (
            <g key={reader.label}>
              <rect x={COL.readers.x + 5} y={y} width={COL.readers.w - 10} height={34} fill={color.ehrWash} stroke="none" />
              <rect x={COL.readers.x + 5} y={y} width={3} height={34} fill={reader.fill} stroke="none" />
              <Marker kind={reader.kind} cx={COL.readers.x + 18} cy={y + 17} fill={reader.fill} />
              <Label x={COL.readers.x + 26} y={y + 19.6} size={7}>
                {reader.label}
              </Label>
            </g>
          );
        })}
      </Card>

      <Card x={COL.analysis.x} y={cardY} w={COL.analysis.w} h={cardH} title="RQ2 · RQ3" bar={bar}>
        <rect x={COL.analysis.x + 5} y={cardY + 22} width={COL.analysis.w - 10} height={56} fill={color.ehrWash} stroke="none" />
        <Label x={COL.analysis.x + 10} y={cardY + 34} size={7.5} weight={700}>
          RQ2
        </Label>
        <Label x={COL.analysis.x + 10} y={cardY + 46} size={7}>
          Model capacity
        </Label>
        <Label x={COL.analysis.x + 10} y={cardY + 56} size={7}>
          Full-minus-2,048
        </Label>
        <Label x={COL.analysis.x + 10} y={cardY + 66} size={7}>
          token effect
        </Label>
        <rect x={COL.analysis.x + 5} y={cardY + 82} width={COL.analysis.w - 10} height={54} fill={color.ehrWash} stroke="none" />
        <Label x={COL.analysis.x + 10} y={cardY + 94} size={7.5} weight={700}>
          RQ3
        </Label>
        <Label x={COL.analysis.x + 10} y={cardY + 106} size={7}>
          Question level,
        </Label>
        <Label x={COL.analysis.x + 10} y={cardY + 116} size={7}>
          note count, and
        </Label>
        <Label x={COL.analysis.x + 10} y={cardY + 126} size={7}>
          record length
        </Label>
      </Card>
      {flowArrows(cardY + 36, bar)}
    </g>
  );
}

function sharedInference() {
  const cells = [
    ["Compute", "Local 4-bit", "MLX inference"],
    ["Schedule", "One model at a time", "on one Mac"],
    ["Decoding", "Greedy decoding", "at temperature 0"],
    ["Length", "64-token", "generation cap"],
    ["Answers", "Multiple-choice", "answer parsing"],
  ];
  const gap = 4;
  const width = (FRAME.w - 8 - gap * (cells.length - 1)) / cells.length;
  return (
    <g id="shared-inference">
      <rect x={FRAME.x} y={SHARED.top} width={FRAME.w} height={SHARED.height} fill={color.white} stroke={color.stage} strokeWidth={1} />
      <rect x={FRAME.x} y={SHARED.top} width={FRAME.w} height={16} fill={color.stage} stroke="none" />
      <ScreenIcon x={FIGURE1_WIDTH / 2 - 48} y={SHARED.top + 3.4} tone={color.white} />
      <Label x={FIGURE1_WIDTH / 2 + 8} y={SHARED.top + 11.4} size={8} weight={700} anchor="middle" fill={color.white}>
        Shared inference
      </Label>
      {cells.map((lines, index) => {
        const x = FRAME.x + 4 + index * (width + gap);
        return (
          <g key={lines[1]}>
            <Label x={x + width / 2} y={SHARED.top + 30} size={7} weight={700} anchor="middle">
              {lines[0]}
            </Label>
            <Label x={x + width / 2} y={SHARED.top + 42} size={7} anchor="middle">
              {lines[1]}
            </Label>
            <Label x={x + width / 2} y={SHARED.top + 52} size={7} anchor="middle">
              {lines[2]}
            </Label>
          </g>
        );
      })}
    </g>
  );
}

export function Figure1() {
  return (
    <FigureCanvas
      width={FIGURE1_WIDTH}
      height={FIGURE1_HEIGHT}
      title="Experimental framework"
      description="LongHealth and EHRNoteQA are separate context interventions under one local-inference framework."
    >
      {stageHeaders()}
      <rect
        x={1.2}
        y={41}
        width={465.6}
        height={SHARED.top + SHARED.height + 6 - 41}
        fill="none"
        stroke={color.ink}
        strokeWidth={0.95}
        strokeDasharray="6 3.2"
      />
      {longHealth()}
      <g id="separation-mark">
        <line
          x1={FRAME.x + 10}
          y1={252}
          x2={168}
          y2={252}
          stroke={color.ink}
          strokeWidth={0.9}
          strokeDasharray="5 3"
        />
        <rect x={176} y={246.5} width={116} height={11} fill={color.white} stroke="none" />
        <Label x={FIGURE1_WIDTH / 2} y={254.6} size={7} anchor="middle">
          Separate settings
        </Label>
        <line
          x1={300}
          y1={252}
          x2={FRAME.x + FRAME.w - 10}
          y2={252}
          stroke={color.ink}
          strokeWidth={0.9}
          strokeDasharray="5 3"
        />
      </g>
      {ehrNoteQa()}
      {sharedInference()}
      <rect x={156} y={35.4} width={156} height={12} fill={color.white} stroke="none" />
      <ScreenIcon x={168} y={36.6} tone={color.ink} />
      <Label x={184} y={44.4} size={7.5} weight={700}>
        Local experiment
      </Label>
      <g id="legend">
        <Arrow x1={118} y1={520} x2={148} y2={520} tone={color.ink} weight={1.15} head={4.6} />
        <Label x={154} y={522.6} size={7}>
          data flow
        </Label>
        <line
          x1={230}
          y1={520}
          x2={262}
          y2={520}
          stroke={color.ink}
          strokeWidth={0.95}
          strokeDasharray="5 3"
        />
        <Label x={268} y={522.6} size={7}>
          experiment boundary
        </Label>
      </g>
      <g id="separation">
        <Label x={FIGURE1_WIDTH / 2} y={536} size={type.footer} fontStyle="italic" anchor="middle">
          {SEPARATION[0]}
        </Label>
        <Label x={FIGURE1_WIDTH / 2} y={546} size={type.footer} fontStyle="italic" anchor="middle">
          {SEPARATION[1]}
        </Label>
      </g>
    </FigureCanvas>
  );
}
