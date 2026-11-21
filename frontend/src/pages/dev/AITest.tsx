import { userError } from "../../lib/errors";
import { useState } from "react";
import { Sparkles, Loader2, AlertCircle, CheckCircle2 } from "lucide-react";
import { testAIQuestion, type AITestResponse } from "../../lib/backend";

/**
 * Developer connectivity test page: React → FastAPI → OpenAI → React.
 * Route: /dev/ai-test
 *
 * This page is NOT linked from any production navigation.
 * It exists only to verify the full frontend→backend→AI round-trip works.
 */

const CEFR_LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"] as const;

export default function AITest() {
  const [topic, setTopic] = useState("introducing yourself");
  const [level, setLevel] = useState<string>("A1");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<AITestResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleTest() {
    setLoading(true);
    setResult(null);
    setError(null);

    try {
      const data = await testAIQuestion({ topic, level });
      setResult(data);
    } catch (err) {
      setError(userError(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-page flex items-center justify-center p-6">
      <div className="w-full max-w-lg">

        {/* Header */}
        <div className="text-center mb-8">
          <div className="w-14 h-14 rounded-2xl bg-brand-50 flex items-center justify-center mx-auto mb-4">
            <Sparkles size={28} className="text-brand-600" />
          </div>
          <h1 className="text-2xl font-800 text-gray-900">AI Connectivity Test</h1>
          <p className="text-sm text-gray-500 mt-1">
            React → FastAPI → OpenAI → React
          </p>
          <span className="inline-block mt-2 text-xs font-600 px-2.5 py-1 rounded-full bg-yellow-50 text-yellow-700 border border-yellow-200">
            Developer page — not in production navigation
          </span>
        </div>

        {/* Form */}
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 space-y-5">

          <div>
            <label className="block text-xs font-700 text-gray-500 uppercase tracking-wide mb-2">
              Topic
            </label>
            <input
              type="text"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="e.g. introducing yourself"
              className="w-full border border-gray-200 rounded-xl px-4 py-3 text-sm text-gray-900 outline-none focus:border-brand-400 transition-colors"
            />
          </div>

          <div>
            <label className="block text-xs font-700 text-gray-500 uppercase tracking-wide mb-2">
              CEFR Level
            </label>
            <div className="flex gap-2 flex-wrap">
              {CEFR_LEVELS.map((l) => (
                <button
                  key={l}
                  onClick={() => setLevel(l)}
                  className={`px-4 py-2 rounded-lg text-sm font-700 border-2 transition-all ${
                    level === l
                      ? "bg-brand-600 text-white border-brand-600"
                      : "bg-white text-gray-600 border-gray-200 hover:border-brand-300"
                  }`}
                >
                  {l}
                </button>
              ))}
            </div>
          </div>

          <button
            onClick={handleTest}
            disabled={loading || !topic.trim()}
            className="w-full bg-brand-600 text-white py-3 rounded-xl font-700 text-sm hover:bg-brand-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors flex items-center justify-center gap-2"
          >
            {loading ? (
              <>
                <Loader2 size={16} className="animate-spin" />
                Asking OpenAI…
              </>
            ) : (
              <>
                <Sparkles size={16} />
                Generate Question
              </>
            )}
          </button>
        </div>

        {/* Error state */}
        {error && (
          <div className="mt-4 bg-red-50 border border-red-200 rounded-2xl p-5 flex gap-3">
            <AlertCircle size={18} className="text-red-500 flex-shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-700 text-red-700 mb-0.5">Request failed</p>
              <p className="text-xs text-red-600 leading-relaxed break-all">{error}</p>
            </div>
          </div>
        )}

        {/* Success state */}
        {result && (
          <div className="mt-4 bg-white border border-gray-100 rounded-2xl shadow-sm p-6 space-y-4">
            <div className="flex items-center gap-2">
              <CheckCircle2 size={18} className="text-success" />
              <p className="text-sm font-700 text-gray-900">Question generated</p>
            </div>

            <div className="bg-gray-50 rounded-xl p-4">
              <p className="text-base font-600 text-gray-900 leading-relaxed">
                {result.question}
              </p>
            </div>

            <div className="flex items-center gap-4 text-xs text-gray-400 pt-1 border-t border-gray-100">
              <span>Model: <span className="font-600 text-gray-600">{result.model}</span></span>
              <span>Level: <span className="font-600 text-gray-600">{level}</span></span>
              <span>Topic: <span className="font-600 text-gray-600">{topic}</span></span>
            </div>
          </div>
        )}

      </div>
    </div>
  );
}
