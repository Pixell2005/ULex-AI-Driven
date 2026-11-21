import { useState } from "react";
import { createRoot } from "react-dom/client";
import ReadingWorkspace from "../src/components/ReadingWorkspace";
import { cases, navigationQuestions } from "./reading-layout-fixtures";
import "../src/index.css";
function Preview() {
  const name = new URLSearchParams(location.search).get("case");
  const fixture = cases.find(c => c.name === name) ?? cases[0];
  const questions = name === "navigation" ? navigationQuestions : fixture.questions;
  const [current, setCurrent] = useState(0);
  const [answers, setAnswers] = useState<Record<number, number>>({});
  return <main className="bg-page" style={{ minHeight: "100dvh", padding: "24px", marginLeft: innerWidth >= 1024 ? "240px" : 0 }}>
    <header style={{ marginBottom: "24px" }}>Synthetic Reading layout fixture — no API requests</header>
    <ReadingWorkspace passage={name === "navigation" ? cases[4].passage : fixture.passage} instruction="Read the passage and choose one answer."
      questions={questions} current={current} selected={answers[current]} disabled={false} onSelect={i => setAnswers(a => ({ ...a, [current]: i }))}
      navigation={<div className="flex gap-3"><button className="px-4 py-3 rounded-xl border border-gray-200" onClick={() => setCurrent(q => Math.max(0, q - 1))}>Previous</button><button className="flex-1 bg-brand-600 text-white py-3 rounded-xl" onClick={() => setCurrent(q => Math.min(questions.length - 1, q + 1))}>{current === questions.length - 1 ? "Submit Practice" : "Next"}</button></div>} />
  </main>;
}
createRoot(document.getElementById("root")!).render(<Preview />);
