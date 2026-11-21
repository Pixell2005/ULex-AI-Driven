import ExerciseText from "./ExerciseText";
import { useEffect, useRef, type ReactNode } from "react";
import type { ExerciseQuestion } from "../lib/backend";
import "./reading-workspace.css";

type Density = "short" | "medium" | "long";
const density = (lines: number): Density => lines <= 5 ? "short" : lines <= 14 ? "medium" : "long";
// Bounded presentation estimates only. CSS handles actual wrapping and overflow.
export function estimatedLines(text: string, columns = 58) {
  return Math.min(240, text.split(/\r?\n/).reduce((sum, line) => sum + Math.max(1, Math.ceil(line.length / columns)), 0));
}

export function readingLayout(passage: string, questions: ExerciseQuestion[], current: number, instruction: string) {
  const passageLines = estimatedLines(passage);
  const demand = (q: ExerciseQuestion) => estimatedLines(q.question, 42) + estimatedLines(instruction, 48)
    + q.options.reduce((sum, option) => sum + Math.max(2, estimatedLines(option, 38)), 0);
  const demands = questions.map(demand);
  const peak = Math.max(1, ...demands);
  // The peak reserves space across navigation; current content has bounded influence on width.
  const currentDemand = demands[current] ?? peak;
  const questionDemand = peak * .75 + currentDemand * .25;
  const ratio = passageLines / Math.max(1, questionDemand);
  const priority = passageLines > 14 && questionDemand > 20 ? "balanced"
    : ratio > 1.35 ? "passage" : ratio < .7 ? "question" : "balanced";
  const options = questions[current]?.options ?? [];
  return {
    priority,
    passage: density(passageLines),
    question: density(estimatedLines(questions[current]?.question ?? "", 42)),
    options: options.some(option => estimatedLines(option, 38) >= 4) ? "dense"
      : options.some(option => estimatedLines(option, 38) > 1) ? "wrapped" : "compact",
    // Stable across Q1–Q5; short exercises still follow their content naturally.
    workspace: Math.max(passageLines, peak) <= 14 ? "compact" : "extended",
  };
}

// Preserve every character, including separators. Only confident line-start structures receive markup.
export function Passage({ text }: { text: string }) {
  const tokens = text.split(/(\r?\n)/);
  return <div className="reading-passage-text">{tokens.map((line, index) => {
    if (/^\r?\n$/.test(line)) return <span key={index}>{line}</span>;
    const speaker = line.match(/^([\p{Lu}][\p{L}'’.-]*(?: [\p{Lu}][\p{L}'’.-]*){0,2}:)(\s+\S.*)$/u);
    const list = /^\s*(?:[-*•]|\d+[.)])\s+\S/.test(line);
    return <span key={index} className={speaker ? "reading-turn" : list ? "reading-list-line" : undefined}>
      {speaker ? <><strong>{speaker[1]}</strong>{speaker[2]}</> : line}
    </span>;
  })}</div>;
}

interface Props {
  passage: string;
  instruction: string;
  questions: ExerciseQuestion[];
  current: number;
  selected?: number;
  disabled: boolean;
  onSelect: (option: number) => void;
  navigation: ReactNode;
}

export default function ReadingWorkspace({ passage, instruction, questions, current, selected, disabled, onSelect, navigation }: Props) {
  const layout = readingLayout(passage, questions, current, instruction);
  const question = questions[current];
  const questionBody = useRef<HTMLDivElement>(null);
  useEffect(() => { if (questionBody.current) questionBody.current.scrollTop = 0; }, [current]);
  return <div className="reading-shell"><div className="reading-workspace" data-priority={layout.priority} data-workspace={layout.workspace}
    data-passage-density={layout.passage} data-question-density={layout.question} data-option-density={layout.options}>
    <section className="reading-card bg-white rounded-2xl border border-gray-100 shadow-sm" aria-label="Reading Passage">
      <div className="reading-card-header flex items-center gap-2">
        <div className="w-6 h-6 rounded-lg bg-read-bg flex items-center justify-center"><span className="text-read text-xs font-800">P</span></div>
        <h2 className="text-sm font-700 text-gray-700">Reading Passage</h2>
      </div>
      <div className="reading-card-body text-sm text-gray-700" tabIndex={0} role="region" aria-label="Passage text">
        <Passage text={passage} />
      </div>
    </section>
    <section className="reading-card bg-white rounded-2xl border border-gray-100 shadow-sm" aria-label="Current question">
      <div className="reading-card-header"><h2 className="text-xs font-600 text-gray-400 uppercase tracking-wide" aria-live="polite">Question {current + 1} of {questions.length}</h2></div>
      <div className="reading-card-body reading-question-body" ref={questionBody} tabIndex={0} role="region" aria-label="Question and options">
        <p className="text-xs text-gray-500 mb-3 italic">{instruction}</p>
        <ExerciseText className="reading-question font-700 text-gray-900 text-base leading-relaxed" text={question?.question ?? ""} />
        <div className="reading-options">{question?.options.map((option, index) => <button key={index}
          onClick={() => onSelect(index)} disabled={disabled} aria-pressed={selected === index}
          className={`reading-option w-full text-left rounded-xl border-2 text-sm font-500 transition-colors ${selected === index ? "border-read bg-read-bg text-read" : "border-gray-200 hover:border-read/40 hover:bg-read-bg/30 text-gray-700"}`}>
          <span className="font-700 text-gray-400">{String.fromCharCode(65 + index)}.</span><span>{option}</span>
        </button>)}</div>
      </div>
      <div className="reading-navigation">{navigation}</div>
    </section>
  </div></div>;
}
