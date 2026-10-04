// Local verification artifact, never imported by the production application.
import { supabase } from "../src/lib/supabase";
import { authenticatedFetch } from "../src/lib/backend";

type Targets = {
  materials: { id: string; class_id: string; path: string }[];
  classes: { id: string; teacher_id: string }[];
  enrollments: { class_id: string; student_id: string }[];
  proofs: { id: string; path: string }[];
};
const output = document.querySelector("#results")!;
const button = document.querySelector<HTMLButtonElement>("#run")!;
const base = import.meta.env.VITE_SUPABASE_URL;
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY;
type Result = { check: string; result: "PASS" | "FAIL" | "SKIPPED"; evidence: unknown };
const denied = (status: number) => [400, 401, 403, 404].includes(status);

button.onclick = async () => {
  button.disabled = true;
  const results: Result[] = [];
  const report = (check: string, result: Result["result"], evidence: unknown) => {
    results.push({ check, result, evidence });
    output.textContent = JSON.stringify(results, null, 2);
  };
  let role = "unverified";
  try {
    const { data: { session }, error } = await supabase.auth.getSession();
    if (error || !session) throw new Error("No session");
    const { data: verified, error: verifyError } = await supabase.auth.getUser();
    const { data: profile, error: profileError } = await supabase.from("profiles").select("role,status").eq("id", session.user.id).maybeSingle();
    if (verifyError || profileError || verified.user?.id !== session.user.id || profile?.status !== "Active") throw new Error("Unverified session");
    role = profile.role;
    report("verified real session", "PASS", { role, status: profile.status });
    const targets: Targets = await (await fetch("/tests/.phase16e2a-targets.json")).json();
    const headers = { apikey: key, Authorization: `Bearer ${session.access_token}` };
    const allowed = role === "admin" ? targets.classes.map(row => row.id) : role === "teacher" ? targets.classes.filter(row => row.teacher_id === session.user.id).map(row => row.id) : targets.enrollments.filter(row => row.student_id === session.user.id).map(row => row.class_id);
    const chosen = targets.materials.filter(row => allowed.includes(row.class_id));
    const historical = targets.materials.find(row => row.id === "74b8069b-7f05-42d1-9969-c9ec0e13ccf0" && !allowed.includes(row.class_id));
    const unrelated = historical ?? targets.materials.find(row => !allowed.includes(row.class_id));
    if (unrelated) chosen.push(unrelated);
    else report(`${role} cross-class target`, "SKIPPED", "No material outside this actor's authorized classes");
    for (const [index, material] of chosen.entries()) {
      const authorized = allowed.includes(material.class_id);
      const direct = await fetch(`${base}/storage/v1/object/authenticated/materials/${encodeURI(material.path)}`, { headers });
      const bytes = new Uint8Array(await direct.arrayBuffer());
      const pdf = new TextDecoder().decode(bytes.slice(0, 4)) === "%PDF";
      report(`${role} ${authorized ? "enrolled/authorized" : "unenrolled"} direct material GET denied`, denied(direct.status) && !pdf ? "PASS" : "FAIL", { status: direct.status, pdfBytesReturned: pdf, responseBytes: bytes.length, authorizedClass: authorized, historicalTarget: material.id === "74b8069b-7f05-42d1-9969-c9ec0e13ccf0" });
      const signing = await authenticatedFetch(`/api/materials/${material.id}/download-url`);
      if (authorized) {
        const data = await signing.json();
        const signed = typeof data.url === "string" ? await fetch(data.url) : null;
        const content = signed ? new Uint8Array(await signed.arrayBuffer()) : new Uint8Array();
        const isPdf = new TextDecoder().decode(content.slice(0, 4)) === "%PDF";
        report(`${role} authorized signed material GET`, signing.ok && signed?.ok && isPdf ? "PASS" : "FAIL", { signingStatus: signing.status, objectStatus: signed?.status ?? null, pdfBytesReturned: isPdf, bytes: content.length });
        const extracted = await authenticatedFetch(`/api/materials/${material.id}/content`);
        const text = await extracted.json();
        report(`${role} authorized private PDF extraction`, extracted.ok && text.text?.length > 0 ? "PASS" : "FAIL", { status: extracted.status, pages: text.page_count ?? null, characters: typeof text.text === "string" ? text.text.length : 0 });
      } else report(`${role} unenrolled backend signing denied`, signing.status === 403 ? "PASS" : "FAIL", { status: signing.status, historicalTarget: material.id === "74b8069b-7f05-42d1-9969-c9ec0e13ccf0" });
    }
    const listing = await fetch(`${base}/storage/v1/object/list/materials`, { method: "POST", headers: { ...headers, "Content-Type": "application/json" }, body: JSON.stringify({ prefix: "", limit: 100 }) });
    const objects = await listing.json();
    report(`${role} direct material listing denied`, denied(listing.status) || (listing.ok && Array.isArray(objects) && objects.length === 0) ? "PASS" : "FAIL", { status: listing.status, visibleObjects: Array.isArray(objects) ? objects.length : 0 });
    for (const [actor, authHeaders] of [["anonymous", { apikey: key }], [role, headers]] as const) {
      const response = await fetch(`${base}/rest/v1/exercise_questions?select=id,correct_index&limit=1`, { headers: authHeaders });
      const rows = await response.json();
      report(`${actor} exercise_questions/correct_index denied`, denied(response.status) || (response.ok && Array.isArray(rows) && rows.length === 0) ? "PASS" : "FAIL", { status: response.status, visibleRows: Array.isArray(rows) ? rows.length : 0 });
    }
    const proof = targets.proofs[0];
    if (proof) {
      const direct = await fetch(`${base}/storage/v1/object/authenticated/payment-proofs/${encodeURI(proof.path)}`, { headers });
      report(`${role} direct payment proof GET denied`, denied(direct.status) ? "PASS" : "FAIL", { status: direct.status });
      const signing = await authenticatedFetch(`/api/storage/proof/${proof.id}`);
      if (role === "admin") {
        const data = await signing.json();
        const signed = typeof data.url === "string" ? await fetch(data.url) : null;
        report("Admin authorized signed proof GET", signing.ok && signed?.ok ? "PASS" : "FAIL", { signingStatus: signing.status, objectStatus: signed?.status ?? null });
      } else report(`${role} proof signing denied`, signing.status === 403 ? "PASS" : "FAIL", { status: signing.status });
    } else report("payment proof", "SKIPPED", "No supported existing proof locator");
    report(`${role} direct material INSERT/DELETE`, "SKIPPED", "No disposable live Storage fixture; restrictive migration predicates verified offline");
    if (role === "teacher") {
      const activeTeacher = await supabase.rpc("rls_is_teacher");
      report("canonical live Active Teacher helper", !activeTeacher.error && activeTeacher.data === true ? "PASS" : "FAIL", { result: activeTeacher.data === true, errorCode: activeTeacher.error?.code ?? null });
      const student = targets.enrollments.find(row => allowed.includes(row.class_id));
      if (student) {
        const relation = await supabase.rpc("rls_teacher_sees_student", { p_student_id: student.student_id });
        report("canonical live Teacher/Student relationship helper", !relation.error && relation.data === true ? "PASS" : "FAIL", { result: relation.data === true, errorCode: relation.error?.code ?? null });
      } else report("canonical live Teacher/Student relationship helper", "SKIPPED", "No taught Student fixture");
      report("Teacher recommendation Pending/Approved/Rejected live INSERT", "SKIPPED", "No transaction/rollback fixture or disposable recommendation configured; no rows inserted");
    }
  } catch {
    report("audit completion", "FAIL", "Session, target catalog or request unavailable; no credentials printed");
  } finally {
    output.textContent = JSON.stringify({ actor: role, results, totals: { pass: results.filter(row => row.result === "PASS").length, fail: results.filter(row => row.result === "FAIL").length, skipped: results.filter(row => row.result === "SKIPPED").length } }, null, 2);
    button.disabled = false;
  }
};
