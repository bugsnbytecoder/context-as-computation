import { FigureCanvas } from "../../core/canvas";
import { color, stroke, type } from "../../design-system/tokens";
import {
  AnalysisBlock,
  Arrow,
  ChronologicalNotes,
  DocumentStack,
  HRule,
  Label,
  ModelChip,
  NestedBudgets,
  PatientSplit,
  PrefixComparison,
  RankedNotes,
} from "../../primitives";

export const FIGURE1_WIDTH = 468;
export const FIGURE1_HEIGHT = 436;

const COL = {
  construction: { x: 10, w: 104 },
  intervention: { x: 126, w: 140 },
  readers: { x: 278, w: 86 },
  analysis: { x: 376, w: 84 },
} as const;

const LH = { top: 34, height: 158 };
const EHR = { top: 200, height: 158 };
const SHARED = { top: 366, height: 44 };

const SEPARATION = [
  "The settings are analyzed separately because retrieved prefixes and",
  "question-linked discharge summaries are different interventions.",
] as const;

function stageHeaders() {
  const stages = [
    { col: COL.construction, a: "1  Context", b: "construction" },
    { col: COL.intervention, a: "2  Context", b: "intervention" },
    { col: COL.readers, a: "3  Local", b: "readers" },
    { col: COL.analysis, a: "4  Measurement", b: "and analysis" },
  ];
  const gaps = [
    [COL.construction, COL.intervention],
    [COL.intervention, COL.readers],
    [COL.readers, COL.analysis],
  ] as const;
  return (
    <g id="stages">
      {stages.map((stage) => (
        <g key={stage.a}>
          <Label x={stage.col.x} y={12} size={type.stage} weight={700}>
            {stage.a}
          </Label>
          <Label x={stage.col.x + 12} y={22} size={type.stage} weight={700}>
            {stage.b}
          </Label>
        </g>
      ))}
      {gaps.map(([left, right]) => (
        <Arrow key={right.x} x1={left.x + left.w + 3} y1={16} x2={right.x - 5} y2={16} />
      ))}
      <HRule x1={0} x2={FIGURE1_WIDTH} y={28} />
    </g>
  );
}

function laneArrows(centerY: number) {
  const pairs = [
    [COL.construction, COL.intervention],
    [COL.intervention, COL.readers],
    [COL.readers, COL.analysis],
  ] as const;
  return pairs.map(([left, right]) => (
    <Arrow key={`${centerY}-${right.x}`} x1={left.x + left.w + 3} y1={centerY} x2={right.x - 5} y2={centerY} />
  ));
}

function longHealth() {
  const top = LH.top;
  return (
    <g id="longhealth">
      <HRule x1={0} x2={FIGURE1_WIDTH} y={top} />
      <rect x={0} y={top} width={3} height={LH.height} fill={color.blue} stroke="none" />
      <Label x={10} y={top + 13} size={type.lane} weight={700}>
        LongHealth
      </Label>
      <Label x={FIGURE1_WIDTH - 8} y={top + 13} size={type.label} anchor="end">
        Exploratory
      </Label>
      <HRule x1={8} x2={FIGURE1_WIDTH - 8} y={top + 18} weight={stroke.hairline} />

      <DocumentStack x={36} y={top + 26} w={46} h={32} />
      <Label x={COL.construction.x + COL.construction.w / 2} y={top + 72} size={type.label} anchor="middle">
        Fictional same-patient
      </Label>
      <Label x={COL.construction.x + COL.construction.w / 2} y={top + 82} size={type.label} anchor="middle">
        records
      </Label>
      <rect
        x={COL.construction.x}
        y={top + 90}
        width={COL.construction.w}
        height={32}
        fill={color.paper}
        stroke={color.ink}
        strokeWidth={stroke.hairline}
      />
      <Label x={COL.construction.x + 6} y={top + 103} size={type.label}>
        16 patients
      </Label>
      <Label x={COL.construction.x + 6} y={top + 114} size={type.label}>
        160 questions
      </Label>

      <Label x={COL.intervention.x} y={top + 32} size={type.small}>
        Q
      </Label>
      <Arrow x1={COL.intervention.x + 10} y1={top + 29} x2={COL.intervention.x + 22} y2={top + 29} />
      <RankedNotes x={COL.intervention.x + 24} y={top + 24} w={112} row={8} />
      <Label x={COL.intervention.x} y={top + 62} size={type.small}>
        BM25 question-to-note ranking
      </Label>
      <Label x={COL.intervention.x} y={top + 72} size={type.small}>
        Fixed ranking for each item
      </Label>
      <NestedBudgets x={COL.intervention.x} y={top + 88} labelWidth={32} barWidth={100} leading={8.6} />

      <ModelChip
        x={COL.readers.x}
        y={top + 96}
        w={COL.readers.w}
        label="Llama 3.2 3B"
        marker="square"
        markerColor={color.vermillion}
      />
      <Label x={COL.readers.x} y={top + 128} size={type.small}>
        Budget curve
      </Label>

      <AnalysisBlock
        x={COL.analysis.x}
        y={top + 78}
        w={COL.analysis.w}
        title="RQ1"
        lineHeight={10}
        lines={["Accuracy", "Latency", "Peak memory", "across context", "amounts"]}
      />

      {laneArrows(top + 78)}
      <HRule x1={0} x2={FIGURE1_WIDTH} y={top + LH.height} />
    </g>
  );
}

function ehrNoteQa() {
  const top = EHR.top;
  return (
    <g id="ehrnoteqa">
      <rect x={0} y={top} width={1.15} height={EHR.height} fill={color.vermillion} stroke="none" />
      <rect x={2.15} y={top} width={1.15} height={EHR.height} fill={color.vermillion} stroke="none" />
      <Label x={10} y={top + 13} size={type.lane} weight={700}>
        EHRNoteQA
      </Label>
      <Label x={FIGURE1_WIDTH - 8} y={top + 13} size={type.label} anchor="end">
        Held-out confirmation
      </Label>
      <HRule x1={8} x2={FIGURE1_WIDTH - 8} y={top + 18} weight={stroke.hairline} />

      <ChronologicalNotes x={COL.construction.x} y={top + 24} />
      <Label x={COL.construction.x} y={top + 62} size={type.small}>
        Question-linked
      </Label>
      <Label x={COL.construction.x} y={top + 72} size={type.small}>
        discharge summaries
      </Label>
      <Label x={COL.construction.x} y={top + 82} size={type.small}>
        Chronological order
      </Label>
      <PatientSplit x={COL.construction.x} y={top + 90} w={COL.construction.w} />
      <Label x={COL.construction.x} y={top + 120} size={type.small}>
        192 development patients
      </Label>
      <Label x={COL.construction.x} y={top + 130} size={type.small}>
        770 held-out patients
      </Label>
      <Label x={COL.construction.x} y={top + 140} size={type.small}>
        Patient-disjoint
      </Label>

      <PrefixComparison x={COL.intervention.x} y={top + 32} w={COL.intervention.w} />
      <Label x={COL.intervention.x} y={top + 78} size={type.small}>
        Exact prefix comparison
      </Label>
      <Label x={COL.intervention.x} y={top + 90} size={type.small}>
        547 longer items
      </Label>
      <Label x={COL.intervention.x} y={top + 100} size={type.small}>
        223 identical short items
      </Label>

      <ModelChip
        x={COL.readers.x}
        y={top + 28}
        w={COL.readers.w}
        label="Llama 3.2 1B"
        marker="circle"
        markerColor={color.blue}
      />
      <ModelChip
        x={COL.readers.x}
        y={top + 52}
        w={COL.readers.w}
        label="Llama 3.2 3B"
        marker="square"
        markerColor={color.vermillion}
      />
      <ModelChip
        x={COL.readers.x}
        y={top + 76}
        w={COL.readers.w}
        label="Llama 3.1 8B"
        marker="diamond"
        markerColor={color.green}
      />

      <AnalysisBlock
        x={COL.analysis.x}
        y={top + 26}
        w={COL.analysis.w}
        title="RQ2"
        lineHeight={9.2}
        lines={["Model capacity", "Full-minus-2,048", "token effect"]}
      />
      <AnalysisBlock
        x={COL.analysis.x}
        y={top + 90}
        w={COL.analysis.w}
        title="RQ3"
        lineHeight={9.2}
        lines={["Question level,", "note count, and", "record length"]}
      />

      {laneArrows(top + 78)}
      <HRule x1={0} x2={FIGURE1_WIDTH} y={top + EHR.height} />
    </g>
  );
}

function sharedInference() {
  const cells = [
    ["Local 4-bit", "MLX inference"],
    ["One model at a time", "on one Mac"],
    ["Greedy decoding", "at temperature 0"],
    ["64-token", "generation cap"],
    ["Multiple-choice", "answer parsing"],
  ];
  const width = FIGURE1_WIDTH / cells.length;
  return (
    <g id="shared-inference">
      <rect x={0} y={SHARED.top} width={FIGURE1_WIDTH} height={SHARED.height} fill={color.wash} stroke="none" />
      <HRule x1={0} x2={FIGURE1_WIDTH} y={SHARED.top} />
      <HRule x1={0} x2={FIGURE1_WIDTH} y={SHARED.top + SHARED.height} />
      <Label x={FIGURE1_WIDTH / 2} y={SHARED.top + 11} size={type.label} weight={700} anchor="middle">
        Shared inference
      </Label>
      {cells.map((lines, index) => {
        const x = index * width;
        return (
          <g key={lines[0]}>
            {index > 0 ? (
              <line
                x1={x}
                y1={SHARED.top + 16}
                x2={x}
                y2={SHARED.top + SHARED.height - 3}
                stroke={color.hairline}
                strokeWidth={stroke.hairline}
                fill="none"
              />
            ) : null}
            <Label x={x + width / 2} y={SHARED.top + 26} size={type.small} anchor="middle">
              {lines[0]}
            </Label>
            <Label x={x + width / 2} y={SHARED.top + 36} size={type.small} anchor="middle">
              {lines[1]}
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
      {longHealth()}
      {ehrNoteQa()}
      {sharedInference()}
      <g id="separation">
        <Label x={FIGURE1_WIDTH / 2} y={420} size={type.footer} fontStyle="italic" anchor="middle">
          {SEPARATION[0]}
        </Label>
        <Label x={FIGURE1_WIDTH / 2} y={430} size={type.footer} fontStyle="italic" anchor="middle">
          {SEPARATION[1]}
        </Label>
      </g>
    </FigureCanvas>
  );
}
