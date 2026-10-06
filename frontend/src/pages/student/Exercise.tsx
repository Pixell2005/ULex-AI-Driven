import { useState, useEffect, useRef } from "react";
import { useNavigate, useLocation, useParams } from "react-router";
import { ArrowLeft, ArrowRight, Play, Pause, Mic, Square, RotateCcw, Clock, Volume2, Loader2, AlertCircle } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";
import { evaluateExercise, transcribeAudio, generateSessionAudio, type ExerciseResponse, type EvaluateResponse } from "../../lib/backend";
import { generateForAction } from "../../lib/practice-generation";

// ── Component ─────────────────────────────────────────────────────────────────

export default function Exercise() {
  const navigate = useNavigate();
  const location = useLocation();
  // materialId comes from the URL: /student/practice/:chapterId/:materialId/exercise
  const { materialId } = useParams<{ chapterId: string; materialId: string }>();
  const { user } = useApp();
  const { skill = "reading", materialTitle = "Practice Material", chapterTitle = "Chapter" } =
    (location.state as any) ?? {};

  // ── AI exercise state ──────────────────────────────────────────────────────
  const [aiExercise, setAiExercise] = useState<ExerciseResponse | null>(null);
  const [aiLoading, setAiLoading] = useState(true);
  const [aiError, setAiError] = useState("");
  const [generationAttempt, setGenerationAttempt] = useState(0);
  const level = user?.level ?? "B1";
  const actionKey = JSON.stringify([user?.id, (location.state as any)?.practiceActionId ?? location.key, materialId, skill, level]);

  // ── Answer / interaction state ─────────────────────────────────────────────
  const [currentQ, setCurrentQ] = useState(0);
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [audioPlaying, setAudioPlaying] = useState(false);
  const [audioTime, setAudioTime] = useState(0);
  const [audioDuration, setAudioDuration] = useState(0);
  const [isRecording, setIsRecording] = useState(false);
  const [recordingTime, setRecordingTime] = useState(0);
  const [hasRecording, setHasRecording] = useState(false);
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
  // recordedBlobRef holds the raw MediaRecorder output for upload to Whisper.
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const recordedChunksRef = useRef<Blob[]>([]);
  const recordedBlobRef   = useRef<Blob | null>(null);
  const [transcript, setTranscript] = useState<string | null>(null);
  const [transcribing, setTranscribing] = useState(false);
  const [transcribeError, setTranscribeError] = useState("");
  // When the backend returns 400 for speaking eval (not yet implemented), we
  // show this message instead of a fake score.
  const [speakingEvalPending, setSpeakingEvalPending] = useState(false);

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

  // ── Speaking: transcribe recorded blob then update state ───────────────────
  async function handleTranscribe() {
    const blob = recordedBlobRef.current;
    if (!blob) {
      setTranscribeError("No recording found. Please record your answer first.");
      return;
    }
    setTranscribing(true);
    setTranscribeError("");
    setTranscript(null);
    setSpeakingEvalPending(false);
    try {
      const ext = blob.type.includes("webm") ? "recording.webm" : "recording.ogg";
      const result = await transcribeAudio(blob, ext);
      setTranscript(result.transcript || "(No speech detected)");
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      setTranscribeError(`Transcription failed: ${msg}`);
    } finally {
      setTranscribing(false);
    }
  }

  // ── Fetch AI exercise on mount; then auto-generate TTS for listening ────────
  useEffect(() => {
    if (!materialId) {
      setAiError("Material ID is missing. Please navigate back and select a material.");
      setAiLoading(false);
      return;
    }

    let active = true;
    setAiLoading(true);
    setAiError("");

    generateForAction(actionKey, { material_id: materialId, level, skill })
      .then(async (data) => {
        if (!active) return;
        setAiExercise(data);
        setAnswers({});
        setCurrentQ(0);
        sessionStartRef.current = Date.now();

        // ── Auto-generate TTS for listening exercises ────────────────────────
        if (data.skill === "listening") {
          setTtsLoading(true);
          setTtsError("");
          try {
            const blob = await generateSessionAudio(data.session_id);
            if (!active) return;
            const url  = URL.createObjectURL(blob);
            // Revoke the previous objectURL if one exists.
            setAudioUrl((prev) => {
              if (prev) URL.revokeObjectURL(prev);
              return url;
            });
          } catch (ttsErr: unknown) {
            if (!active) return;
            const msg = ttsErr instanceof Error ? ttsErr.message : String(ttsErr);
            setTtsError(`Audio generation failed: ${msg}`);
          } finally {
            if (active) setTtsLoading(false);
          }
        }
      })
      .catch((err: Error) => {
        if (active) setAiError(err.message);
      })
      .finally(() => {
        if (active) setAiLoading(false);
      });
    return () => { active = false; };
  }, [actionKey, materialId, level, skill, generationAttempt]);

  // ── Revoke objectURL on unmount to prevent memory leaks ──────────────────────
  useEffect(() => {
    return () => {
      if (audioUrl) URL.revokeObjectURL(audioUrl);
    };
  // We only want to run cleanup on unmount — not every time audioUrl changes
  // (the setter callback already handles intermediate revocations).
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Recording timer
  useEffect(() => {
    if (!isRecording) return;
    const t = setInterval(() => setRecordingTime((p) => p + 1), 1000);
    return () => clearInterval(t);
  }, [isRecording]);

  function fmt(s: number) {
    return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
  }

  // ── Start recording using MediaRecorder ───────────────────────────────────
  async function startRecording() {
    setTranscript(null);
    setTranscribeError("");
    setSpeakingEvalPending(false);
    recordedChunksRef.current = [];
    recordedBlobRef.current   = null;

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      // Prefer webm/opus which Whisper supports; fall back to browser default.
      const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
        ? "audio/webm;codecs=opus"
        : MediaRecorder.isTypeSupported("audio/webm")
        ? "audio/webm"
        : "";
      const mr = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
      mr.ondataavailable = (e) => {
        if (e.data.size > 0) recordedChunksRef.current.push(e.data);
      };
      mr.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(recordedChunksRef.current, {
          type: mimeType || "audio/webm",
        });
        recordedBlobRef.current = blob;
        setHasRecording(true);
      };
      mediaRecorderRef.current = mr;
      mr.start();
      setIsRecording(true);
      setRecordingTime(0);
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      setTranscribeError(`Microphone access denied: ${msg}`);
    }
  }

  function stopRecording() {
    setIsRecording(false);
    mediaRecorderRef.current?.stop();
    // hasRecording is set in mr.onstop after the blob is ready.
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
      // ── Step 0: Auth check ────────────────────────────────────────────────────
      const { data: { session: authSession }, error: sessionCheckError } =
        await supabase.auth.getSession();

      if (sessionCheckError || !authSession) {
        const msg = sessionCheckError?.message ?? "No active Supabase session found.";
        console.error("Exercise/handleSubmit: auth session missing:", sessionCheckError);
        setSubmitError(`Authentication error: ${msg}. Please log out and log in again.`);
        return;
      }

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
      } else if (skill === "speaking") {
        // Store transcript in answers so the session record is self-contained.
        answersPayload = {
          recorded:                    hasRecording,
          recording_duration_seconds:  recordingTime,
          transcript:                  transcript ?? null,
        };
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
        // Speaking: call /api/ai/evaluate with the transcript as the answer.
        if (!transcript) {
          setSubmitError("No transcript available. Please transcribe your recording first.");
          return;
        }
        setSubmitPhase("evaluating");
        try {
          console.log("Exercise: calling /api/ai/evaluate for speaking session", sessionId);
          evaluation = await evaluateExercise({
            session_id: sessionId,
            answer:     transcript,
            duration_seconds: durationSeconds,
            answers:          answersPayload ?? undefined,
          });
          console.log("Exercise: speaking evaluation received, score:", evaluation.score);
        } catch (evalErr: unknown) {
          const msg = evalErr instanceof Error ? evalErr.message : String(evalErr);
          console.error("Exercise: speaking evaluation failed:", msg);
          // Show error with retry option — the session is already saved.
          setSpeakingEvalPending(true);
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
          console.log("Exercise: calling /api/ai/evaluate for session", sessionId);
          evaluation = await evaluateExercise({
            session_id: sessionId,
            answer:     evaluationAnswer,
            duration_seconds: durationSeconds,
            answers:          answersPayload ?? undefined,
          });
          console.log("Exercise: evaluation received, score:", evaluation.score);
        } catch (evalErr: unknown) {
          const msg = evalErr instanceof Error ? evalErr.message : String(evalErr);
          console.error("Exercise: /api/ai/evaluate failed:", evalErr);
          setSubmitError(
            `Exercise saved but evaluation failed: ${msg}. ` +
            `You can retry or go back. Your session (${sessionId}) is already saved.`
          );
          return; // Do NOT navigate — evaluation failed.
        }
      }

      // ── Step 5: Navigate to Result with real evaluation data ─────────────────
      navigate("/student/result", {
        state: {
          skill,
          materialTitle,
          chapterTitle,
          answers,
          writingText,
          level:          aiExercise?.level ?? level,
          sessionId,
          // Real evaluation — null for speaking (not yet evaluated)
          score:          evaluation?.score ?? null,
          feedback:       evaluation?.feedback ?? null,
          strengths:      evaluation?.strengths ?? null,
          improvements:   evaluation?.improvements ?? null,
          score_breakdown: evaluation?.score_breakdown ?? null,
        },
      });

    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      console.error("Exercise: unexpected error in handleSubmit:", err);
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
    return (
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
    );
  }

  if (aiError || !aiExercise) {
    return (
      <div className="max-w-2xl mx-auto pb-16">
        <Header />
        <div className="px-6">
          <div className="bg-red-50 border border-red-200 rounded-2xl p-6 flex gap-4">
            <AlertCircle size={20} className="text-red-500 flex-shrink-0 mt-0.5" />
            <div>
              <p className="font-700 text-red-700 mb-1">Could not generate exercise</p>
              <p className="text-sm text-red-600 leading-relaxed">{aiError || "Unknown error."}</p>
              <button onClick={() => setGenerationAttempt(value => value + 1)}
                className="mt-4 mr-4 text-sm font-700 text-red-600 underline">Retry</button>
              <button
                onClick={() => navigate(-1)}
                className="mt-4 text-sm font-700 text-red-600 underline"
              >
                Go back
              </button>
            </div>
          </div>
        </div>
      </div>
    );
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
      el.play().catch(() => {/* autoplay may be blocked — user gesture handles it */});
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

    return (
      <div className="max-w-2xl mx-auto pb-16">
        {/* Hidden <audio> element — drives play/pause/progress */}
        {audioUrl && (
          <audio
            ref={audioElRef}
            src={audioUrl}
            onPlay={() => setAudioPlaying(true)}
            onPause={() => setAudioPlaying(false)}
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
                  Listen, then answer. You can replay the audio.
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
    );
  }

  // ── SPEAKING ────────────────────────────────────────────────────────────────
  if (skill === "speaking") {
    return (
      <div className="max-w-2xl mx-auto pb-16">
        <Header />
        <SubmitErrorBanner />
        <div className="px-6 space-y-5">
          {/* Prompt card */}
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
          <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-8 text-center">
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
                    <p className="text-2xl font-800 text-gray-900 mb-1 tabular-nums">{fmt(recordingTime)}</p>
                    <p className="text-sm text-gray-400 mb-6">Recording in progress...</p>
                    <button
                      onClick={stopRecording}
                      className="flex items-center gap-2 bg-red-500 text-white px-6 py-3 rounded-xl font-700 text-sm hover:bg-red-600 transition-colors mx-auto"
                    >
                      <Square size={16} /> Stop Recording
                    </button>
                  </>
                ) : (
                  <>
                    <p className="text-base font-700 text-gray-900 mb-1">Ready to record?</p>
                    <p className="text-sm text-gray-400 mb-6">Tap the button and start speaking clearly.</p>
                    {transcribeError && (
                      <p className="text-xs text-red-500 mb-3">{transcribeError}</p>
                    )}
                    <button
                      onClick={startRecording}
                      className="flex items-center gap-2 bg-speak text-white px-6 py-3 rounded-xl font-700 text-sm hover:bg-speak-dark transition-colors mx-auto"
                    >
                      <Mic size={16} /> Start Recording
                    </button>
                  </>
                )}
              </>
            ) : (
              <>
                <div className="w-16 h-16 rounded-full bg-speak-bg flex items-center justify-center mx-auto mb-4">
                  <Mic size={26} className="text-speak" />
                </div>
                <p className="font-700 text-gray-900 mb-1">Recording saved</p>
                <p className="text-sm text-gray-400 mb-2">Duration: {fmt(recordingTime)}</p>
                <div className="bg-speak-bg rounded-xl p-3 mb-4 flex items-center gap-3 text-left">
                  <div className="w-8 h-8 rounded-full bg-speak flex items-center justify-center flex-shrink-0">
                    <Play size={14} className="text-white" />
                  </div>
                  <div className="flex-1 h-1.5 bg-speak/20 rounded-full">
                    <div className="h-full w-2/3 bg-speak rounded-full" />
                  </div>
                  <span className="text-xs text-speak font-500">{fmt(recordingTime)}</span>
                </div>

                {/* Transcription section */}
                {!transcript && !transcribing && !speakingEvalPending && (
                  <>
                    {transcribeError && (
                      <p className="text-xs text-red-500 mb-3 text-left">{transcribeError}</p>
                    )}
                    <button
                      onClick={handleTranscribe}
                      disabled={transcribing}
                      className="w-full mb-3 flex items-center justify-center gap-2 bg-brand-600 text-white py-2.5 rounded-xl font-700 text-sm hover:bg-brand-700 disabled:opacity-50 transition-colors"
                    >
                      <Loader2 size={15} className="hidden" /> Transcribe Recording
                    </button>
                  </>
                )}

                {transcribing && (
                  <div className="flex items-center justify-center gap-2 text-sm text-gray-500 mb-3">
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
                    <p className="text-xs font-700 text-red-600 uppercase tracking-wide mb-1.5">Evaluation failed</p>
                    <p className="text-sm text-gray-700 leading-relaxed">
                      Your speaking response was transcribed but evaluation encountered an error.
                      Your session has been saved — you can retry or try another practice.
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
                  <button
                    onClick={() => {
                      setHasRecording(false);
                      setRecordingTime(0);
                      setTranscript(null);
                      setTranscribeError("");
                      setSpeakingEvalPending(false);
                      recordedBlobRef.current = null;
                      recordedChunksRef.current = [];
                    }}
                    disabled={submitting || transcribing}
                    className="flex-1 flex items-center justify-center gap-2 bg-gray-100 text-gray-700 py-2.5 rounded-xl font-600 text-sm hover:bg-gray-200 disabled:opacity-40 transition-colors"
                  >
                    <RotateCcw size={15} /> Record Again
                  </button>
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
    );
  }

  // ── READING ─────────────────────────────────────────────────────────────────
  if (skill === "reading") {
    return (
      <div className="max-w-5xl mx-auto pb-16">
        <Header />
        <SubmitErrorBanner />
        <div className="px-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {/* Passage */}
            <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
              <div className="flex items-center gap-2 mb-4">
                <div className="w-6 h-6 rounded-lg bg-read-bg flex items-center justify-center">
                  <span className="text-read text-xs font-800">P</span>
                </div>
                <p className="text-sm font-700 text-gray-700">Reading Passage</p>
              </div>
              <div className="prose text-sm text-gray-700 leading-relaxed space-y-4 max-h-96 lg:max-h-none overflow-y-auto">
                {aiPassage.split("\n\n").map((para, i) => (
                  <p key={i}>{para}</p>
                ))}
              </div>
            </div>

            {/* Question */}
            <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 flex flex-col">
              <p className="text-xs font-600 text-gray-400 uppercase tracking-wide mb-1">
                Question {currentQ + 1} of {totalQuestions}
              </p>
              <p className="text-xs text-gray-500 mb-3 italic">{aiInstruction}</p>
              <p className="font-700 text-gray-900 text-base mb-5 leading-snug">{aiQuestion}</p>
              <div className="space-y-2.5 flex-1">
                {aiOptions.map((opt, i) => (
                  <button
                    key={i}
                    onClick={() => setAnswers((a) => ({ ...a, [currentQ]: i }))}
                    disabled={submitting}
                    aria-pressed={answers[currentQ] === i}
                    className={`w-full text-left px-4 py-3.5 rounded-xl border-2 text-sm font-500 transition-all ${
                      answers[currentQ] === i
                        ? "border-read bg-read-bg text-read"
                        : "border-gray-200 hover:border-read/40 hover:bg-read-bg/30 text-gray-700"
                    }`}
                  >
                    <span className="font-700 mr-2 text-gray-400">{String.fromCharCode(65 + i)}.</span>
                    {opt}
                  </button>
                ))}
              </div>
              <ObjectiveNavigation />
            </div>
          </div>
        </div>
      </div>
    );
  }

  // ── WRITING ─────────────────────────────────────────────────────────────────
  const wordCount = writingText.trim().split(/\s+/).filter(Boolean).length;
  return (
    <div className="max-w-2xl mx-auto pb-16">
      <Header />
      <SubmitErrorBanner />
      <div className="px-6 space-y-5">
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
          <p className="text-xs font-600 text-write uppercase tracking-wide mb-3">Writing prompt</p>
          <p className="text-gray-900 font-600 leading-relaxed text-base">{aiQuestion}</p>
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
                  wordCount >= 80 && wordCount <= 120
                    ? "text-success"
                    : wordCount > 120
                    ? "text-warning"
                    : "text-gray-600"
                }`}
              >
                {wordCount}
              </span>
              <span className="text-gray-300"> / 80–120</span>
            </span>
          </div>
        </div>

        <button
          onClick={handleSubmit}
          disabled={wordCount < 20 || submitting}
          className="w-full bg-write text-white py-3 rounded-xl font-700 text-sm hover:bg-write-dark disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
        >
          {submitting ? "Saving…" : "Submit Answer"}
        </button>
      </div>
    </div>
  );
}
