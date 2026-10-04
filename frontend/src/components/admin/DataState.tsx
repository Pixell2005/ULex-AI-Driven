export default function DataState({ loading, error, retry }: { loading: boolean; error: string; retry: () => void }) {
  return <div className="p-8 text-center" role={error ? "alert" : "status"}>
    <p className={error ? "text-danger" : "text-gray-400"}>{loading ? "Loading…" : error}</p>
    {error && <button onClick={retry} className="mt-3 text-brand-600 text-sm font-600">Retry</button>}
  </div>;
}
