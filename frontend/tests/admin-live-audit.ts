// Dev-only, outside production entrypoints. Credentials stay inside this page.
import { supabase } from "../src/lib/supabase";
import { authenticatedFetch, getMaterialDownloadUrl, getPaymentProofUrl } from "../src/lib/backend";
const url = import.meta.env.VITE_SUPABASE_URL;
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY;
const output = document.querySelector("#results")!;
const reads = document.querySelector<HTMLButtonElement>("#reads")!;
const writes = document.querySelector<HTMLButtonElement>("#writes")!;
const results: unknown[] = [];
const report = (value: unknown) => { results.push(value); output.textContent = JSON.stringify(results, null, 2); };
let identity = "";
let candidates: { table: string; id: string; field: string; value: string | null }[] = [];
async function actorHeaders() {
  const { data: { session } } = await supabase.auth.getSession();
  if (!session) throw new Error("No session");
  const { data: { user }, error } = await supabase.auth.getUser();
  const { data: profile } = await supabase.from("profiles").select("role,status").eq("id", session.user.id).maybeSingle();
  if (error || user?.id !== session.user.id || profile?.role !== "admin" || profile.status !== "Active") throw new Error("Admin required");
  return { identity: session.user.id, headers: { apikey: key, Authorization: `Bearer ${session.access_token}` } };
}
reads.onclick = async () => {
  reads.disabled = true; writes.disabled = true; candidates = []; results.length = 0;
  try {
    const actor = await actorHeaders(); identity = actor.identity;
    report({ check: "verified active Admin", result: "PASS" });
    for (const table of ["profiles", "classes", "registrations", "practice_sessions", "level_recommendations", "cefr_levels", "materials", "class_students"]) {
      const columns = table === "cefr_levels" ? "code" : table === "class_students" ? "class_id" : table === "classes" ? "id,description" : ["registrations", "level_recommendations"].includes(table) ? "id,status" : "id";
      const response = await fetch(`${url}/rest/v1/${table}?select=${columns}&limit=1`, { headers: actor.headers });
      const data = await response.json();
      report({ check: `Admin SELECT ${table}`, status: response.status, visibleRows: Array.isArray(data) ? data.length : 0, result: response.ok ? "PASS" : "FAIL" });
      if (["classes", "registrations", "level_recommendations"].includes(table) && Array.isArray(data) && data[0]) {
        const field = table === "classes" ? "description" : "status";
        candidates.push({ table, id: data[0].id, field, value: data[0][field] });
      }
    }
    for (const actorName of ["Admin", "anonymous"]) {
      const headers = actorName === "Admin" ? actor.headers : { apikey: key };
      const response = await fetch(`${url}/rest/v1/exercise_questions?select=id,correct_index&correct_index=not.is.null&limit=1`, { headers });
      const data = await response.json();
      const rows = Array.isArray(data) ? data : [];
      report({ check: `${actorName} answer-key isolation`, status: response.status, visibleRows: rows.length, result: rows.length === 0 && (response.ok || response.status === 401 || response.status === 403) ? "PASS" : "FAIL" });
    }
    for (const table of ["profiles", "practice_sessions", "registrations", "classes", "materials", "level_recommendations", "class_students"]) {
      const response = await fetch(`${url}/rest/v1/${table}?select=${table === "class_students" ? "class_id" : "id"}&limit=1`, { headers: { apikey: key } });
      const data = await response.json(); const rows = Array.isArray(data) ? data : [];
      report({ check: `anonymous SELECT ${table}`, status: response.status, visibleRows: rows.length, result: rows.length === 0 && (response.ok || response.status === 401 || response.status === 403) ? "PASS" : "FAIL" });
    }
    for (const [table, column, bucket] of [["materials", "file_url", "materials"], ["registrations", "payment_proof_url", "payment-proofs"]]) {
      const { data, error } = await supabase.from(table).select(`id,${column}`).not(column, "is", null).limit(1);
      const row = data?.[0] as unknown as Record<string, string> | undefined;
      if (error || !row) { report({ check: `${bucket} public/signed access`, result: "SKIPPED", reason: "No visible stored object" }); continue; }
      const marker = `/storage/v1/object/public/${bucket}/`;
      const stored = row[column];
      const path = stored.includes(marker) ? stored.split(marker)[1] : stored.startsWith("http") ? "" : stored;
      if (!path) { report({ check: `${bucket} public access`, result: "SKIPPED", reason: "Unsupported stored path" }); continue; }
      const publicResponse = await fetch(`${url}${marker}${path}`, { method: "HEAD", credentials: "omit" });
      report({ check: `${bucket} anonymous public URL blocked`, status: publicResponse.status, result: publicResponse.ok ? "FAIL" : "PASS" });
      try {
        const signed = bucket === "materials" ? await getMaterialDownloadUrl(row.id) : await getPaymentProofUrl(row.id);
        const signedResponse = await fetch(signed, { method: "HEAD" });
        report({ check: `Admin ${bucket} authorized signed URL`, status: signedResponse.status, result: signedResponse.ok ? "PASS" : "FAIL" });
      } catch { report({ check: `Admin ${bucket} authorized signed URL`, result: "FAIL", reason: "Signing or object access unavailable" }); }
    }
    const noAuth = await fetch(`${import.meta.env.VITE_BACKEND_URL}/api/admin/recommendations/00000000-0000-4000-8000-000000000000/review`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ decision: "approve" }) });
    report({ check: "anonymous recommendation review denied", status: noAuth.status, result: noAuth.status === 401 ? "PASS" : "FAIL" });
    const missing = await authenticatedFetch("/api/admin/recommendations/00000000-0000-4000-8000-000000000000/review", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ decision: "approve" }) });
    report({ check: "Admin trusted review route reachable, missing row safe", status: missing.status, result: missing.status === 404 ? "PASS" : "FAIL" });
    report({ complete: true, note: "No row contents or secrets shown; empty recommendation reads do not prove visibility of populated history." });
    writes.disabled = candidates.length === 0;
  } catch { report({ result: "FAIL", check: "audit", reason: "Use an active Admin session and verify local services are available" }); }
  finally { reads.disabled = false; }
};
writes.onclick = async () => {
  reads.disabled = true; writes.disabled = true;
  try {
    const actor = await actorHeaders();
    if (actor.identity !== identity) throw new Error("Identity changed");
    for (const row of candidates) {
      const query = new URLSearchParams({ id: `eq.${row.id}`, [row.field]: row.value === null ? "is.null" : `eq.${row.value}`, select: "id" });
      const response = await fetch(`${url}/rest/v1/${row.table}?${query}`, { method: "PATCH", headers: { ...actor.headers, "Content-Type": "application/json", Prefer: "return=representation" }, body: JSON.stringify({ [row.field]: row.value }) });
      const data = await response.json();
      report({ check: `Admin same-value UPDATE ${row.table}`, status: response.status, matchedRows: Array.isArray(data) ? data.length : 0, result: response.ok && Array.isArray(data) && data.length === 1 ? "PASS" : "FAIL" });
    }
    if (!candidates.some(c => c.table === "level_recommendations")) report({ check: "Admin UPDATE populated level_recommendations", result: "SKIPPED", reason: "No real recommendation available" });
    report({ complete: "writes", note: "Same-value updates can fire triggers; no account/class/status value changed." });
  } catch { report({ check: "Admin permission writes", result: "FAIL" }); }
  finally { reads.disabled = false; }
};
