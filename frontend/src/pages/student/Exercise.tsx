import ReadingWorkspace from "../../components/ReadingWorkspace";
import ExerciseGenerating from "../../components/ExerciseGenerating";
import ExerciseText from "../../components/ExerciseText";
import { evaluationWaitMs, safeError, userError, UserSafeError } from "../../lib/errors";
import { useState, useEffect, useLayoutEffect, useRef, useMemo, type ReactNode } from "react";
import { useNavigate, useLocation, useParams } from "react-router";
import { ArrowLeft, ArrowRight, Play, Pause, Mic, Square, RotateCcw, Clock, Volume2, Loader2, AlertCircle } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";
import { evaluateExercise, getSpeakingTranscript, transcribeAudio, type ExerciseResponse } from "../../lib/backend";
import WritingTaskContext from "../../components/WritingTaskContext";
import { audioForSession } from "../../lib/listening-audio";
import { generateForAction } from "../../lib/practice-generation";
import { abandonSpeaking, evaluateResumedSpeaking, freshSpeakingAction, getPendingSpeaking } from "../../lib/speaking-pending";
import PracticeLeaveGuard from "../../components/PracticeLeaveGuard";
import { useSpeakingRecorder, recordingFilename } from "../../lib/speaking-recorder";
import { writingPolicy, writingWordCount } from "../../lib/writing-policy";
import { getEvaluationStatus, readEvaluationDraft, storeEvaluationDraft, updateEvaluationDraftDeadline, writingSnapshot, type EvaluationDraft } from "../../lib/evaluation-status";
import EvaluationStatusNotice, { type EvaluationNotice } from "../../components/EvaluationStatusNotice";

// ── Component ─────────────────────────────────────────────────────────────────

export default function Exercise() {
  const { state, search } = useLocation();
  const { materialId } = useParams();
  const { user } = useApp();
  const skill = state?.skill ?? (new URLSearchParams(search).get("skill") === "speaking" ? "speaking" : "reading");
  const scope = skill === "writing" || skill === "speaking"
    ? JSON.stringify([user?.id, materialId, skill, user?.level, state?.practiceActionId])
    : "objective";
  return <ExerciseSession key={scope} />;
}

function ExerciseSession() {
  const navigate = useNavigate();
  const location = useLocation();
  // materialId comes from the URL: /student/practice/:chapterId/:materialId/exercise
  const { materialId } = useParams<{ chapterId: string; materialId: string }>();
  const { user } = useApp();
  const { skill = new URLSearchParams(location.search).get("skill") === "speaking" ? "speaking" : "reading", materialTitle = "Practice Material", chapterTitle = "Chapter" } =
    (location.state as any) ?? {};

  // ── AI exercise state ──────────────────────────────────────────────────────
  const [aiExercise, setAiExercise] = useState<ExerciseResponse | null>(null);
  const [aiLoading, setAiLoading] = useState(true);
  const [aiError, setAiError] = useState<UserSafeError | null>(null);
  const [generationAttempt, setGenerationAttempt] = useState(0);
  const level = user?.level ?? "";
  const productive = skill === "writing" || skill === "speaking";
  const [fallbackActionId] = useState(() => crypto.randomUUID());
  const routeActionId = location.state?.practiceActionId;
  const practiceActionId = routeActionId ?? fallbackActionId;
  const actionReady = !productive || Boolean(routeActionId);
  const actionKey = JSON.stringify([user?.id, practiceActionId, materialId, skill, level]);
  useEffect(() => {
    if (!routeActionId) {
      navigate(location.pathname + location.search, { replace: true, state: { ...(location.state as any ?? {}), practiceActionId } });
    }
  }, [practiceActionId, routeActionId, location.pathname, location.search, location.state, navigate]);

  // ── Answer / interaction state ─────────────────────────────────────────────
  const [currentQ, setCurrentQ] = useState(0);
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [audioPlaying, setAudioPlaying] = useState(false);
  const [audioTime, setAudioTime] = useState(0);
  const [audioDuration, setAudioDuration] = useState(0);
  const [writingText, setWritingText] = useState("");

  // ── Listening TTS state ───────────────────────────────────────────────────────
  // audioUrl holds the blob objectURL for the generated MP3.
  // It is revoked when the component unmounts or a new audio is generated.
  const [audioUrl,    setAudioUrl]    = useState<string | null>(null);
  const [ttsLoading,  setTtsLoading]  = useState(false);
  const [ttsError,    setTtsError]    = useState("");
  // Hidden <audio> element ref — the Play/Pause button drives this.
  const audioElRef = useRef<HTMLAudioElement | null>(null);

  // ── Speaking-specific state ────────────────────────────────────────────────
  const recording = useSpeakingRecorder(actionKey);
  const [transcript, setTranscript] = useState<string | null>(null);
  const isRecording = recording.status === "recording";
  const recordingTime = recording.seconds;
  const hasRecording = Boolean(recording.blob || transcript);
  const [transcriptionReceipt, setTranscriptionReceipt] = useState<string | null>(null);
  const [transcriptVersion, setTranscriptVersion] = useState(0);
  const receiptRef = useRef<string | null>(null);
  const speakingSessionRef = useRef<string | null>(null);
  const recordingRequestRef = useRef<string | null>(null);
  const transcriptionPendingRef = useRef(false);
  const transcriptionEpochRef = useRef(0);
  const transcriptionAbortRef = useRef<AbortController | null>(null);
  const [transcribing, setTranscribing] = useState(false);
  const [transcribeError, setTranscribeError] = useState("");
  const [speakingPhase, setSpeakingPhase] = useState<"NEW" | "GENERATED" | "TRANSCRIBED" | "COMPLETED">("NEW");

  // ── Session tracking ───────────────────────────────────────────────────────
  const sessionStartRef = useRef<number>(Date.now());
  const [submitting, setSubmitting] = useState(false);
  const [submitPhase, setSubmitPhase] = useState<"saving" | "transcribing" | "evaluating">("saving");
  const [submitError, setSubmitError] = useState("");
  const [restoreDraft] = useState(() => productive && user?.id && routeActionId
    ? readEvaluationDraft(actionKey, skill, materialId, level) : null);
  const [draft, setDraft] = useState(restoreDraft);
  const [notice, setNotice] = useState<EvaluationNotice>(restoreDraft?.checkAfter ? "BUSY" : "CHECK");
  const [checking, setChecking] = useState(false);
  const [retryTicket, setRetryTicket] = useState<string>();
  const [checkAfter, setCheckAfter] = useState(restoreDraft?.checkAfter ?? 0);
  const [submitAvailable, setSubmitAvailable] = useState(false);
  const evaluationOperation = useRef<AbortController | null>(null);


  const skillLabel = skill.charAt(0).toUpperCase() + skill.slice(1);

  const objectiveQuestions = aiExercise?.questions?.length ? aiExercise.questions :
    aiExercise?.options ? [{ question_index: 0, question: aiExercise.question, options: aiExercise.options }] : [];
  const totalQuestions = objectiveQuestions.length || 1;
  const allAnswered = objectiveQuestions.length > 0 && objectiveQuestions.every(q => answers[q.question_index] !== undefined);
  const submittingRef = useRef(false);
  const [completed, setCompleted] = useState(false);
  const freshStart = useMemo(() => skill === "speaking" ? freshSpeakingAction() : null, [skill, materialId, user?.id, level, practiceActionId]);
  const completedRef = useRef(false);
  const completeLeave = () => { completedRef.current = true; setCompleted(true); };
  function renderExercise(content: ReactNode) {
    return <>{content}<PracticeLeaveGuard enabled={Boolean(aiExercise || draft) && !completed} completed={completedRef}
      recoverable={Boolean(draft)} beforeLeave={skill === "speaking" && !draft ? async () => {
        if (submittingRef.current) throw new Error("Practice is busy");
        if (aiExercise?.session_id) await abandonSpeaking(aiExercise.session_id);
      } : undefined} /></>;
  }

  useLayoutEffect(() => () => {
    evaluationOperation.current?.abort();
    evaluationOperation.current = null;
  }, []);

  useEffect(() => {
    if (!checkAfter) return;
    const timer = setTimeout(() => setCheckAfter(0), Math.max(0, checkAfter - Date.now()));
    return () => clearTimeout(timer);
  }, [checkAfter]);

  function openSavedEvaluation(sessionId: string) {
    storeEvaluationDraft(actionKey, null);
    completeLeave();
    if (skill === "speaking") setSpeakingPhase("COMPLETED");
    // A browser Back action must not reopen the completed exercise as a fresh start.
    navigate(`/student/result?session=${encodeURIComponent(sessionId)}`, { replace: true });
  }

  function waitToCheck(delay: number) {
    const deadline = Date.now() + delay;
    setCheckAfter(deadline);
    updateEvaluationDraftDeadline(actionKey, deadline);
  }

  async function checkEvaluation(currentDraft: EvaluationDraft) {
    if (evaluationOperation.current || Date.now() < checkAfter) return;
    const operation = new AbortController();
    evaluationOperation.current = operation;
    setChecking(true);
    setRetryTicket(undefined);
    setSubmitAvailable(false);
    try {
      const result = await getEvaluationStatus(currentDraft.sessionId, operation.signal);
      if (evaluationOperation.current !== operation) return;
      if (result.status === "COMPLETED") {
        openSavedEvaluation(currentDraft.sessionId);
        return;
      }
      if (result.status === "BUSY") waitToCheck(evaluationWaitMs);
      if (!aiExercise && currentDraft.skill === "speaking") {
        const pending = await getPendingSpeaking(materialId!, operation.signal);
        if (evaluationOperation.current !== operation) return;
        if (pending?.session_id !== currentDraft.sessionId || pending.level !== level || pending.evaluation_state !== "pending") {
          setNotice("UNAVAILABLE");
          return;
        }
        const saved = await getSpeakingTranscript(currentDraft.sessionId, operation.signal);
        if (evaluationOperation.current !== operation) return;
        if (saved.completed) { openSavedEvaluation(currentDraft.sessionId); return; }
        if (!saved.receipt || saved.version !== currentDraft.transcriptVersion || saved.transcript !== pending.transcript) {
          setNotice("CONFLICT");
          return;
        }
        speakingSessionRef.current = pending.session_id;
        setTranscriptionReceipt(saved.receipt);
        setAiExercise(pending);
        setTranscript(pending.transcript);
        setSpeakingPhase("TRANSCRIBED");
      } else if (!aiExercise && currentDraft.skill === "writing") {
        setAiExercise(currentDraft.exercise);
        setWritingText(currentDraft.answer);
      }
      setNotice(result.status);
      if (result.status === "RETRY_REQUIRED") setRetryTicket(result.retry_ticket);
    } catch (error) {
      if (evaluationOperation.current !== operation) return;
      const failure = safeError(error);
      setNotice(failure.code === "ACCESS_DENIED" || failure.status === 404 ? "ACCESS_DENIED" : "UNAVAILABLE");
    } finally {
      if (evaluationOperation.current === operation) {
        evaluationOperation.current = null;
        setChecking(false);
      }
    }
  }

  async function submitProductive(ticket?: string) {
    const sessionId = aiExercise?.session_id;
    if (!sessionId || evaluationOperation.current || (draft && !submitAvailable && (!ticket || ticket !== retryTicket))) return;
    const speaking = skill === "speaking";
    const resumed = restoreDraft?.skill === "speaking";
    if (speaking && (!transcript || !transcriptionReceipt)) return;
    const answer = draft?.skill === "writing" ? draft.answer : writingText;
    if (!speaking && (writingWordCount(answer) < writingPolicy(aiExercise.level).minimum || Array.from(answer).length > 10000)) {
      setSubmitError("Check the word minimum and keep your answer within 10,000 characters.");
      return;
    }
    const duration = draft?.skill === "writing" ? draft.duration : Math.min(86400, Math.round((Date.now() - sessionStartRef.current) / 1000));
    const currentDraft: EvaluationDraft = draft ?? (speaking ? { skill, sessionId, transcriptVersion }
      : { skill: "writing", sessionId, answer, duration, exercise: writingSnapshot(aiExercise) });
    const operation = new AbortController();
    evaluationOperation.current = operation;
    storeEvaluationDraft(actionKey, currentDraft);
    setDraft(currentDraft);
    setRetryTicket(undefined);
    setSubmitAvailable(false);
    setSubmitting(true);
    setSubmitPhase("evaluating");
    setSubmitError("");
    try {
      const options = { signal: operation.signal, retryTicket: ticket };
      const result = resumed ? await evaluateResumedSpeaking(sessionId, transcriptionReceipt!, options) : await evaluateExercise(
        speaking ? { session_id: sessionId, transcription_receipt: transcriptionReceipt! }
          : { session_id: sessionId, answer, duration_seconds: duration }, options);
      if (evaluationOperation.current !== operation) return;
      if (result.session_id === sessionId && result.skill === skill) openSavedEvaluation(sessionId);
      else setNotice("UNCERTAIN");
    } catch (error) {
      if (evaluationOperation.current !== operation) return;
      const failure = safeError(error);
      switch (failure.code) {
        case "EVALUATION_BUSY":
          setNotice("BUSY");
          waitToCheck(failure.retryAfterMs ?? evaluationWaitMs);
          break;
        case "ACCESS_DENIED": setNotice("ACCESS_DENIED"); break;
        case "EVALUATION_UNAVAILABLE": setNotice("UNAVAILABLE"); break;
        case "EVALUATION_RETRY_REQUIRED": setNotice("RETRY_CHECK"); break;
        default: setNotice(failure.status === 409 && failure.code !== "EVALUATION_UNCERTAIN" ? "CONFLICT" : "UNCERTAIN");
      }
    } finally {
      if (evaluationOperation.current === operation) {
        evaluationOperation.current = null;
        setSubmitting(false);
        setSubmitPhase("saving");
      }
    }
  }

  const evaluationNotice = draft && !submitting && (!submitAvailable || checking) && <EvaluationStatusNotice
    notice={notice} checking={checking} waiting={Boolean(checkAfter)}
    check={() => void checkEvaluation(draft)}
    retry={retryTicket && aiExercise ? () => void submitProductive(retryTicket) : undefined}
    continueSubmit={notice === "AVAILABLE" && aiExercise ? () => setSubmitAvailable(true) : undefined}
    history={() => navigate("/student/history")} />;

  // ── Speaking: transcribe recorded blob then update state ───────────────────
  async function handleTranscribe() {
    if (transcriptionPendingRef.current) return;
    const blob = recording.blob;
    if (!blob) {
      setTranscribeError("No recording found. Please record your answer first.");
      return;
    }
    const sessionId = aiExercise?.session_id;
    if (!sessionId) { setTranscribeError("No Speaking session found."); return; }
    const requestId = recordingRequestRef.current ?? crypto.randomUUID();
    recordingRequestRef.current = requestId;
    const epoch = transcriptionEpochRef.current;
    const controller = new AbortController();
    transcriptionAbortRef.current = controller;
    transcriptionPendingRef.current = true;
    setTranscribing(true);
    setTranscribeError("");
    setTranscript(null);
    try {
      const ext = recordingFilename(blob.type);
      const result = await transcribeAudio(blob, sessionId, requestId, receiptRef.current, ext, controller.signal);
      if (epoch !== transcriptionEpochRef.current || speakingSessionRef.current !== sessionId || recordingRequestRef.current !== requestId) return;
      if (typeof result.transcript !== "string" || !result.transcript.trim() || /^\(?no speech detected\)?$/i.test(result.transcript.trim())) throw new Error("No speech was detected");
      setTranscript(result.transcript.trim());
      receiptRef.current = result.receipt;
      setTranscriptionReceipt(result.receipt);
      setTranscriptVersion(result.version);
      setSpeakingPhase("TRANSCRIBED");
    } catch (err: unknown) {
      if (epoch !== transcriptionEpochRef.current || speakingSessionRef.current !== sessionId || recordingRequestRef.current !== requestId) return;
      const msg = userError(err);
      setTranscript("");
      setTranscribeError(msg);
    } finally {
      if (epoch === transcriptionEpochRef.current) {
        transcriptionPendingRef.current = false;
        transcriptionAbortRef.current = null;
        if (speakingSessionRef.current === sessionId && recordingRequestRef.current === requestId) setTranscribing(false);
      }
    }
  }

  // ── Fetch AI exercise on mount; then auto-generate TTS for listening ────────
  useEffect(() => {
    if (!actionReady) return;
    if (restoreDraft) {
      setAiLoading(false);
      void checkEvaluation(restoreDraft);
      return;
    }
    if (!materialId) {
      setAiError(new UserSafeError("NOT_FOUND", undefined, "Material ID is missing. Please navigate back and select a material."));
      setAiLoading(false);
      return;
    }

    if (!level && skill !== "speaking") {
      setAiError(new UserSafeError("ACTION_REQUIRED"));
      setAiLoading(false);
      return;
    }
    let active = true;
    setAiLoading(true);
    setAiError(null);

    setSpeakingPhase("NEW");
    async function openExercise() {
      if (!level) {
        setAiError(new UserSafeError("ACTION_REQUIRED"));
        return null;
      }
      if (skill === "speaking") {
        const action = await freshStart!(materialId!);
        if (!active) return null;
        return generateForAction(JSON.stringify([user?.id, action, materialId, skill, level]),
          { action_id: action, material_id: materialId!, level, skill });
      }
      if (!active) return null;
      return generateForAction(actionKey, { action_id: practiceActionId, material_id: materialId!, level, skill });
    }
    openExercise()
      .then(async (data) => {
        if (!active || !data) return;
        setAiExercise(data);
        setAnswers({});
        setCurrentQ(0);
        sessionStartRef.current = Date.now();
        if (data.skill === "speaking") {
          speakingSessionRef.current = data.session_id;
          setTranscript(null); setTranscriptionReceipt(null); receiptRef.current = null;
          setSpeakingPhase("GENERATED");
        }

        // ── Auto-generate TTS for listening exercises ────────────────────────
        if (data.skill === "listening") {
          setTtsLoading(true);
          setTtsError("");
          // The exercise is already saved. Show it while the existing audio-loading
          // view runs; submission remains blocked until audio is available.
          setAiLoading(false);
          try {
            const blob = await audioForSession(user?.id ?? "", data.session_id);
            if (!active) return;
            const url  = URL.createObjectURL(blob);
            setAudioUrl(url);
          } catch (ttsErr: unknown) {
            if (!active) return;
            const msg = userError(ttsErr);
            setTtsError(`Audio generation failed: ${msg}`);
          } finally {
            if (active) setTtsLoading(false);
          }
        }
      })
      .catch((err: Error) => {
        if (active) setAiError(safeError(err));
      })
      .finally(() => {
        if (active) setAiLoading(false);
      });
    return () => { active = false; };
  }, [actionKey, materialId, level, skill, generationAttempt, actionReady, restoreDraft]);

  useEffect(() => {
    setTranscribing(false); recordingRequestRef.current = null;
    return () => {
      speakingSessionRef.current = null;
      transcriptionEpochRef.current++;
      transcriptionAbortRef.current?.abort(); transcriptionAbortRef.current = null;
      transcriptionPendingRef.current = false;
    };
  }, [actionKey]);

  // Release the actual current Blob on replacement and unmount.
  useEffect(() => {
    return () => {
      if (audioUrl) URL.revokeObjectURL(audioUrl);
    };
  }, [audioUrl]);

  function fmt(s: number) {
    const seconds = Number.isFinite(s) ? Math.max(0, Math.floor(s)) : 0;
    return `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
  }

  // ── Start recording using MediaRecorder ───────────────────────────────────
  function startRecording() {
    if (!recording.start()) return;
    recordingRequestRef.current = crypto.randomUUID();
    setTranscript(null);
    setTranscribeError("");
  }

  function stopRecording() {
    recording.stop();
  }

  async function handleSubmit() {
    if (productive) {
      await submitProductive();
      return;
    }
    if (submittingRef.current || !allAnswered) return;
    submittingRef.current = true;
    setSubmitting(true);
    setSubmitPhase("saving");
    setSubmitError("");
    try {
      if (!materialId) {
        setSubmitError("Material ID is missing. Please navigate back and try again.");
        return;
      }
      const sessionId = aiExercise?.session_id;
      if (!sessionId) {
        setSubmitError("No exercise session found. Please go back and start the exercise again.");
        return;
      }
      setSubmitPhase("evaluating");
      const evaluation = await evaluateExercise({
        session_id: sessionId,
        answer: undefined,
        duration_seconds: Math.round((Date.now() - sessionStartRef.current) / 1000),
        answers: Object.fromEntries(Object.entries(answers)),
      }).catch(error => {
        setSubmitError("Exercise saved but evaluation failed: " + userError(error) + ". " +
          "You can retry or go back. Your session (" + sessionId + ") is already saved.");
        return null;
      });
      if (!evaluation) return;
      completeLeave();
      navigate("/student/result?session=" + encodeURIComponent(sessionId), {
        state: {
          skill, materialTitle, chapterTitle, answers, writingText,
          level: aiExercise?.level ?? level, sessionId,
          score: evaluation.score, feedback: evaluation.feedback, strengths: evaluation.strengths,
          improvements: evaluation.improvements, score_breakdown: evaluation.score_breakdown,
          review: evaluation.review ?? null,
        },
      });
    } catch (error) {
      setSubmitError("An unexpected error occurred: " + userError(error) + ". Please try again.");
    } finally {
      submittingRef.current = false;
      setSubmitting(false);
      setSubmitPhase("saving");
    }
  }

  const skillColor: Record<string, string> = {
    listening: "text-listen bg-listen-bg",
    speaking: "text-speak bg-speak-bg",
    reading: "text-read bg-read-bg",
    writing: "text-write bg-write-bg",
  };

  const Header = () => (
    <div className="flex items-center justify-between mb-6 p-6 pb-0">
      <button
        onClick={() => navigate(-1)}
        className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700"
      >
        <ArrowLeft size={16} /> Back
      </button>
      <div className="text-center">
        <p className="text-xs text-gray-400">{chapterTitle}</p>
        <h1 className="classroom-exercise-title font-700 text-gray-900 text-sm">{materialTitle}</h1>
      </div>
      <div className={`text-xs font-700 px-2.5 py-1 rounded-full ${skillColor[skill]}`}>
        {skillLabel}
      </div>
    </div>
  );

  // Non-blocking error banner shown if DB insert or AI generation failed
  const submitLabel =
    submitting && submitPhase === "transcribing" ? "Transcribing…" :
    submitting && submitPhase === "evaluating"   ? "Evaluating…" :
    submitting                                   ? "Saving…" : null;

  const SubmitErrorBanner = () =>
    submitError ? (
      <div className="mx-6 mb-4 px-4 py-3 bg-red-50 border border-red-200 text-red-600 text-xs rounded-xl">
        {submitError}
      </div>
    ) : null;

  if (draft && !aiExercise) {
    return renderExercise(<div className="max-w-2xl mx-auto pb-16">
      <Header />
      <div className="px-6">{evaluationNotice}</div>
    </div>);
  }

  // ── AI loading / error states ──────────────────────────────────────────────
  if (aiLoading) {
    return renderExercise((
      <div className="max-w-2xl mx-auto pb-16">
        <Header />
        <div className="px-6">
          <ExerciseGenerating skill={skill} level={level} />
        </div>
      </div>
    ));
  }

  if (aiError || !aiExercise) {
    const backToPractice = aiError?.code === "ACTION_REQUIRED" || aiError?.code === "GENERATION_REJECTED";
    return renderExercise((
      <div className="max-w-2xl mx-auto pb-16">
        <Header />
        <div className="px-6">
          <div className="bg-red-50 border border-red-200 rounded-2xl p-6 flex gap-4">
            <AlertCircle size={20} className="text-red-500 flex-shrink-0 mt-0.5" />
            <div>
              <p className="font-700 text-red-700 mb-1">Could not generate exercise</p>
              <p className="text-sm text-red-600 leading-relaxed">{aiError?.message || "Unknown error."}</p>
              {!backToPractice && <button onClick={() => setGenerationAttempt(value => value + 1)}
                className="mt-4 mr-4 text-sm font-700 text-red-600 underline">Retry</button>}
              <button
                onClick={() => backToPractice ? navigate("/student/practice") : navigate(-1)}
                className="mt-4 text-sm font-700 text-red-600 underline"
              >
                {backToPractice ? "Back to Practice" : "Go back"}
              </button>
            </div>
          </div>
        </div>
      </div>
    ));
  }

  // ── Derived display values from AI exercise ────────────────────────────────
  const aiQuestion    = objectiveQuestions[currentQ]?.question ?? aiExercise.question;
  const aiOptions     = objectiveQuestions[currentQ]?.options ?? [];
  const aiPassage     = aiExercise.passage ?? "";
  const aiInstruction = aiExercise.instruction;

  function ObjectiveNavigation({ audioUnavailable = false }: { audioUnavailable?: boolean }) {
    return <div className="flex gap-3 mt-5">
      {currentQ > 0 && <button onClick={() => setCurrentQ(q => q - 1)} disabled={submitting}
        className="px-4 py-3 rounded-xl border border-gray-200 text-sm font-700">Previous</button>}
      {currentQ < totalQuestions - 1 ?
        <button onClick={() => setCurrentQ(q => q + 1)} disabled={answers[currentQ] === undefined || submitting}
          className="flex-1 bg-brand-600 text-white py-3 rounded-xl font-700 text-sm disabled:opacity-40">Next</button> :
        <button onClick={handleSubmit} disabled={!allAnswered || submitting || audioUnavailable}
          className="flex-1 bg-brand-600 text-white py-3 rounded-xl font-700 text-sm hover:bg-brand-700 disabled:opacity-40 transition-colors">
          {submitting ? "Evaluating…" : audioUnavailable ? "Audio unavailable" : "Submit Practice"}
        </button>}
    </div>;
  }

  // ── Listening: toggle real audio play/pause ──────────────────────────────
  function toggleAudio() {
    const el = audioElRef.current;
    if (!el || !audioUrl) return;
    if (el.paused) {
      el.play().catch(() => { setAudioPlaying(false); setTtsError("Audio could not be played. Please prepare the audio again."); });
    } else {
      el.pause();
    }
  }

  // ── LISTENING ────────────────────────────────────────────────────────────────
  if (skill === "listening") {
    // Progress ratio: use real audio currentTime/duration when available
    const progressPct = audioDuration > 0
      ? (audioTime / audioDuration) * 100
      : audioUrl ? 0 : (audioTime / 120) * 100;
    const durationLabel = audioDuration > 0 ? fmt(audioDuration) : "--:--";

    return renderExercise((
      <div className="max-w-2xl mx-auto pb-16">
        {/* Hidden <audio> element — drives play/pause/progress */}
        {audioUrl && (
          <audio
            ref={audioElRef}
            src={audioUrl}
            onPlay={() => setAudioPlaying(true)}
            onPause={() => setAudioPlaying(false)}
            onError={() => { setAudioPlaying(false); setTtsError("Audio could not be played. Please prepare the audio again."); }}
            onEnded={() => { setAudioPlaying(false); setAudioTime(audioDuration); }}
            onTimeUpdate={() => setAudioTime(audioElRef.current?.currentTime ?? 0)}
            onLoadedMetadata={() => setAudioDuration(audioElRef.current?.duration ?? 0)}
          />
        )}
        <Header />
        <SubmitErrorBanner />
        <div className="px-6 space-y-5">
          <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
            <p className="text-sm font-600 text-gray-500 mb-4 flex items-center gap-2">
              <Volume2 size={16} className="text-listen" /> {aiInstruction || "Listen carefully before answering"}
            </p>

            {/* TTS loading state */}
            {ttsLoading && (
              <div className="bg-listen-bg rounded-xl p-5 flex items-center gap-3">
                <Loader2 size={20} className="animate-spin text-listen flex-shrink-0" />
                <span className="text-sm text-listen font-500">Generating audio…</span>
              </div>
            )}

            {/* TTS error state */}
            {ttsError && !ttsLoading && (
              <div className="bg-red-50 border border-red-200 rounded-xl p-4 flex gap-3">
                <AlertCircle size={16} className="text-red-500 flex-shrink-0 mt-0.5" />
                <div>
                  <p className="text-sm font-600 text-red-700 mb-0.5">Audio unavailable</p>
                  <p className="text-xs text-red-600">{ttsError}</p>
                </div>
              </div>
            )}

            {/* Audio player — only shown when TTS succeeded */}
            {audioUrl && !ttsLoading && (
              <div className="bg-listen-bg rounded-xl p-5">
                <div className="flex items-center gap-4 mb-4">
                  <button
                    onClick={toggleAudio}
                    aria-label={audioPlaying ? "Pause" : "Play"}
                    className="w-12 h-12 rounded-full bg-listen flex items-center justify-center text-white hover:opacity-90 transition-opacity"
                  >
                    {audioPlaying ? <Pause size={20} /> : <Play size={20} />}
                  </button>
                  <div className="flex-1">
                    <div className="h-2 bg-white/60 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-listen rounded-full transition-all"
                        style={{ width: `${progressPct}%` }}
                      />
                    </div>
                    <div className="flex justify-between text-xs text-listen-dark mt-1.5">
                      <span>{fmt(Math.floor(audioTime))}</span>
                      <span>{durationLabel}</span>
                    </div>
                  </div>
                </div>
                <p className="text-xs text-listen font-500 text-center mt-2">
                  Listen, then answer. You can replay the audio. Voice generated by AI.
                </p>
              </div>
            )}
          </div>

          <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
            <p className="text-xs font-600 text-gray-400 uppercase tracking-wide mb-1">
              Question {currentQ + 1} of {totalQuestions}
            </p>
            <ExerciseText className="font-700 text-gray-900 text-base mb-5 leading-snug" text={aiQuestion} />
            <div className="space-y-2.5">
              {aiOptions.map((opt, i) => (
                <button
                  key={i}
                  onClick={() => setAnswers((a) => ({ ...a, [currentQ]: i }))}
                  disabled={submitting}
                  aria-pressed={answers[currentQ] === i}
                  className={`w-full text-left px-4 py-3.5 rounded-xl border-2 text-sm font-500 transition-all ${
                    answers[currentQ] === i
                      ? "border-listen bg-listen-bg text-listen"
                      : "border-gray-200 hover:border-listen/40 hover:bg-listen-bg/30 text-gray-700"
                  }`}
                >
                  <span className="font-700 mr-2 text-gray-400">{String.fromCharCode(65 + i)}.</span>
                  {opt}
                </button>
              ))}
            </div>
          </div>

          <ObjectiveNavigation audioUnavailable={ttsLoading || !!ttsError || !audioUrl} />
        </div>
      </div>
    ));
  }

  // ── SPEAKING ────────────────────────────────────────────────────────────────
  if (skill === "speaking") {
    return renderExercise((
      <div className="max-w-2xl mx-auto pb-16">
        <Header />
        <SubmitErrorBanner />
        <div className="px-6 space-y-5">
          {/* Prompt card */}
          {aiExercise.speaking_context?.text && <section className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
            <h2 className="text-xs font-600 text-speak uppercase tracking-wide mb-3">Speaking Context</h2>
            {aiExercise.speaking_context.kind === "MODEL_PARAPHRASE" && <p className="text-xs text-gray-500 mb-3">Instructional paraphrase checked by AI against the material; not a direct quotation.</p>}
            <div tabIndex={0} role="region" aria-label="Speaking context text" className="bg-speak-bg rounded-xl p-4 text-sm text-gray-700 leading-relaxed whitespace-pre-wrap [overflow-wrap:anywhere] max-h-80 overflow-y-auto">{aiExercise.speaking_context.text}</div>
          </section>}
          <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
            <p className="text-xs font-600 text-speak uppercase tracking-wide mb-3">Speaking prompt</p>
            <ExerciseText className="text-gray-900 font-600 leading-relaxed text-base" text={aiQuestion} />
            <div className="mt-4 bg-speak-bg rounded-xl px-4 py-3">
              <p className="text-xs text-speak font-500">
                {aiInstruction || "Take a moment to organize your thoughts before recording."}
              </p>
            </div>
          </div>

          {/* Recording card */}
          <div data-speaking-state={speakingPhase} className="bg-white rounded-2xl border border-gray-100 shadow-sm p-8 text-center">
            {recording.error && <p role="alert" className="text-xs text-red-500 mb-3">{recording.error}</p>}
            {recording.notice && <p role="status" className="text-xs text-gray-500 mb-3">{recording.notice}</p>}
            {!hasRecording ? (
              <>
                <div
                  className={`w-24 h-24 rounded-full flex items-center justify-center mx-auto mb-5 transition-all duration-300 ${
                    isRecording ? "bg-red-500 shadow-lg shadow-red-200 animate-pulse" : "bg-speak-bg"
                  }`}
                >
                  <Mic size={36} className={isRecording ? "text-white" : "text-speak"} />
                </div>
                {isRecording ? (
                  <>
                    <p aria-label="Recording duration" className="text-2xl font-800 text-gray-900 mb-1 tabular-nums">{fmt(recordingTime)}</p>
                    <p role="status" className="text-sm text-gray-400 mb-6">Recording in progress...</p>
                    <button
                      onClick={stopRecording}
                      className="flex items-center gap-2 bg-red-500 text-white px-6 py-3 rounded-xl font-700 text-sm hover:bg-red-600 transition-colors mx-auto"
                    >
                      <Square size={16} /> Stop Recording
                    </button>
                  </>
                ) : (
                  <>
                    <p role="status" className="text-base font-700 text-gray-900 mb-1">{recording.status === "starting" ? "Opening microphone…" : "Ready to record?"}</p>
                    <p className="text-sm text-gray-400 mb-6">Tap the button and start speaking clearly.</p>
                    {transcribeError && (
                      <p role="alert" className="text-xs text-red-500 mb-3">{transcribeError}</p>
                    )}
                    <button
                      onClick={startRecording}
                      disabled={recording.status === "starting"}
                      className="flex items-center gap-2 bg-speak text-white px-6 py-3 rounded-xl font-700 text-sm hover:bg-speak-dark transition-colors mx-auto"
                    >
                      <Mic size={16} /> {recording.status === "starting" ? "Opening microphone…" : "Start Recording"}
                    </button>
                  </>
                )}
              </>
            ) : (
              <>
                <div className="w-16 h-16 rounded-full bg-speak-bg flex items-center justify-center mx-auto mb-4">
                  <Mic size={26} className="text-speak" />
                </div>
                <p className="font-700 text-gray-900 mb-1">{recording.blob ? "Recording ready" : "Saved transcript recovered"}</p>
                {recording.blob && <>
                  <p className="text-sm text-gray-400 mb-2">Duration: {fmt(recordingTime)}</p>
                  <div className="bg-speak-bg rounded-xl p-3 mb-4">
                    <audio ref={recording.audioRef} controls src={recording.url ?? undefined} onError={recording.invalid} aria-label="Replay your recorded response" className="w-full" />
                  </div>
                </>}

                {/* Transcription section */}
                {!transcript && !transcribing && !draft && (
                  <>
                    {transcribeError && (
                      <p role="alert" className="text-xs text-red-500 mb-3 text-left">{transcribeError}</p>
                    )}
                    <button
                      onClick={handleTranscribe}
                      disabled={transcribing || !recording.blob}
                      className="w-full mb-3 flex items-center justify-center gap-2 bg-brand-600 text-white py-2.5 rounded-xl font-700 text-sm hover:bg-brand-700 disabled:opacity-50 transition-colors"
                    >
                      <Loader2 size={15} className="hidden" /> Transcribe Recording
                    </button>
                  </>
                )}

                {transcribing && (
                  <div role="status" className="flex items-center justify-center gap-2 text-sm text-gray-500 mb-3">
                    <Loader2 size={16} className="animate-spin text-brand-500" />
                    Transcribing your recording...
                  </div>
                )}

                {transcript && (
                  <div className="bg-gray-50 rounded-xl p-4 mb-4 text-left">
                    <p className="text-xs font-700 text-gray-400 uppercase tracking-wide mb-1.5">Your transcript</p>
                    <p className="text-sm text-gray-800 leading-relaxed">{transcript}</p>
                  </div>
                )}

                {evaluationNotice}

                <div className="flex gap-3">
                  {<button
                    onClick={() => {
                      recording.reset();
                      setTranscript(null);
                      recordingRequestRef.current = null;
                      setTranscribeError("");
                    }}
                    disabled={submitting || transcribing || Boolean(draft)}
                    className="flex-1 flex items-center justify-center gap-2 bg-gray-100 text-gray-700 py-2.5 rounded-xl font-600 text-sm hover:bg-gray-200 disabled:opacity-40 transition-colors"
                  >
                    <RotateCcw size={15} /> Record Again
                  </button>}
                  {transcript && (!draft || submitAvailable || submitting) && (
                    <button
                      onClick={handleSubmit}
                      disabled={submitting}
                      className="flex-1 bg-speak text-white py-2.5 rounded-xl font-700 text-sm hover:bg-speak-dark disabled:opacity-50 transition-colors"
                    >
                      {submitLabel ?? "Submit Answer"}
                    </button>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    ));
  }

  // ── READING ─────────────────────────────────────────────────────────────────
  if (skill === "reading") {
    return renderExercise((
      <div className="max-w-7xl mx-auto pb-8">
        <Header />
        <SubmitErrorBanner />
        <div className="px-6">
          {aiExercise.reading_task?.kind === "MODEL_PARAPHRASE" && <p className="text-xs text-gray-500 mb-3">Instructional paraphrase checked by AI against the material; not a direct quotation.</p>}
          <ReadingWorkspace passage={aiPassage} instruction={aiInstruction}
            questions={objectiveQuestions} current={currentQ} selected={answers[currentQ]} disabled={submitting}
            onSelect={i => setAnswers(a => ({ ...a, [currentQ]: i }))} navigation={<ObjectiveNavigation />} />
        </div>
      </div>
    ));
  }

  // ── WRITING ─────────────────────────────────────────────────────────────────
  const wordCount = writingWordCount(writingText);
  const writingLimits = writingPolicy(aiExercise.level);
  return renderExercise((
    <div className="max-w-2xl mx-auto pb-16">
      <Header />
      <SubmitErrorBanner />
      <div className="px-6 space-y-5">
        <WritingTaskContext task={aiExercise.writing_task}/>
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
          <p className="text-xs font-600 text-write uppercase tracking-wide mb-3">Writing prompt</p>
          <ExerciseText className="text-gray-900 font-600 leading-relaxed text-base" text={aiQuestion} />
          <div className="mt-4 flex items-center gap-4 text-xs text-gray-400 bg-gray-50 rounded-xl px-4 py-3">
            <span className="flex items-center gap-1">
              <Clock size={11} />No time limit
            </span>
            <span className="text-gray-400 italic">{aiInstruction}</span>
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <textarea
            value={writingText}
            readOnly={Boolean(draft)}
            onChange={(e) => setWritingText(e.target.value)}
            placeholder="Start writing here..."
            rows={10}
            className="w-full text-sm text-gray-900 leading-relaxed resize-none border-none outline-none placeholder:text-gray-300"
          />
          <div className="flex items-center justify-between border-t border-gray-100 pt-3 mt-2">
            <span className="text-xs text-gray-400">
              Words:{" "}
              <span
                className={`font-700 ${
                  writingLimits.recommended && wordCount >= writingLimits.recommended[0] && wordCount <= writingLimits.recommended[1]
                    ? "text-success"
                    : "text-gray-600"
                }`}
              >
                {wordCount}
              </span>
              {writingLimits.recommended && <span className="text-gray-400"> · Recommended: {writingLimits.recommended[0]}–{writingLimits.recommended[1]} words</span>}
              <span className="text-gray-400"> · Minimum to submit: {writingLimits.minimum} words</span>
            </span>
          </div>
        </div>

        {evaluationNotice}
        {(!draft || submitAvailable || submitting) && <button
          onClick={handleSubmit}
          disabled={wordCount < writingLimits.minimum || submitting}
          className="w-full bg-write text-white py-3 rounded-xl font-700 text-sm hover:bg-write-dark disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
        >
          {submitLabel ?? "Submit Answer"}
        </button>}
      </div>
    </div>
  ));
}
