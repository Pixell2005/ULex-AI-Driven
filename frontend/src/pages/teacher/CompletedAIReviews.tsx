import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { ChevronRight } from "lucide-react";
import { listTeacherAIReviews, type TeacherAIReviewSummary } from "../../lib/backend";
import { userError } from "../../lib/errors";

export default function CompletedAIReviews({ studentId }: { studentId: string }) {
  const [items, setItems] = useState<TeacherAIReviewSummary[]>([]);
  const [offset, setOffset] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const request = useRef<AbortController | null>(null);

  const load = useCallback(async (pageOffset: number) => {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setLoading(true);
    setError("");
    try {
      const data = await listTeacherAIReviews(studentId, pageOffset, controller.signal);
      if (controller.signal.aborted) return;
      setItems(previous => pageOffset === 0 ? data.items : [
        ...previous,
        ...data.items.filter(item => !previous.some(saved => saved.session_id === item.session_id)),
      ]);
      setOffset(pageOffset + data.items.length);
      setHasMore(data.has_more && data.items.length > 0);
    } catch (err) {
      if (!controller.signal.aborted) setError(userError(err));
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }, [studentId]);

  useEffect(() => {
    void load(0);
    return () => request.current?.abort();
  }, [load]);

  return (
    <section aria-labelledby="completed-ai-reviews" className="space-y-3 rounded-2xl border border-gray-100 bg-white p-5 shadow-sm">
      <h2 id="completed-ai-reviews" className="font-700 text-gray-900">AI Exercise Reviews</h2>
      {items.length > 0 && (
        <ul className="divide-y divide-gray-100">
          {items.map(item => (
            <li key={item.session_id}>
              <Link
                to={"/teacher/students/" + studentId + "/ai-reviews/" + item.session_id}
                className="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-lg px-2 py-3 focus-visible:outline-2 focus-visible:outline-brand-600 hover:bg-gray-50"
              >
                <div className="min-w-0 flex-1">
                  <p className="break-words text-sm font-600 text-gray-900">{item.material_title}</p>
                  <p className="text-xs text-gray-500">
                    <span className="capitalize">{item.skill}</span>
                    {item.level && " · " + item.level} · {item.class_name} · {new Date(item.created_at).toLocaleDateString()}
                  </p>
                </div>
                <span className="text-sm font-600 text-gray-700">{item.score}%</span>
                <span className={"rounded-full px-2.5 py-1 text-xs font-600 " + (
                  item.review?.status === "valid" ? "bg-success-bg text-success"
                    : item.review?.status === "needs_revision" ? "bg-danger-bg text-danger" : "bg-gray-100 text-gray-600"
                )}>
                  {item.review?.status === "valid" ? "Valid" : item.review?.status === "needs_revision" ? "Needs revision" : "Not reviewed"}
                </span>
                <ChevronRight aria-hidden="true" size={16} className="text-brand-600" />
              </Link>
            </li>
          ))}
        </ul>
      )}
      {error && (
        <div role="alert" className="text-sm text-danger">
          <p>{error}</p>
          <button type="button" className="mt-2 font-600 text-brand-700" onClick={() => void load(offset)}>Retry loading reviews</button>
        </div>
      )}
      {loading && <p role="status" className="text-sm text-gray-500">Loading completed exercises…</p>}
      {!loading && !error && items.length === 0 && <p className="text-sm text-gray-500">No completed exercises available to review.</p>}
      {hasMore && !loading && !error && (
        <button type="button" className="rounded-xl border border-gray-200 px-4 py-2 text-sm font-600 text-brand-700 hover:bg-brand-50" onClick={() => void load(offset)}>
          Show more reviews
        </button>
      )}
    </section>
  );
}
