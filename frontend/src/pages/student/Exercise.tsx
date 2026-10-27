import ReadingWorkspace from "../../components/ReadingWorkspace";
import { userError } from "../../lib/errors";
import { useState, useEffect, useRef, useMemo, type ReactNode } from "react";
import { useNavigate, useLocation, useParams } from "react-router";
import { ArrowLeft, ArrowRight, Play, Pause, Mic, Square, RotateCcw, Clock, Volume2, Loader2, AlertCircle } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";
import { evaluateExercise, transcribeAudio, type ExerciseResponse, type EvaluateResponse } from "../../lib/backend";
import WritingTaskContext from "../../components/WritingTaskContext";
import { audioForSession } from "../../lib/listening-audio";
import { generateForAction } from "../../lib/practice-generation";
import { abandonSpeaking, freshSpeakingAction } from "../../lib/speaking-pending";
import PracticeLeaveGuard from "../../components/PracticeLeaveGuard";
import { useSpeakingRecorder, recordingFilename } from "../../lib/speaking-recorder";
import { writingPolicy, writingWordCount } from "../../lib/writing-policy";

// ── Component ─────────────────────────────────────────────────────────────────

export default function Exercise() {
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
  const [aiError, setAiError] = useState("");
  const [generationAttempt, setGenerationAttempt] = useState(0);
  const level = user?.level ?? "";
  const missingLevelMessage = "Your English level has not been assigned yet. Please contact your administrator before starting practice.";
  const [fallbackActionId] = useState(() => crypto.randomUUID());
  const practiceActionId = (location.state as any)?.practiceActionId ?? fallbackActionId;
  const actionKey = JSON.stringify([user?.id, practiceActionId, materialId, skill, level]);
  useEffect(() => {
    if (skill !== "speaking" && !(location.state as any)?.practiceActionId) {
      navigate(location.pathname + location.search, { replace: true, state: { ...(location.state as any ?? {}), practiceActionId } });
    }
  }, [practiceActionId, location.pathname, location.search, location.state, navigate]);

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
  const receiptRef = useRef<string | null>(null);
  const speakingSessionRef = useRef<string | null>(null);
  const recordingRequestRef = useRef<string | null>(null);
  const transcriptionPendingRef = useRef(false);
  const transcriptionEpochRef = useRef(0);
  const transcriptionAbortRef = useRef<AbortController | null>(null);
  const [transcribing, setTranscribing] = useState(false);
  const [transcribeError, setTranscribeError] = useState("");
  // Speaking failures stay on the exercise for receipt-based evaluation retry.
  const [speakingEvalPending, setSpeakingEvalPending] = useState(false);
  const [speakingPhase, setSpeakingPhase] = useState<"NEW" | "GENERATED" | "TRANSCRIBED" | "EVALUATION_FAILED" | "COMPLETED">("NEW");

  // ── Session tracking ───────────────────────────────────────────────────────
  const sessionStartRef = useRef<number>(Date.now());
  const [submitting, setSubmitting] = useState(false);
  const [submitPhase, setSubmitPhase] = useState<"saving" | "transcribing" | "evaluating">("saving");
  const [submitError, setSubmitError] = useState("");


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
    return <>{content}<PracticeLeaveGuard enabled={Boolean(aiExercise) && !completed} completed={completedRef}
      beforeLeave={skill === "speaking" ? async () => {
        if (submittingRef.current) throw new Error("Practice is busy");
        if (aiExercise?.session_id) await abandonSpeaking(aiExercise.session_id);
      } : undefined} /></>;
  }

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
    setSpeakingEvalPending(false);
    try {
      const ext = recordingFilename(blob.type);
      const result = await transcribeAudio(blob, sessionId, requestId, receiptRef.current, ext, controller.signal);
      if (epoch !== transcriptionEpochRef.current || speakingSessionRef.current !== sessionId || recordingRequestRef.current !== requestId) return;
      if (typeof result.transcript !== "string" || !result.transcript.trim() || /^\(?no speech detected\)?$/i.test(result.transcript.trim())) throw new Error("No speech was detected");
      setTranscript(result.transcript.trim());
      receiptRef.current = result.receipt;
      setTranscriptionReceipt(result.receipt);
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
    if (!materialId) {
      setAiError("Material ID is missing. Please navigate back and select a material.");
      setAiLoading(false);
      return;
    }

    if (!level && skill !== "speaking") { setAiError(missingLevelMessage); setAiLoading(false); return; }
    let active = true;
    setAiLoading(true);
    setAiError("");

    setSpeakingPhase("NEW");
    async function openExercise() {
      if (!level) { setAiError(missingLevelMessage); return null; }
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
          setSpeakingEvalPending(false); setSpeakingPhase("GENERATED");
        }

        // ── Auto-generate TTS for listening exercises ────────────────────────
        if (data.skill === "listening") {
          setTtsLoading(true);
          setTtsError("");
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
        if (active) setAiError(userError(err));
      })
      .finally(() => {
        if (active) setAiLoading(false);
      });
    return () => { active = false; };
  }, [actionKey, materialId, level, skill, generationAttempt]);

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
    setSpeakingEvalPending(false);
  }

  function stopRecording() {
    recording.stop();
  }

  // ── Submit: evaluate the backend-created session ────────────────────────────
  //
  // The backend already created the practice_sessions + exercise_questions rows
  // when the exercise was generated. Submission only calls FastAPI
  // /api/ai/evaluate, which scores the answer and updates that SAME session row
  // (score/feedback plus duration_seconds/answers sent below).
  //
  async function handleSubmit() {
    if (submittingRef.current || ((skill === "reading" || skill === "listening") && !allAnswered)) return;
    submittingRef.current = true;
    setSubmitting(true);
    setSubmitPhase("saving");
    setSubmitError("");

    try {
      // authenticatedFetch reads the current session with a deadline for every backend call.

      if (!materialId) {
        setSubmitError("Material ID is missing. Please navigate back and try again.");
        return;
      }

      // ── Step 1: Build the answers payload ────────────────────────────────────
      const durationSeconds = Math.round((Date.now() - sessionStartRef.current) / 1000);

      let answersPayload: Record<string, unknown> | null = null;
      if (skill === "listening" || skill === "reading") {
        answersPayload = Object.fromEntries(
          Object.entries(answers).map(([k, v]) => [k, v])
        );
      }

      // ── Step 2: Session + question already exist (created by the backend) ───
      // /api/ai/exercise created the practice_sessions + exercise_questions rows
      // (including the answer key) server-side and returned the session_id.
      // The browser never creates those rows and never sees the answer key.
      const sessionId: string | null = aiExercise?.session_id ?? null;

      if (!sessionId) {
        setSubmitError("No exercise session found. Please go back and start the exercise again.");
        return;
      }

      // ── Step 4: AI Evaluation ─────────────────────────────────────────────────
      let evaluation: EvaluateResponse | null = null;

      if (skill === "speaking") {
        // Speaking: submit the receipt; the server loads its saved transcript.
        if (!transcriptionReceipt) {
          setSubmitError("No transcript available. Please transcribe your recording first.");
          return;
        }
        setSubmitPhase("evaluating");
        try {
          console.log("ULex Exercise: request event");
          evaluation = await evaluateExercise({
            session_id: sessionId,
            transcription_receipt: transcriptionReceipt ?? undefined,
          });
          console.log("ULex Exercise: request event");
        } catch (evalErr: unknown) {
          const msg = userError(evalErr);
          console.error("ULex Exercise: request event");
          // Show error with retry option — the session is already saved.
          setSpeakingEvalPending(true);
          setSpeakingPhase("EVALUATION_FAILED");
          return; // Stay on the Exercise page.
        }
      } else {
        setSubmitPhase("evaluating");

        // Build the answer string the backend expects:
        //   reading/listening → "0" | "1" | "2" | "3"  (selected option index)
        //   writing           → the full writing text
        const evaluationAnswer =
          skill === "writing"
            ? writingText
            : undefined;

        if (skill === "writing" && !evaluationAnswer) {
          setSubmitError("No answer to evaluate. Please select an option before submitting.");
          return;
        }

        try {
          console.log("ULex Exercise: request event");
          evaluation = await evaluateExercise({
            session_id: sessionId,
            answer:     evaluationAnswer,
            duration_seconds: durationSeconds,
            answers:          answersPayload ?? undefined,
          });
          console.log("ULex Exercise: request event");
        } catch (evalErr: unknown) {
          const msg = userError(evalErr);
          console.error("ULex Exercise: request event");
          setSubmitError(
            skill === "writing"
              ? (msg.startsWith("Your Writing evaluation could not be completed reliably.") ? msg : "Writing evaluation failed. Your answer has not been saved as a completed practice. You can retry while remaining on this page. Leaving may lose your unsaved text.")
              : `Exercise saved but evaluation failed: ${msg}. ` +
            `You can retry or go back. Your session (${sessionId}) is already saved.`
          );
          return; // Do NOT navigate — evaluation failed.
        }
      }

      completeLeave(); setCompleted(true);
      if (skill === "speaking") setSpeakingPhase("COMPLETED");
      // ── Step 5: Navigate to Result with real evaluation data ─────────────────
      navigate(`/student/result?session=${encodeURIComponent(sessionId)}`, {
        state: {
          skill,
          materialTitle,
          chapterTitle,
          answers,
          writingText,
          level:          aiExercise?.level ?? level,
          sessionId,
          // Real evaluation; Result independently retrieves the persisted review.
          score:          evaluation?.score ?? null,
          feedback:       evaluation?.feedback ?? null,
          strengths:      evaluation?.strengths ?? null,
          improvements:   evaluation?.improvements ?? null,
          score_breakdown: evaluation?.score_breakdown ?? null,
          review: evaluation?.review ?? null,
        },
      });

    } catch (err) {
      const msg = userError(err);
      console.error("ULex Exercise: request event");
      setSubmitError(`An unexpected error occurred: ${msg}. Please try again.`);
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
        <p className="font-700 text-gray-900 text-sm">{materialTitle}</p>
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

  // ── AI loading / error states ──────────────────────────────────────────────
  if (aiLoading) {
    return renderExercise((
      <div className="max-w-2xl mx-auto pb-16">
        <Header />
        <div className="px-6">
          <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-10 flex flex-col items-center gap-4 text-center">
            <Loader2 size={32} className="animate-spin text-brand-500" />
            <p className="font-700 text-gray-900">Generating your exercise…</p>
            <p className="text-sm text-gray-400">
              Reading the material and crafting a personalised {skillLabel} question.
            </p>
          </div>
        </div>
      </div>
    ));
  }

  if (aiError || !aiExercise) {
    return renderExercise((
      <div className="max-w-2xl mx-auto pb-16">
        <Header />
        <div className="px-6">
          <div className="bg-red-50 border border-red-200 rounded-2xl p-6 flex gap-4">
            <AlertCircle size={20} className="text-red-500 flex-shrink-0 mt-0.5" />
            <div>
              <p className="font-700 text-red-700 mb-1">Could not generate exercise</p>
              <p className="text-sm text-red-600 leading-relaxed">{aiError || "Unknown error."}</p>
              {aiError !== missingLevelMessage && <button onClick={() => setGenerationAttempt(value => value + 1)}
                className="mt-4 mr-4 text-sm font-700 text-red-600 underline">Retry</button>}
              <button
                onClick={() => aiError === missingLevelMessage ? navigate("/student/practice") : navigate(-1)}
                className="mt-4 text-sm font-700 text-red-600 underline"
              >
                {aiError === missingLevelMessage ? "Back to Practice" : "Go back"}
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
            <p className="font-700 text-gray-900 text-base mb-5 leading-snug">{aiQuestion}</p>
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
            <p className="text-gray-900 font-600 leading-relaxed text-base">{aiQuestion}</p>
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
                {!transcript && !transcribing && !speakingEvalPending && (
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

                {speakingEvalPending && (
                  <div className="bg-red-50 border border-red-200 rounded-xl p-4 mb-4 text-left">
                    <p className="text-xs font-700 text-red-600 uppercase tracking-wide mb-1.5">{speakingPhase === "TRANSCRIBED" ? "Evaluation pending" : "Evaluation failed"}</p>
                    <p className="text-sm text-gray-700 leading-relaxed">
                      {speakingPhase === "TRANSCRIBED" ? "Your speaking transcript is ready for evaluation." : "Your speaking response was transcribed but evaluation encountered an error."}
                      You can retry evaluation here, or leave and discard this unfinished practice.
                    </p>
                    <div className="flex gap-3 mt-3">
                      <button
                        onClick={handleSubmit}
                        disabled={submitting}
                        className="flex items-center gap-1.5 text-sm font-700 text-brand-600 hover:text-brand-700"
                      >
                        <RotateCcw size={13} /> Retry Evaluation
                      </button>
                      <button
                        onClick={() => navigate("/student/practice")}
                        className="flex items-center gap-1.5 text-sm font-700 text-gray-500 hover:text-gray-700"
                      >
                        Try Another Practice <ArrowRight size={14} />
                      </button>
                    </div>
                  </div>
                )}

                <div className="flex gap-3">
                  {<button
                    onClick={() => {
                      recording.reset();
                      setTranscript(null);
                      recordingRequestRef.current = null;
                      setTranscribeError("");
                      setSpeakingEvalPending(false);
                    }}
                    disabled={submitting || transcribing}
                    className="flex-1 flex items-center justify-center gap-2 bg-gray-100 text-gray-700 py-2.5 rounded-xl font-600 text-sm hover:bg-gray-200 disabled:opacity-40 transition-colors"
                  >
                    <RotateCcw size={15} /> Record Again
                  </button>}
                  {transcript && !speakingEvalPending && (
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
          <p className="text-gray-900 font-600 leading-relaxed text-base whitespace-pre-line">{aiQuestion}</p>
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

        <button
          onClick={handleSubmit}
          disabled={wordCount < writingLimits.minimum || submitting}
          className="w-full bg-write text-white py-3 rounded-xl font-700 text-sm hover:bg-write-dark disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
        >
          {submitting ? "Saving…" : "Submit Answer"}
        </button>
      </div>
    </div>
  ));
}
