import { averageScore, hasScore } from "../../lib/scores";
import { useState, useEffect } from "react";
import { GraduationCap, Loader2 } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";

// ── Types ─────────────────────────────────────────────────────────────────────

interface ProfileData {
  nim: string | null;
  phone: string | null;
}

interface StatsData {
  overall: number | null;
  totalSessions: number;
  bestSkill: string | null;
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function capitalize(s: string) { return s.charAt(0).toUpperCase() + s.slice(1); }

function computeStats(sessions: { skill: string; score: number }[]): StatsData {
  if (sessions.length === 0) return { overall: null, totalSessions: 0, bestSkill: null };

  const avg = averageScore;
  const overall = avg(sessions.map((s) => s.score));

  const skillScores: Record<string, number[]> = {};
  for (const s of sessions) {
    if (!skillScores[s.skill]) skillScores[s.skill] = [];
    skillScores[s.skill].push(s.score);
  }

  let bestSkill: string | null = null;
  let bestAvg = -1;
  for (const [skill, scores] of Object.entries(skillScores)) {
    const a = avg(scores);
    if (a != null && a > bestAvg) { bestAvg = a; bestSkill = skill; }
  }

  return { overall, totalSessions: sessions.length, bestSkill };
}

// ── Component ─────────────────────────────────────────────────────────────────

export default function StudentProfile() {
  const { user } = useApp();

  const [profile, setProfile] = useState<ProfileData>({ nim: null, phone: null });
  const [stats, setStats] = useState<StatsData>({ overall: null, totalSessions: 0, bestSkill: null });
  const [loading, setLoading] = useState(true);

  const name = user?.name ?? "Student";
  const initials = name.split(" ").map((w) => w[0]).join("").slice(0, 2).toUpperCase();

  useEffect(() => {
    if (!user?.id) return;

    async function load() {
      setLoading(true);

      // 1. Profile fields (nim, phone)
      const { data: prof } = await supabase
        .from("profiles")
        .select("nim, phone")
        .eq("id", user!.id)
        .maybeSingle();

      if (prof) setProfile({ nim: prof.nim, phone: prof.phone });

      // 2. Practice session stats
      const { data: sessions } = await supabase
        .from("practice_sessions")
        .select("skill, score")
        .eq("student_id", user!.id)
        .not("score", "is", null);

      if (sessions) {
        setStats(computeStats(sessions.filter(hasScore) as { skill: string; score: number }[]));
      }

      setLoading(false);
    }

    load();
  }, [user?.id]);

  return (
    <div className="p-6 lg:p-8 max-w-2xl mx-auto space-y-6">
      <h1 className="text-2xl font-800 text-gray-900">Profile</h1>

      {/* Avatar + level */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 flex items-center gap-5">
        <div className="w-16 h-16 rounded-2xl bg-brand-600 flex items-center justify-center text-white text-2xl font-800 flex-shrink-0">
          {initials}
        </div>
        <div className="flex-1">
          <p className="text-xl font-800 text-gray-900">{name}</p>
          <p className="text-sm text-gray-500">{user?.email ?? "—"}</p>
          <div className="flex items-center gap-2 mt-2">
            <span className="inline-flex items-center gap-1.5 bg-brand-50 text-brand-700 text-xs font-600 px-2.5 py-1 rounded-full border border-brand-100">
              <GraduationCap size={11} /> {user?.level ?? "—"}
            </span>
            <span className="text-xs text-gray-400">Current learning level</span>
          </div>
        </div>
      </div>

      {/* Stats */}
      {loading ? (
        <div className="flex items-center justify-center py-6">
          <Loader2 size={20} className="animate-spin text-brand-500" />
        </div>
      ) : (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {[
            { label: "Overall", val: stats.overall != null ? `${stats.overall}%` : "—" },
            { label: "Sessions", val: stats.totalSessions > 0 ? String(stats.totalSessions) : "—" },
            { label: "Best skill", val: stats.bestSkill ? capitalize(stats.bestSkill) : "—" },
            { label: "Level", val: user?.level ?? "—" },
          ].map(({ label, val }) => (
            <div key={label} className="bg-white rounded-2xl border border-gray-100 shadow-sm p-4 text-center">
              <p className="text-xl font-800 text-gray-900">{val}</p>
              <p className="text-xs text-gray-400 mt-0.5">{label}</p>
            </div>
          ))}
        </div>
      )}

      {/* Account Information (read-only) */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
        <h2 className="font-700 text-gray-900 mb-5">Account Information</h2>
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-500 text-gray-700 mb-1.5">Full name</label>
              <p className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm bg-gray-50 text-gray-700">
                {name}
              </p>
            </div>
            <div>
              <label className="block text-sm font-500 text-gray-700 mb-1.5">Student ID (NIM)</label>
              <p className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm bg-gray-50 text-gray-700">
                {profile.nim ?? "—"}
              </p>
            </div>
          </div>
          <div>
            <label className="block text-sm font-500 text-gray-700 mb-1.5">Email</label>
            <p className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm bg-gray-50 text-gray-700">
              {user?.email ?? "—"}
            </p>
          </div>
          <div>
            <label className="block text-sm font-500 text-gray-700 mb-1.5">Phone number</label>
            <p className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm bg-gray-50 text-gray-700">
              {profile.phone ?? "—"}
            </p>
          </div>
        </div>
      </div>

      {/* Level info */}
      <div className="bg-brand-50 border border-brand-100 rounded-2xl p-5">
        <p className="font-700 text-brand-700 mb-1">About your learning level</p>
        <p className="text-sm text-brand-600 leading-relaxed">
          Your level is <strong>{user?.level ?? "—"}</strong>. It is set by the admin based on your teacher's recommendation and your performance data. To request a level update, your teacher will submit a recommendation to the admin after reviewing your progress.
        </p>
      </div>
    </div>
  );
}
