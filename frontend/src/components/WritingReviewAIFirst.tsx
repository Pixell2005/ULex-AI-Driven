import type { EvaluateResponse, LearningReview } from "../lib/backend";
import { useId } from "react";
import WritingTaskContext from "./WritingTaskContext";
import { criteria } from "../lib/writing-ai-first";
import policy from "../../../backend/app/services/writing_v4_policy.json";
import performance from "../../../backend/app/services/writing_ai_first_policy.json";
import WritingCorrections, { useWritingCorrections } from "./WritingCorrections";

const label = (name: string) => name.charAt(0).toUpperCase() + name.slice(1);
const card = "classroom-review-panel min-w-0 rounded-2xl border border-gray-100 bg-white p-4 sm:p-5 space-y-3 break-words [overflow-wrap:anywhere]";
const focusLabel: Record<string, string> = {
  TASK_COVERAGE: "Answering each part of the task", IDEA_DEVELOPMENT: "Explaining your ideas", RELEVANCE: "Keeping to the task",
  GRAMMAR_CONTROL: "Grammar accuracy", SENTENCE_STRUCTURE: "Building clear sentences", PUNCTUATION: "Punctuation",
  WORD_CHOICE: "Choosing words", RANGE: "Using a range of words", REPETITION: "Repeated words",
  SEQUENCING: "Putting ideas in order", COHESION: "Linking ideas", PARAGRAPHING: "Grouping ideas",
};

// Render only validated reviews. Provenance verifies excerpts, not AI claims.
const StudentWords = ({ text }: { text: string }) => <span data-writing-original>{text}</span>;

export default function WritingReviewAIFirst({ review, data, ownerId }: { review: LearningReview; data?: EvaluateResponse; ownerId?: string }) {
  const a = review.ai_assessment!;
  const goalId = useId();
  const metadata = useWritingCorrections(data?.review === review ? data : undefined, ownerId);
  const rows = criteria.map(name => ({ name, row: a.criteria[name] }));
  const well = rows.map(({ name, row }) => {
    return { name, score: row.score, text: row.strength };
  }).filter(r => r.text).sort((x, y) => y.score - x.score)
    .filter((r, i, all) => all.findIndex(other => other.text === r.text) === i).slice(0, 2);
  const priorities = rows.filter(({ row }) => row.guidance || row.corrections.length)
    .sort((x, y) => Number(y.row.finding === "ISSUE_IDENTIFIED") - Number(x.row.finding === "ISSUE_IDENTIFIED") || x.row.score - y.row.score);
  const goals = priorities.slice(0, 2);
  return <section aria-label="Writing assessment" className="classroom-writing-review min-w-0 space-y-5">
    <header><h2 className="text-xl font-700">Your Writing Assessment</h2>
      <p className="text-sm text-gray-600">Writing rubric band: {policy.bands.find(b => b.minimum <= a.score && a.score <= b.maximum)!.label}</p>
      <p className="mt-2 text-sm text-gray-600">Feedback on this {review.task!.level} task. Open the details when you want to learn more.</p>
      <p className="mt-2 text-sm text-gray-600">“Your words” and “Original excerpt” show verified text from your answer. “Suggested corrected excerpt” is an AI suggestion for that excerpt; check that it keeps your meaning. Additional examples and other comments are from AI, not quotations from your answer.</p></header>
    <section aria-label="Writing feedback summary" className="space-y-4">
      <div className={card}><h3 className="font-700">What went well</h3>
        {well.length ? <ul className="space-y-3 text-sm">{well.map(r => <li key={r.name}>
          <p className="font-700">{label(r.name)}</p>{Array.from(r.text!).length > 240 ? <details><summary className="cursor-pointer underline focus-visible:outline-2 focus-visible:outline-offset-4">Read the recorded strength</summary><p data-writing-ai-comment className="whitespace-pre-line leading-relaxed mt-2">{r.text}</p></details> : <p data-writing-ai-comment className="whitespace-pre-line leading-relaxed">{r.text}</p>}
          <p className="text-xs text-gray-500 mt-1">AI-identified strength · {r.score}% · {a.criteria[r.name].finding === "ISSUE_IDENTIFIED" ? "Also has an area to improve" : "No local error identified"}</p>
          <a className="text-sm underline" href={`#${goalId}-${r.name}`}>Compare with your {label(r.name)} feedback and original words below.</a>
        </li>)}</ul> : <p className="text-sm">No separate strength was recorded. You can read each score explanation below.</p>}
      </div>
      <div className={card}><h3 className="font-700">What to improve</h3>
        <div id={`${goalId}-corrections`}><WritingCorrections review={review} metadata={metadata} supplied={Boolean(data?.writing_corrections)} notice={data?.writing_corrections_notice}/></div>
        {priorities.length ? priorities.map(({ name, row }) => <article key={name} className="space-y-2 text-sm border-t first:border-t-0 pt-3">
          <h4 className="font-700">{label(name)} · {row.finding === "ISSUE_IDENTIFIED" ? "A change to make" : "A skill to build — not an error"}</h4>
          <p>{row.focus ? focusLabel[row.focus] : "Developing this skill for the task"}</p>
          <p>{metadata ? `${metadata.items.filter(r => r.criterion === name).length} recorded findings. ` : row.corrections.length ? `${row.corrections.length} saved correction examples. ` : ""}Open {label(name)} below for the score explanation.</p>
        </article>) : <p className="text-sm">No supported change or learning target was recorded for this answer.</p>}
      </div>
      <div className={card} id={goalId}><h3 className="font-700">Next learning goal</h3><p className="text-xs text-gray-500">Practice ideas based on this review</p>
        <ol className="list-decimal pl-5 space-y-4 text-sm">{goals.length ? goals.map(({ name, row }) => <li key={name} className="space-y-2">
          <p className="font-700">{label(name)}</p>
          {row.guidance && <p data-writing-ai-comment className="whitespace-pre-line leading-relaxed">{row.guidance}</p>}
          {!metadata && row.corrections.length ? <div className="rounded-xl bg-gray-50 p-3 space-y-2">
            <p><strong>Practise this excerpt — Original excerpt: </strong><StudentWords text={row.corrections[0].evidence.text}/></p>
            <p data-writing-ai-comment><strong>Suggested corrected excerpt: </strong>{row.corrections[0].corrected_text}</p>
            <p>Use this example to practise one suggested change; it is not a list of all errors. Write a new sentence, then read it to check the meaning.</p>
          </div> : <p><strong>{metadata ? "Use the recorded findings above, then check this task demand: " : "Check this part of your task: "}</strong>{row.performance_basis?.task_expectation ?? review.task!.objective}</p>}
        </li>) : <li className="space-y-2"><p>Optional: write another response to this task:</p><p>{review.task!.objective}</p>
          <p>Before finishing, check: {review.task!.requirements[0].text}</p></li>}</ol>
      </div>
    </section>
    <section aria-label="Writing criterion scores" className="space-y-3">
      <h3 className="font-700">Your scores and feedback</h3>
      {rows.map(({ name, row: r }) => {
        const band = policy.bands.find(b => b.minimum <= r.score && r.score <= b.maximum)!;
        return <details key={name} id={`${goalId}-${name}`} className={card}>
          <summary className="cursor-pointer font-700 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-brand-600"><span className="classroom-criterion-name">{label(name)}</span>{" · "}<span className="classroom-criterion-value">{r.score}%</span>{" · "}<span className="classroom-criterion-band">{band.label}</span></summary>
          <div className="space-y-3 text-sm">
            <p className="text-xs text-gray-500">AI comments and suggestions — compare them with your original words below.</p>
            <p data-writing-ai-comment className="whitespace-pre-line leading-relaxed">{r.explanation}</p>
            {r.strength && (well.some(w => w.name === name) ? <p>AI-identified strength: read the summary above.</p> : <p data-writing-ai-comment><strong>AI-identified strength: </strong>{r.strength}</p>)}
            {r.finding === "NO_ISSUE" && <p>{r.performance_basis ? "No local error requiring correction was identified. This does not imply complete rubric achievement." : "No supported issue identified for this criterion."}</p>}
            {r.guidance && (goals.some(g => g.name === name) ? <p><strong>{r.finding === "NO_ISSUE" ? "Development target — not a correction: " : "Learning target: "}</strong><a className="underline" href={`#${goalId}`}>Read your {label(name)} practice step above.</a></p> :
              <p data-writing-ai-comment><strong>{r.finding === "NO_ISSUE" ? "Development target — not a correction: " : "Learning target: "}</strong>{r.guidance}</p>)}
            {metadata && metadata.items.some(item => item.criterion === name) && <a className="underline text-brand-700" href={`#${goalId}-corrections`}>Read the recorded {label(name)} findings in your answer above.</a>}
            {!metadata && r.corrections.map((c, i) => <div key={i} className="border-t pt-3 space-y-2"><p><strong>Original excerpt: </strong><StudentWords text={c.evidence.text}/></p>
              <p data-writing-ai-comment><strong>Suggested corrected excerpt: </strong>{c.corrected_text}</p><p data-writing-ai-comment>{c.explanation}</p></div>)}
            {!metadata && r.correction_unavailable_reason && <p>A safe local correction was not supplied. Use the explanation and learning target above.</p>}
            <details className="rounded-xl bg-gray-50 p-3 space-y-2"><summary className="cursor-pointer font-600">Why this score? View task, level and original words</summary>
              {r.performance_basis && <div className="space-y-2 mt-3">
                <p><strong>Performance basis: </strong>{performance.kinds[performance.codes[r.performance_basis.code as keyof typeof performance.codes].kind as keyof typeof performance.kinds].label}</p>
                <p><strong>Task expectation: </strong>{r.performance_basis.task_expectation}</p>
                <p><strong>{review.task!.level} rubric expectation: </strong>{r.performance_basis.level_descriptor}</p>
              </div>}
              <blockquote className="mt-3"><strong>Your words: </strong>“<StudentWords text={r.evidence.text}/>”</blockquote>
            </details>
          </div>
        </details>;
      })}
    </section>
    <details className={card}><summary className="cursor-pointer font-700">Task requirements and how your score works</summary>
      <div className="space-y-3 text-sm">
        <WritingTaskContext task={review.task}/>
        <p className="whitespace-pre-line"><strong>Writing prompt: </strong>{review.task!.objective}</p>
        <p>AI assessment for this {review.task!.level} task. Each criterion contributes 25%; the server calculates the total.</p>
        <p>Provisional ULex rubric — awaiting Teacher validation. Excerpts verify the origin of your words; they do not independently prove the AI judgment. Corrections are AI suggestions.</p>
        <p>Relevance: {a.relevance.status.replace(/_/g, " ")}</p><h3 className="font-700">Task requirements</h3>
        {a.coverage.map((r, i) => <article key={r.id} className="space-y-2">
          <p><span aria-hidden="true">{r.status === "FULFILLED" ? "✓" : r.status === "PARTIALLY_FULFILLED" ? "◐" : r.status === "NOT_FULFILLED" ? "○" : "?"} </span><strong>{({ FULFILLED: "Met", PARTIALLY_FULFILLED: "Partially met", NOT_FULFILLED: "Not met", UNCERTAIN: "Not assessable" } as Record<string,string>)[r.status] ?? "Not assessable"}</strong> · {review.task!.requirements[i].text}</p>
          {r.evidence && <blockquote>Your words: “<StudentWords text={r.evidence.text}/>”</blockquote>}
        </article>)}
      </div>
    </details>
  </section>;
}
