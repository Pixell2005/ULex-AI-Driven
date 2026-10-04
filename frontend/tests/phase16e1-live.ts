// Local audit artifact, never imported by the production application.
import { supabase } from "../src/lib/supabase";
import { authenticatedFetch } from "../src/lib/backend";
type Row = Record<string, unknown>;
type Targets = { profiles: Row[]; classes: Row[]; enrollments: Row[]; materials: Row[]; sessions: Row[]; registrations: Row[] };
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY;
const base = import.meta.env.VITE_SUPABASE_URL;
const cache = "ulex-phase16e1-known-targets";
const output = document.querySelector("#results")!;
const button = document.querySelector<HTMLButtonElement>("#run")!;
let results: { check: string; result: "PASS" | "FAIL" | "SKIPPED"; evidence: unknown }[] = [];
function report(check: string, result: "PASS" | "FAIL" | "SKIPPED", evidence: unknown) {
  results.push({ check, result, evidence }); output.textContent = JSON.stringify(results, null, 2);
}
async function read(table: string, select: string, headers: Record<string, string>, filter = "") {
  const response = await fetch(`${base}/rest/v1/${table}?select=${select}${filter}&limit=1000`, { headers });
  const data: unknown = await response.json();
  return { status: response.status, ok: response.ok, rows: Array.isArray(data) ? data as Row[] : [] };
}
function denied(status: number) { return [400, 401, 403, 404].includes(status); }
function objectPath(value: unknown, bucket: string): string | null {
  if (typeof value !== "string") return null;
  const marker = `/storage/v1/object/public/${bucket}/`;
  if (value.includes(marker)) return value.split(marker)[1];
  return value.startsWith("http") ? null : value;
}
document.querySelector<HTMLButtonElement>("#clear")!.onclick = () => { sessionStorage.removeItem(cache); report("target cache cleared", "PASS", "No credentials were cached"); };
button.onclick = async () => {
  button.disabled = true; results = [];
  try {
    const { data: { session } } = await supabase.auth.getSession();
    const headers: Record<string, string> = { apikey: key };
    let role = "anonymous"; let identity = "";
    if (session) {
      const { data: { user }, error } = await supabase.auth.getUser();
      const { data: profile, error: profileError } = await supabase.from("profiles").select("role,status").eq("id", session.user.id).maybeSingle();
      if (error || profileError || user?.id !== session.user.id || profile?.status !== "Active") throw new Error("Session is not verified active");
      identity = session.user.id; role = profile.role; headers.Authorization = `Bearer ${session.access_token}`;
    }
    report("verified actor", "PASS", { role });
    let targets: Targets | null = JSON.parse(sessionStorage.getItem(cache) ?? "null");
    if (role === "admin") {
      const definitions = [
        ["profiles", "profiles", "id,role"], ["classes", "classes", "id,teacher_id,description"],
        ["enrollments", "class_students", "class_id,student_id"], ["materials", "materials", "id,class_id,file_url"],
        ["sessions", "practice_sessions", "id,student_id"], ["registrations", "registrations", "id,payment_proof_url"],
      ];
      targets = { profiles: [], classes: [], enrollments: [], materials: [], sessions: [], registrations: [] };
      for (const [field, table, columns] of definitions) {
        const data = await read(table, columns, headers);
        if (!data.ok) throw new Error("Admin catalog unavailable");
        targets[field as keyof Targets] = data.rows;
      }
      sessionStorage.setItem(cache, JSON.stringify(targets));
      report("read-only Admin target catalog", "PASS", Object.fromEntries(Object.entries(targets).map(([k,v]) => [k,v.length])));
    }
    // Anonymous headers are independent of the authenticated browser session.
    for (const table of ["profiles", "classes", "class_students", "materials", "practice_sessions", "exercise_questions", "level_recommendations", "registrations"]) {
      const res = await read(table, table === "class_students" ? "class_id" : table === "exercise_questions" ? "id,correct_index" : "id", { apikey: key });
      report(`anonymous SELECT ${table} denied`, res.rows.length === 0 && (res.ok || denied(res.status)) ? "PASS" : "FAIL", { status: res.status, rows: res.rows.length });
    }
    const questions = await read("exercise_questions", "id,correct_index", headers);
    report(`${role} answer-key isolation`, questions.rows.length === 0 && (questions.ok || denied(questions.status)) ? "PASS" : "FAIL", { status: questions.status, rows: questions.rows.length });
    if (identity) {
      const own = await read("profiles", "id", headers, `&id=eq.${identity}`);
      report(`${role} own profile`, own.ok && own.rows.length === 1 ? "PASS" : "FAIL", { status: own.status, rows: own.rows.length });
      for (const table of ["classes", "class_students", "materials", "practice_sessions", "level_recommendations", "cefr_levels", "registrations"]) {
        const res = await read(table, table === "cefr_levels" ? "code" : table === "class_students" ? "class_id,student_id" : table === "classes" ? "id,teacher_id" : table === "materials" ? "id,class_id" : table === "practice_sessions" ? "id,student_id,score" : "id", headers);
        let correct = res.ok;
        if (role === "student" && table === "practice_sessions") correct &&= res.rows.every(row => row.student_id === identity);
        if (role === "student" && table === "class_students") correct &&= res.rows.every(row => row.student_id === identity);
        if (role === "teacher" && table === "classes") correct &&= res.rows.every(row => row.teacher_id === identity);
        if (role !== "admin" && table === "registrations") correct = res.rows.length === 0 && (res.ok || denied(res.status));
        report(`${role} SELECT ${table} scope`, correct ? "PASS" : "FAIL", { status: res.status, rows: res.rows.length });
      }
      const ownSessions = await read("practice_sessions", "score,skill", headers, `&student_id=eq.${identity}&score=not.is.null`);
      report(`${role} completed session metrics`, ownSessions.ok ? "PASS" : "FAIL", { completed: ownSessions.rows.length, average: ownSessions.rows.length ? Math.round(ownSessions.rows.reduce((total, row) => total + Number(row.score), 0) / ownSessions.rows.length) : null });
    }
    if (!targets) report("known-target cross-user checks", "SKIPPED", "Run Admin catalog first");
    if (targets && identity) {
      const allowedClasses = role === "admin" ? targets.classes.map(c => c.id) : role === "teacher" ? targets.classes.filter(c => c.teacher_id === identity).map(c => c.id) : targets.enrollments.filter(e => e.student_id === identity).map(e => e.class_id);
      if (role !== "admin") {
        const otherTeacher = targets.profiles.find(p => p.role === "teacher" && p.id !== identity);
        if (otherTeacher) {
          const res = await read("profiles", "id", headers, `&id=eq.${otherTeacher.id}`);
          report(`${role} unrelated Teacher profile denied`, res.rows.length === 0 && (res.ok || denied(res.status)) ? "PASS" : "FAIL", { status: res.status, rows: res.rows.length });
        }
        const unrelatedClass = targets.classes.find(c => !allowedClasses.includes(c.id));
        if (unrelatedClass) {
          const res = await read("classes", "id", headers, `&id=eq.${unrelatedClass.id}`);
          report(`${role} unrelated class denied`, res.rows.length === 0 && (res.ok || denied(res.status)) ? "PASS" : "FAIL", { status: res.status, rows: res.rows.length });
        } else report(`${role} unrelated class denied`, "SKIPPED", "No known unrelated class");
        if (targets.profiles.filter(p => p.role === "student").length < 2) report(`${role} second distinct Student isolation`, "SKIPPED", "Insufficient distinct Student identities");
        const otherSession = targets.sessions.find(s => s.student_id !== identity && (role === "student" || !targets.enrollments.some(e => e.student_id === s.student_id && allowedClasses.includes(e.class_id))));
        if (otherSession) {
          const res = await read("practice_sessions", "id", headers, `&id=eq.${otherSession.id}`);
          report(`${role} unrelated session denied`, res.rows.length === 0 && (res.ok || denied(res.status)) ? "PASS" : "FAIL", { status: res.status, rows: res.rows.length });
        } else report(`${role} unrelated session denied`, "SKIPPED", "No known unrelated session");
        const classTarget = role === "student" ? targets.classes[0] : targets.classes.find(c => c.teacher_id !== identity) ?? targets.classes[0];
        if (classTarget) {
          // Matching no-op probe: identical stored value, never alter business data.
          const q = new URLSearchParams({ id: `eq.${classTarget.id}`, select: "id" });
          const patch = await fetch(`${base}/rest/v1/classes?${q}`, { method: "PATCH", headers: { ...headers, "Content-Type": "application/json", Prefer: "return=representation" }, body: JSON.stringify({ description: classTarget.description }) });
          const value = await patch.json();
          report(`${role} class UPDATE denied (matching no-op probe)`, denied(patch.status) || (patch.ok && Array.isArray(value) && value.length === 0) ? "PASS" : "FAIL", { status: patch.status, rows: Array.isArray(value) ? value.length : 0, submittedValue: "unchanged stored description" });
        }
        // Same-role metadata probe; expose only matched-row count, never row values.
        const update = await fetch(`${base}/rest/v1/profiles?id=eq.${identity}&select=id`, { method: "PATCH", headers: { ...headers, "Content-Type": "application/json", Prefer: "return=representation" }, body: JSON.stringify({ role }) });
        const updated: unknown = await update.json();
        report(`${role} privileged profile UPDATE denied (matching no-op probe)`, [401,403].includes(update.status) || (update.ok && Array.isArray(updated) && updated.length === 0) ? "PASS" : "FAIL", { status: update.status, rows: Array.isArray(updated) ? updated.length : 0, submittedValue: "unchanged stored role" });
      }
      if (role !== "admin") {
        const deniedReview = await authenticatedFetch("/api/admin/recommendations/00000000-0000-4000-8000-000000000000/review", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ decision: "approve" }) });
        report(`${role} Admin review endpoint denied`, deniedReview.status === 403 ? "PASS" : "FAIL", { status: deniedReview.status });
      }
      const storageList = await fetch(`${base}/storage/v1/object/list/materials`, { method: "POST", headers: { ...headers, "Content-Type": "application/json" }, body: JSON.stringify({ prefix: "", limit: 1000 }) });
      const listData: unknown = await storageList.json();
      report(`${role} direct materials listing observation`, storageList.ok || denied(storageList.status) ? "PASS" : "FAIL", { status: storageList.status, objects: Array.isArray(listData) ? listData.length : 0, limitation: "Observation only; a listing is not cross-class content evidence" });
      for (const [bucket, tableRows, column] of [["materials", targets.materials, "file_url"], ["payment-proofs", targets.registrations, "payment_proof_url"]] as const) {
        const chosen = bucket === "materials" && role !== "admin" ? tableRows.find(row => !allowedClasses.includes(row.class_id)) ?? tableRows[0] : tableRows.find(row => row[column]);
        if (!chosen) { report(`${role} ${bucket} Storage`, "SKIPPED", "No known stored object"); continue; }
        const path = objectPath(chosen[column], bucket);
        if (!path) { report(`${role} ${bucket} Storage`, "SKIPPED", "Unsupported stored locator"); continue; }
        const publicHead = await fetch(`${base}/storage/v1/object/public/${bucket}/${path}`, { method: "HEAD", credentials: "omit" });
        report(`${bucket} public object HEAD denied (GET separately required)`, denied(publicHead.status) ? "PASS" : "FAIL", { status: publicHead.status });
        const publicGet = await fetch(`${base}/storage/v1/object/public/${bucket}/${path}`, { credentials: "omit" });
        const publicBytes = await publicGet.arrayBuffer();
        report(`${bucket} anonymous public GET denied`, denied(publicGet.status) ? "PASS" : "FAIL", { status: publicGet.status, bytes: publicBytes.byteLength, contentType: publicGet.headers.get("content-type") });
        const authorized = role === "admin" || (bucket === "materials" && allowedClasses.includes(chosen.class_id));
        const signed = await authenticatedFetch(bucket === "materials" ? `/api/materials/${chosen.id}/download-url` : `/api/storage/proof/${chosen.id}`);
        if (authorized) {
          const data = await signed.json();
          const head = data.url ? await fetch(data.url, { method: "HEAD" }) : null;
          report(`${role} ${bucket} signed URL`, signed.ok && head?.ok ? "PASS" : "FAIL", { signingStatus: signed.status, objectStatus: head?.status });
        } else report(`${role} ${bucket} signed URL denied`, signed.status === 403 ? "PASS" : "FAIL", { status: signed.status });
        const direct = await fetch(`${base}/storage/v1/object/authenticated/${bucket}/${path}`, { method: "HEAD", headers });
        report(`${role} ${bucket} direct object scope`, authorized ? (direct.ok || denied(direct.status) ? "PASS" : "FAIL") : (denied(direct.status) ? "PASS" : "FAIL"), { status: direct.status, authorizedTarget: authorized });
        if (!authorized && direct.ok) {
          const fetched = await fetch(`${base}/storage/v1/object/authenticated/${bucket}/${path}`, { headers });
          const bytes = await fetched.arrayBuffer();
          report(`${role} unauthorized ${bucket} content download denied`, !fetched.ok ? "PASS" : "FAIL", { status: fetched.status, bytes: bytes.byteLength, contentType: fetched.headers.get("content-type"), authorizedTarget: false });
        }
        if (bucket === "materials" && role !== "admin" && authorized) report(`${role} unrelated material Storage denial`, "SKIPPED", "No unrelated material target; own material is not cross-class evidence");
      }
      const ownMaterial = targets.materials.find(m => allowedClasses.includes(m.class_id));
      if (ownMaterial) {
        const extracted = await authenticatedFetch(`/api/materials/${ownMaterial.id}/content`);
        const data = await extracted.json();
        report(`${role} authorized private PDF extraction`, extracted.ok && typeof data.text === "string" && data.text.length > 0 ? "PASS" : "FAIL", { status: extracted.status, textCharacters: typeof data.text === "string" ? data.text.length : 0 });
      }
    }
    const definitions = [
      ["POST", "/api/ai/exercise", { material_id: "00000000-0000-4000-8000-000000000000", level: "A1", skill: "reading" }],
      ["POST", "/api/ai/evaluate", { session_id: "00000000-0000-4000-8000-000000000000", answer: "0" }],
      ["POST", "/api/ai/tts", { text: "audit", level: "A1" }],
      ["GET", "/api/materials/00000000-0000-4000-8000-000000000000", null],
      ["GET", "/api/storage/proof/00000000-0000-4000-8000-000000000000", null],
      ["POST", "/api/admin/recommendations/00000000-0000-4000-8000-000000000000/review", { decision: "approve" }],
    ] as const;
    for (const [method, path, body] of definitions) {
      const res = await fetch(`${import.meta.env.VITE_BACKEND_URL}${path}`, { method, headers: { "Content-Type": "application/json" }, ...(body ? { body: JSON.stringify(body) } : {}) });
      report(`missing JWT ${path}`, res.status === 401 ? "PASS" : "FAIL", { status: res.status });
    }
    output.textContent = JSON.stringify({ actor: role, results, totals: { pass: results.filter(r => r.result === "PASS").length, fail: results.filter(r => r.result === "FAIL").length, skipped: results.filter(r => r.result === "SKIPPED").length } }, null, 2);
  } catch { report("audit completion", "FAIL", "Session, connectivity or response unavailable; no credentials printed"); }
  finally { button.disabled = false; }
};
