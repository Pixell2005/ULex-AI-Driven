import { userError } from "../../lib/errors";
import { useState, useEffect } from "react";
import { useNavigate, useParams } from "react-router";
import { ArrowLeft, CheckCircle2, Star, Loader2, AlertCircle } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";

// ── Types ─────────────────────────────────────────────────────────────────────

interface StudentInfo {
  id: string;
  name: string;
  level: string | null;
}

interface CefrLevel {
  code: string;
  name: string;
  description: string | null;
}

// ── Helpers ───────────────────────────────────────────────────────────────────

const avg = (arr: number[]) => arr.length === 0 ? 0 : Math.round(arr.reduce((a, b) => a + b, 0) / arr.length);

// ── Component ─────────────────────────────────────────────────────────────────

export default function LevelRecommendation() {
  const { id } = useParams<{ id: string }>();
  const { user } = useApp();
  const navigate = useNavigate();

  const [student, setStudent] = useState<StudentInfo | null>(null);
  const [cefrLevels, setCefrLevels] = useState<CefrLevel[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Performance snapshot (from real practice_sessions)
  const [perfSnapshot, setPerfSnapshot] = useState<Record<string, number>>({});
  const [sessionCount, setSessionCount] = useState(0);
  const [avgScore, setAvgScore] = useState(0);

  // Form state
  const [recommendedLevel, setRecommendedLevel] = useState("");
  const [reason, setReason] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [submitted, setSubmitted] = useState(false);

  useEffect(() => {
    if (!user?.id || !id) return;

    async function load() {
      setLoading(true);
      setError("");

      // 1. Verify teacher teaches a class this student is in
      const { data: teacherClasses } = await supabase
        .from("classes")
        .select("id")
        .eq("teacher_id", user!.id);

      if (!teacherClasses || teacherClasses.length === 0) {
        setError("You have no assigned classes.");
        setLoading(false);
        return;
      }

      const classIds = teacherClasses.map((c) => c.id);
      const { data: enrollment } = await supabase
        .from("class_students")
        .select("student_id")
        .eq("student_id", id!)
        .in("class_id", classIds)
        .limit(1);

      if (!enrollment || enrollment.length === 0) {
        setError("Student not found in your classes.");
        setLoading(false);
        return;
      }

      // 2. Fetch student profile
      const { data: prof } = await supabase
        .from("profiles")
        .select("id, name, cefr_level")
        .eq("id", id!)
        .maybeSingle();

      if (!prof) {
        setError("Student profile not found.");
        setLoading(false);
        return;
      }

      setStudent({ id: prof.id, name: prof.name, level: prof.cefr_level });

      // 3. Fetch CEFR levels from the DB
      const { data: levelsData } = await supabase
        .from("cefr_levels")
        .select("code, name:label, description")
        .order("code");

      setCefrLevels((levelsData ?? []) as CefrLevel[]);

      // 4. Compute performance snapshot from practice_sessions
      const { data: sessData } = await supabase
        .from("practice_sessions")
        .select("skill, score")
        .eq("student_id", id!)
        .not("score", "is", null);

      if (sessData && sessData.length > 0) {
        const sessions = sessData as { skill: string; score: number }[];
        setSessionCount(sessions.length);
        setAvgScore(avg(sessions.map((s) => s.score)));

        const skillScores: Record<string, number[]> = { listening: [], speaking: [], reading: [], writing: [] };
        for (const s of sessions) {
          if (skillScores[s.skill]) skillScores[s.skill].push(s.score);
        }
        const snapshot: Record<string, number> = {};
        for (const [k, v] of Object.entries(skillScores)) {
          snapshot[k] = avg(v);
        }
        setPerfSnapshot(snapshot);
      }

      setLoading(false);
    }

    load();
  }, [user?.id, id]);

  // ── Submit recommendation ───────────────────────────────────────────────────

  async function handleSubmit() {
    if (!student || !user?.id || !recommendedLevel || recommendedLevel === student.level || !reason.trim()) return;
    setSubmitting(true);
    setSubmitError("");

    try {
      const { error: insertError } = await supabase.from("level_recommendations").insert({
        student_id: student.id,
        teacher_id: user.id,
        current_level: student.level ?? "A1",
        recommended_level: recommendedLevel,
        reason: reason.trim(),
        status: "Pending",
        performance_snapshot: Object.keys(perfSnapshot).length > 0 ? perfSnapshot : null,
        trend_note: sessionCount > 0
          ? `Based on ${sessionCount} completed sessions with an overall average of ${avgScore}%.`
          : null,
      });

      if (insertError) {
        throw new Error(insertError.message);
      }

      setSubmitted(true);
    } catch (err) {
      const msg = userError(err);
      console.error("ULex LevelRecommendation: request event");
      setSubmitError(msg);
    } finally {
      setSubmitting(false);
    }
  }

  // ── Render: loading / error ─────────────────────────────────────────────────

  if (loading) {
    return (
      <div className="p-6 lg:p-8 max-w-xl mx-auto">
        <div className="flex flex-col items-center gap-3 py-16">
          <Loader2 size={28} className="animate-spin text-brand-500" />
          <p className="text-sm text-gray-400">Loading…</p>
        </div>
      </div>
    );
  }

  if (error || !student) {
    return (
      <div className="p-6 lg:p-8 max-w-xl mx-auto space-y-5">
        <button onClick={() => navigate("/teacher/students")} className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700">
          <ArrowLeft size={16} /> Back to Students
        </button>
        <div className="bg-red-50 border border-red-200 rounded-2xl p-6 flex gap-3">
          <AlertCircle size={18} className="text-red-500 flex-shrink-0 mt-0.5" />
          <p className="font-600 text-red-700 text-sm">{error || "Student not found."}</p>
        </div>
      </div>
    );
  }

  // ── Render: success ─────────────────────────────────────────────────────────

  if (submitted) {
    return (
      <div className="p-6 lg:p-8 max-w-md mx-auto">
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-8 text-center">
          <div className="w-16 h-16 rounded-2xl bg-success-bg flex items-center justify-center mx-auto mb-5">
            <CheckCircle2 size={32} className="text-success" />
          </div>
          <h2 className="text-xl font-800 text-gray-900 mb-1">Recommendation submitted</h2>
          <p className="text-sm text-gray-500 mb-6 leading-relaxed">
            Your recommendation for <strong>{student.name}</strong> has been sent to the admin for review.
          </p>
          <div className="bg-gray-50 rounded-xl p-4 text-left text-sm space-y-2 mb-6">
            <div className="flex justify-between"><span className="text-gray-500">Student</span><span className="font-600 text-gray-900">{student.name}</span></div>
            <div className="flex justify-between"><span className="text-gray-500">Current level</span><span className="font-600 text-gray-900">{student.level ?? "—"}</span></div>
            <div className="flex justify-between"><span className="text-gray-500">Recommended</span><span className="font-600 text-brand-700">{recommendedLevel}</span></div>
            <div className="flex items-center justify-between">
              <span className="text-gray-500">Status</span>
              <span className="text-warning font-600">Pending Admin Review</span>
            </div>
          </div>
          <p className="text-xs text-gray-400 mb-6">The admin will review your recommendation and make the final decision on the student's level.</p>
          <button onClick={() => navigate(`/teacher/students/${student.id}`)} className="w-full bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors">
            Back to Student
          </button>
        </div>
      </div>
    );
  }

  // ── Render: form ────────────────────────────────────────────────────────────

  // Keep the current level visible so the full CEFR scale is clear.
  const availableLevels = cefrLevels;

  return (
    <div className="p-6 lg:p-8 max-w-xl mx-auto space-y-5">
      <button onClick={() => navigate(`/teacher/students/${student.id}`)} className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700">
        <ArrowLeft size={16} /> Back to Student
      </button>

      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-brand-50 flex items-center justify-center">
          <Star size={18} className="text-brand-600" />
        </div>
        <div>
          <h1 className="text-xl font-800 text-gray-900">Level Recommendation</h1>
          <p className="text-sm text-gray-500">for {student.name}</p>
        </div>
      </div>

      {/* Current performance */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <h2 className="font-700 text-gray-900 mb-3">Student Performance Summary</h2>
        <div className="grid grid-cols-3 gap-3 mb-4">
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <p className="text-xs text-gray-400 mb-0.5">Current Level</p>
            <p className="font-800 text-gray-900">{student.level ?? "—"}</p>
          </div>
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <p className="text-xs text-gray-400 mb-0.5">Avg Score</p>
            <p className="font-800 text-brand-600">{avgScore > 0 ? `${avgScore}%` : "—"}</p>
          </div>
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <p className="text-xs text-gray-400 mb-0.5">Sessions</p>
            <p className="font-800 text-gray-900">{sessionCount > 0 ? sessionCount : "—"}</p>
          </div>
        </div>
        {Object.values(perfSnapshot).some((v) => v > 0) && (
          <div className="space-y-2">
            {Object.entries(perfSnapshot).map(([skill, score]) => (
              <div key={skill} className="flex items-center justify-between text-sm">
                <span className="text-gray-600 capitalize">{skill}</span>
                <div className="flex items-center gap-3 w-40">
                  <div className="flex-1 h-1.5 bg-gray-100 rounded-full overflow-hidden">
                    <div className="h-full bg-brand-400 rounded-full" style={{ width: `${score}%` }} />
                  </div>
                  <span className="font-600 text-gray-700 w-8 text-right">{score > 0 ? `${score}%` : "—"}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Recommendation form */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <h2 className="font-700 text-gray-900 mb-4">Recommendation Details</h2>

        <div className="mb-4">
          <label className="block text-sm font-500 text-gray-700 mb-2">Current level</label>
          <div className="px-3.5 py-2.5 bg-gray-50 border border-gray-200 rounded-xl text-sm text-gray-500">{student.level ?? "—"}</div>
        </div>

        <div className="mb-4">
          <label className="block text-sm font-500 text-gray-700 mb-2">Recommended level *</label>
          <p className="text-xs text-gray-500 mb-3">CEFR levels: A1, A2, B1, B2, C1, C2. Choose a different level to recommend a change.</p>
          <div className="space-y-2">
            {availableLevels.length === 0 ? (
              <p className="text-sm text-gray-400 py-4 text-center">No other levels available.</p>
            ) : (
              availableLevels.map((l) => (
                <button
                  key={l.code}
                  type="button"
                  disabled={l.code === student.level}
                  aria-pressed={recommendedLevel === l.code}
                  onClick={() => setRecommendedLevel(l.code)}
                  className={`w-full text-left p-3.5 rounded-xl border-2 transition-all disabled:bg-gray-50 disabled:cursor-not-allowed ${recommendedLevel === l.code ? "border-brand-600 bg-brand-50" : "border-gray-200 enabled:hover:border-brand-300"}`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className={`font-700 text-sm ${recommendedLevel === l.code ? "text-brand-700" : "text-gray-900"}`}>{l.code} — {l.name}</p>
                    {l.code === student.level && <span className="text-xs font-600 text-brand-700 bg-brand-50 rounded-full px-2 py-1">Current level</span>}
                  </div>
                  {l.description && <p className="text-xs text-gray-500 mt-0.5">{l.description}</p>}
                </button>
              ))
            )}
          </div>
        </div>

        <div className="mb-5">
          <label className="block text-sm font-500 text-gray-700 mb-2">Reason for recommendation *</label>
          <textarea
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            rows={4}
            placeholder="Describe the student's progress and why you recommend this level change..."
            className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all resize-none"
          />
        </div>

        <div className="bg-brand-50 border border-brand-100 rounded-xl px-4 py-3 mb-5">
          <p className="text-xs text-brand-700 font-500">
            You are submitting a recommendation — the admin will review and make the final decision on the student's level. The level will not change automatically.
          </p>
        </div>

        {submitError && (
          <div className="flex items-center gap-2 bg-danger-bg border border-danger/20 text-danger text-sm rounded-xl px-4 py-3 mb-4">
            <AlertCircle size={15} /> {submitError}
          </div>
        )}

        <button
          onClick={handleSubmit}
          disabled={!recommendedLevel || !reason.trim() || submitting}
          className="w-full bg-brand-600 text-white py-3 rounded-xl font-700 text-sm hover:bg-brand-700 disabled:opacity-40 transition-colors flex items-center justify-center gap-2"
        >
          {submitting && <Loader2 size={15} className="animate-spin" />}
          {submitting ? "Submitting…" : "Submit Recommendation"}
        </button>
      </div>
    </div>
  );
}
