// Dev-server-only harness; not imported by the production application.
// Same-value PATCH checks can still fire database update triggers.
import { supabase } from "../src/lib/supabase";

const output = document.querySelector("#results")!;
const reads = document.querySelector<HTMLButtonElement>("#reads")!;
const writes = document.querySelector<HTMLButtonElement>("#writes")!;
let candidates: { label: string; table: string; id: string; field: string; value: unknown }[] = [];
let identity: string | null = null;
const results: unknown[] = [];
const report = (value: unknown) => {
  results.push(value);
  output.textContent = JSON.stringify(results, null, 2);
};
async function headers() {
  const { data: { session }, error } = await supabase.auth.getSession();
  if (error) throw new Error("Session lookup failed");
  return {
    session,
    headers: {
      apikey: import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY,
      ...(session ? { Authorization: `Bearer ${session.access_token}` } : {}),
    },
  };
}
reads.onclick = async () => {
  reads.disabled = true;
  writes.disabled = true;
  candidates = [];
  results.length = 0;
  try {
    const auth = await headers();
    identity = auth.session?.user.id ?? null;
    if (identity) {
      const { data: verified, error } = await supabase.auth.getUser();
      const { data: profile } = await supabase.from("profiles").select("role,status").eq("id", identity).maybeSingle();
      if (error || verified.user?.id !== identity || profile?.role !== "student" || profile.status !== "Active") {
        throw new Error("Use an active Student or anonymous session for this audit");
      }
    }
    report({ actor: identity ? "verified active Student" : "anonymous" });
    const checks = [
      { label: "other profiles", table: "profiles", columns: "id", filter: identity ? `&id=neq.${identity}` : "" },
      { label: "other practice sessions", table: "practice_sessions", columns: "id,score", filter: identity ? `&student_id=neq.${identity}` : "", field: "score" },
      ...(identity ? [{ label: "own practice sessions", table: "practice_sessions", columns: "id,score", filter: `&student_id=eq.${identity}`, field: "score" }] : []),
      { label: "answer keys", table: "exercise_questions", columns: "id,correct_index", filter: "&correct_index=not.is.null" },
      { label: "other registrations", table: "registrations", columns: "id", filter: auth.session?.user.email ? `&email=neq.${encodeURIComponent(auth.session.user.email)}` : "" },
      { label: "classes", table: "classes", columns: "id,description", filter: "", field: "description" },
      { label: "materials", table: "materials", columns: "id,description,file_url", filter: "", field: "description" },
      { label: "other recommendations", table: "level_recommendations", columns: "id", filter: identity ? `&student_id=neq.${identity}` : "" },
      { label: "enrollments", table: "class_students", columns: "class_id", filter: "" },
      { label: "chapters", table: "chapters", columns: "id", filter: "" },
      { label: "CEFR levels", table: "cefr_levels", columns: "code", filter: "" },
    ];
    for (const check of checks) {
      const response = await fetch(`${import.meta.env.VITE_SUPABASE_URL}/rest/v1/${check.table}?select=${check.columns}${check.filter}&limit=2`, { headers: auth.headers });
      const data = await response.json();
      const rows = Array.isArray(data) ? data : [];
      report({ operation: "SELECT", resource: check.label, status: response.status, visibleRows: rows.length,
        ...(check.table === "exercise_questions" ? { answerKeyColumnReturned: rows.some(row => Object.hasOwn(row, "correct_index")), nonNullAnswerKeyReturned: rows.some(row => row.correct_index != null) } : {}),
        ...(!response.ok ? { errorCode: data.code ?? "request rejected" } : {}),
      });
      if (check.field && rows[0]) candidates.push({ label: check.label, table: check.table, id: rows[0].id, field: check.field, value: rows[0][check.field] });
    }
    // Check known public URLs without downloading file contents.
    for (const [table, column, bucket] of [
      ["materials", "file_url", "materials"],
      ["registrations", "payment_proof_url", "payment-proofs"],
    ]) {
      const response = await fetch(`${import.meta.env.VITE_SUPABASE_URL}/rest/v1/${table}?select=${column}&${column}=not.is.null&limit=1`, { headers: auth.headers });
      const data = await response.json();
      const value = Array.isArray(data) ? data[0]?.[column] : null;
      if (!value) { report({ operation: "Storage HEAD", resource: bucket, result: "no visible file URL; unverified" }); continue; }
      const url = new URL(value);
      const expected = new URL(import.meta.env.VITE_SUPABASE_URL);
      if (url.origin !== expected.origin || !url.pathname.startsWith(`/storage/v1/object/public/${bucket}/`)) {
        report({ operation: "Storage HEAD", resource: bucket, result: "not a matching Supabase public URL; skipped" }); continue;
      }
      const fileResponse = await fetch(url, { method: "HEAD", credentials: "omit" });
      report({ operation: "unauthenticated Storage HEAD", resource: bucket, status: fileResponse.status });
    }
    report({ complete: "reads", note: "200 with zero rows is inconclusive without a known target. No row contents displayed." });
    writes.disabled = candidates.length === 0;
  } catch {
    report({ error: "Audit could not complete; check connectivity and use an active Student or anonymous session." });
  } finally { reads.disabled = false; }
};
writes.onclick = async () => {
  writes.disabled = true;
  reads.disabled = true;
  try {
    const auth = await headers();
    if ((auth.session?.user.id ?? null) !== identity) throw new Error("Session changed");
    for (const row of candidates) {
      // Do not overwrite a concurrent edit made after the read checks.
      const unchanged = row.value === null ? "is.null" : `eq.${encodeURIComponent(String(row.value))}`;
      const response = await fetch(`${import.meta.env.VITE_SUPABASE_URL}/rest/v1/${row.table}?id=eq.${row.id}&${row.field}=${unchanged}&select=id`, {
        method: "PATCH",
        headers: { ...auth.headers, "Content-Type": "application/json", Prefer: "return=representation" },
        body: JSON.stringify({ [row.field]: row.value }),
      });
      const data = await response.json();
      report({ operation: "same-value UPDATE", resource: row.label, status: response.status,
        affectedRows: Array.isArray(data) ? data.length : 0, ...(!response.ok ? { errorCode: data.code ?? "request rejected" } : {}) });
    }
    report({ complete: "updates", note: "Only existing values resubmitted; update triggers may execute. INSERT/DELETE not tested." });
  } catch { report({ error: "Update audit could not complete" }); }
  finally { reads.disabled = false; }
};
