import { accountErrors, normalizePhone, paymentContentError, paymentFileError, PAYMENT_MAX_BYTES } from "./account-validation.ts";

/** Public Pending-only intake. No Auth user creation, invite or automatic approval. */
export async function submitRegistration(req: Request, clientFactory: () => any): Promise<Response> {
  const reply = (status: number, value: object) => new Response(JSON.stringify(value), { status, headers: { "Content-Type": "application/json" } });
  // Bound multipart bytes independently of the untrusted Content-Length header.
  let form: FormData;
  try {
    if (!req.body || !req.headers.get("content-type")?.startsWith("multipart/form-data;")) return reply(400, { error: "Choose an image and complete all fields." });
    const reader = req.body.getReader(), chunks: Uint8Array[] = []; let total = 0;
    while (true) {
      const { value, done } = await reader.read(); if (done) break;
      total += value.byteLength;
      if (total > PAYMENT_MAX_BYTES + 65536) { await reader.cancel(); return reply(413, { error: "Upload is too large." }); }
      chunks.push(value);
    }
    const bytes = new Uint8Array(total); let offset = 0;
    for (const chunk of chunks) { bytes.set(chunk, offset); offset += chunk.byteLength; }
    form = await new Response(bytes, { headers: { "Content-Type": req.headers.get("content-type")! } }).formData();
  } catch { return reply(400, { error: "Invalid registration form." }); }
  const allowed = ["name", "email", "nim", "phone", "payment_proof"];
  if ([...form.keys()].some(key => !allowed.includes(key) || form.getAll(key).length !== 1)) return reply(400, { error: "Invalid registration fields." });
  const input = Object.fromEntries(allowed.slice(0,4).map(key => [key, form.get(key)]));
  const errors = accountErrors(input, true, true);
  if (Object.keys(errors).length) return reply(400, { error: "Check the highlighted fields.", field_errors: errors });
  const proof = form.get("payment_proof");
  if (!proof || typeof proof === "string") return reply(400, { error: "Payment proof is required." });
  const problem = paymentFileError(proof) ?? await paymentContentError(proof);
  if (problem) return reply(400, { error: problem });
  let client: any;
  try { client = clientFactory(); } catch { return reply(503, { error: "Registration is unavailable. Please try later." }); }
  const ext = { "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp" }[proof.type]!;
  const path = `${crypto.randomUUID()}.${ext}`;
  try {
    const { error } = await client.storage.from("payment-proofs").upload(path, proof, { contentType: proof.type, upsert: false });
    if (error) return reply(502, { error: "Payment proof upload failed. Please try again." });
  } catch { return reply(502, { error: "Payment proof upload was not confirmed. Please try again." }); }
  let result: any;
  try {
    result = await client.from("registrations").insert({
      name: (input.name as string).trim(), email: (input.email as string).trim().toLowerCase(),
      nim: (input.nim as string).trim(), phone: normalizePhone(input.phone as string),
      payment_proof_url: path, payment_status: "Pending", status: "Pending",
    });
  } catch {
    // The insert may have committed despite a transport failure. Never delete
    // proof or claim rollback on an ambiguous outcome.
    return reply(502, { error: "Registration outcome is unconfirmed. Contact support before submitting again." });
  }
  if (result.error) {
    try { await client.storage.from("payment-proofs").remove([path]); } catch { /* Admin may reconcile orphan proof. */ }
    if (result.error.code === "23505") return reply(409, { error: "This email or Student ID is already registered.", field_errors: { email: "Email or Student ID is already registered.", nim: "Email or Student ID is already registered." } });
    return reply(400, { error: "Registration could not be saved. Check your details and try again." });
  }
  return reply(200, { success: true, status: "Pending" });
}
