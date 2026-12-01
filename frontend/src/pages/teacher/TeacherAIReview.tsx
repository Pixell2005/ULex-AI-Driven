import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router";
import { ArrowLeft } from "lucide-react";
import { useApp } from "../../context/AppContext";
import {
  getMaterialDownloadUrl, getTeacherAIReview, saveTeacherAIReview,
  type TeacherAIReviewDetail, type TeacherAIReviewStatus,
} from "../../lib/backend";
import { userError } from "../../lib/errors";

const section = "space-y-3 rounded-2xl border border-gray-100 bg-white p-5 shadow-sm";

function MaterialLink({ materialId }: { materialId: string }) {
  const [url, setUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function requestLink() {
    setLoading(true);
    setError("");
    try {
      setUrl(await getMaterialDownloadUrl(materialId));
    } catch (err) {
      setError(userError(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="text-sm">
      {url && <a href={url} target="_blank" rel="noopener noreferrer" className="font-600 text-brand-700 underline">Open lesson PDF in a new tab</a>}
      <button
        type="button" onClick={() => void requestLink()} disabled={loading}
        className={"font-600 text-brand-700 disabled:opacity-60 " + (url ? "ml-3" : "")}
      >
        {loading ? "Preparing PDF link…" : url ? "Refresh PDF link" : "Get lesson PDF link"}
      </button>
      {error && <p role="alert" className="mt-1 text-danger">{error}</p>}
    </div>
  );
}

function SavedText({ content, empty }: { content: string | null; empty: string }) {
  return <p className={"whitespace-pre-wrap break-words text-sm leading-relaxed " + (content?.trim() ? "text-gray-800" : "text-gray-500")}>{content?.trim() ? content : empty}</p>;
}

function ReviewEvidence({ exercise }: { exercise: TeacherAIReviewDetail }) {
  const objective = exercise.skill === "reading" || exercise.skill === "listening";
  const sourceLabel = exercise.skill === "reading" ? "Reading passage" : exercise.skill === "listening" ? "Listening script" : "Task context";

  return (
    <>
      {(objective || exercise.source_text) && (
        <section className={section}>
          <h2 className="font-700 text-gray-900">{sourceLabel}</h2>
          <SavedText content={exercise.source_text} empty="The source text is unavailable for this session." />
        </section>
      )}
      {objective ? (
        <section className={section}>
          <h2 className="font-700 text-gray-900">Questions and answer key</h2>
          {exercise.questions.length === 0 ? <p className="text-sm text-gray-500">No questions are available for this session.</p> : (
            <ol className="space-y-4">
              {exercise.questions.map(question => (
                <li key={question.question_index} className="space-y-2 rounded-xl border border-gray-100 p-3">
                  <p className="break-words text-sm font-600 text-gray-900">{question.question_index + 1}. {question.question}</p>
                  <ul className="space-y-1">
                    {question.options.map((option, index) => (
                      <li key={index} className="flex flex-wrap items-baseline gap-x-2 gap-y-1 text-sm text-gray-700">
                        <span className="break-words">{String.fromCharCode(65 + index)}. {option}</span>
                        {question.correct_index === index && <span className="rounded-full bg-success-bg px-2 py-0.5 text-xs font-600 text-success">System key</span>}
                        {question.student_index === index && <span className="rounded-full bg-brand-50 px-2 py-0.5 text-xs font-600 text-brand-700">Student answer</span>}
                      </li>
                    ))}
                  </ul>
                  {(question.correct_index === null || question.student_index === null) && (
                    <p className="text-xs text-gray-500">
                      {question.correct_index === null && "System key unavailable. "}
                      {question.student_index === null && "Student answer unavailable."}
                    </p>
                  )}
                </li>
              ))}
            </ol>
          )}
        </section>
      ) : (
        <section className={section}>
          <h2 className="font-700 text-gray-900">Task</h2>
          <SavedText content={exercise.prompt} empty="The task is unavailable for this session." />
          <h2 className="font-700 text-gray-900">{exercise.skill === "speaking" ? "Student transcript" : "Student response"}</h2>
          <SavedText content={exercise.answer} empty="The submitted response is unavailable for this session." />
        </section>
      )}
      <section className={section}>
        <h2 className="font-700 text-gray-900">System feedback</h2>
        <SavedText content={exercise.feedback} empty="No feedback was saved for this session." />
        {Object.keys(exercise.score_breakdown).length > 0 && (
          <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {Object.entries(exercise.score_breakdown).map(([criterion, score]) => (
              <div key={criterion} className="rounded-lg bg-gray-50 p-2 text-sm">
                <dt className="break-words capitalize text-gray-600">{criterion.replace(/_/g, " ")}</dt>
                <dd className="font-700 text-gray-900">{score}%</dd>
              </div>
            ))}
          </dl>
        )}
        {([["Strengths", exercise.strengths], ["Areas to improve", exercise.improvements]] as const).map(([title, items]) =>
          items.length > 0 && (
            <div key={title}>
              <h3 className="text-sm font-600 text-gray-800">{title}</h3>
              <ul className="list-disc space-y-1 pl-5 text-sm text-gray-700">
                {items.map((item, index) => <li className="break-words" key={index}>{item}</li>)}
              </ul>
            </div>
          ))}
      </section>
    </>
  );
}

function ReviewPage({ studentId, sessionId }: { studentId: string; sessionId: string }) {
  const [exercise, setExercise] = useState<TeacherAIReviewDetail | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [loadError, setLoadError] = useState("");
  const [status, setStatus] = useState<TeacherAIReviewStatus | null>(null);
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState("");
  const [saved, setSaved] = useState(false);
  const saveRequest = useRef<AbortController | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoadError("");
    getTeacherAIReview(studentId, sessionId, controller.signal).then(result => {
      if (controller.signal.aborted) return;
      setExercise(result);
      setStatus(result.review?.status ?? null);
      setNotes(result.review?.notes ?? "");
    }).catch(err => {
      if (!controller.signal.aborted) setLoadError(userError(err));
    });
    return () => {
      controller.abort();
      saveRequest.current?.abort();
    };
  }, [studentId, sessionId, attempt]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const submittedNotes = notes.trim() || null;
    if (!exercise || !status || saveRequest.current || (status === "needs_revision" && !submittedNotes)) return;
    const controller = new AbortController();
    saveRequest.current = controller;
    setSaving(true);
    setSaveError("");
    setSaved(false);
    try {
      const { review } = await saveTeacherAIReview(sessionId, status, submittedNotes, controller.signal);
      if (controller.signal.aborted) return;
      setExercise({ ...exercise, review });
      setNotes(review.notes ?? "");
      setSaved(true);
    } catch (err) {
      if (!controller.signal.aborted) setSaveError(userError(err));
    } finally {
      if (!controller.signal.aborted) {
        saveRequest.current = null;
        setSaving(false);
      }
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5 p-6 lg:p-8">
      <Link to={"/teacher/students/" + studentId} className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700">
        <ArrowLeft size={16} aria-hidden="true" /> Back to Student Analytics
      </Link>
      <h1 className="text-xl font-800 text-gray-900">Review AI Exercise</h1>
      {loadError ? (
        <div role="alert" className={section + " text-sm text-danger"}>
          <p>{loadError}</p>
          <button type="button" className="font-600 text-brand-700" onClick={() => setAttempt(attempt + 1)}>Retry loading exercise</button>
        </div>
      ) : !exercise ? (
        <p role="status" className="text-sm text-gray-500">Loading completed exercise…</p>
      ) : (
        <>
          <section className={section}>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <h2 className="break-words font-700 text-gray-900">{exercise.material_title}</h2>
                <p className="mt-1 break-words text-sm text-gray-600">{exercise.student_name} · {exercise.class_name}</p>
                <p className="text-sm text-gray-600">
                  <span className="capitalize">{exercise.skill}</span>
                  {exercise.level && " · " + exercise.level} · {new Date(exercise.created_at).toLocaleDateString()}
                </p>
              </div>
              <p className="rounded-xl bg-gray-50 px-3 py-2 text-sm text-gray-700">Student score <strong>{exercise.score}%</strong></p>
            </div>
            <MaterialLink materialId={exercise.material_id} />
          </section>
          <ReviewEvidence exercise={exercise} />
          <section className={section}>
            <h2 className="font-700 text-gray-900">Teacher review</h2>
            <p className="text-sm text-gray-600">Your decision is saved separately from the student’s score.</p>
            {exercise.review && (
              <p className="text-sm text-gray-600">
                <strong>{exercise.review.status === "valid" ? "Valid" : "Needs revision"}</strong> · Reviewed {new Date(exercise.review.reviewed_at).toLocaleString()}
              </p>
            )}
            <form onSubmit={submit} className="space-y-3">
              <fieldset className="flex flex-wrap gap-3" disabled={saving}>
                <legend className="mb-1 text-sm font-600 text-gray-800">Decision</legend>
                {([["valid", "Valid"], ["needs_revision", "Needs revision"]] as const).map(([value, label]) => (
                  <label key={value} className="flex cursor-pointer items-center gap-2 rounded-lg border border-gray-200 px-3 py-2 text-sm text-gray-800">
                    <input
                      name="decision" type="radio" value={value} checked={status === value}
                      onChange={() => { setStatus(value); setSaved(false); setSaveError(""); }} className="accent-brand-600"
                    />
                    {label}
                  </label>
                ))}
              </fieldset>
              <div>
                <label htmlFor="teacher-review-notes" className="text-sm font-600 text-gray-800">
                  Notes {status === "needs_revision" ? "(required)" : "(optional)"}
                </label>
                <textarea
                  id="teacher-review-notes" rows={4} maxLength={2000} required={status === "needs_revision"} disabled={saving}
                  className="mt-1 block w-full rounded-xl border border-gray-200 p-3 text-sm text-gray-800 focus-visible:outline-2 focus-visible:outline-brand-600"
                  value={notes} onChange={event => { setNotes(event.target.value); setSaved(false); setSaveError(""); }}
                />
              </div>
              {saveError && <p role="alert" className="text-sm text-danger">{saveError}</p>}
              {saved && <p role="status" className="text-sm text-success">Review saved.</p>}
              <button
                type="submit" disabled={saving || !status || (status === "needs_revision" && !notes.trim())}
                className="rounded-xl bg-brand-600 px-4 py-2 text-sm font-600 text-white hover:bg-brand-700 disabled:opacity-50"
              >
                {saving ? "Saving…" : exercise.review ? "Update review" : "Save review"}
              </button>
            </form>
          </section>
        </>
      )}
    </div>
  );
}

export default function TeacherAIReview() {
  const { id, sessionId } = useParams();
  const { user } = useApp();
  if (!id || !sessionId || !user) return null;
  return <ReviewPage key={user.id + ":" + id + ":" + sessionId} studentId={id} sessionId={sessionId} />;
}
