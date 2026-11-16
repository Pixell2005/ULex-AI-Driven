import { createClient } from "jsr:@supabase/supabase-js@2";
import { submitRegistration } from "../_shared/registration-submit.ts";
import { beforeDeadline, registrationFingerprints } from "../_shared/registration-intake.ts";

const cors = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type", "Access-Control-Allow-Methods": "POST, OPTIONS" };
const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

function unavailable() {
  return Response.json({ error: "Registration is temporarily unavailable. Please contact the administrator." }, { status: 503, headers: cors });
}

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  if (req.method !== "POST") return new Response("Method not allowed", { status: 405, headers: cors });
  if (Deno.env.get("REGISTRATION_INTAKE_ENABLED") !== "true") return unavailable();
  const url = Deno.env.get("SUPABASE_URL");
  const key = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  const secret = Deno.env.get("REGISTRATION_INTAKE_HMAC_KEY");
  if (!url || !key || !secret || !/^[0-9a-f]{64}$/i.test(secret)) return unavailable();

  const signal = AbortSignal.any([req.signal, AbortSignal.timeout(30_000)]);
  const bodySignal = AbortSignal.any([signal, AbortSignal.timeout(20_000)]);
  try {
    const client = createClient(url, key, {
      auth: { persistSession: false, autoRefreshToken: false },
      global: {
        fetch: (input, init) => fetch(input, {
          ...init,
          signal: init?.signal ? AbortSignal.any([signal, init.signal]) : signal,
        }),
      },
    });
    const start = await beforeDeadline(bodySignal, () => client.rpc("start_registration_intake"));
    if (start.error) return unavailable();
    if (start.data === null) {
      return Response.json({ error: "Too many registration attempts. Please try again later." },
        { status: 429, headers: { ...cors, "Retry-After": "60" } });
    }
    const attempt = start.data;
    if (typeof attempt !== "string" || !uuid.test(attempt)) return unavailable();

    const response = await submitRegistration(req, () => client, {
      signal,
      bodySignal,
      async claim(fields, proof) {
        const fingerprints = await beforeDeadline(signal, () => registrationFingerprints(secret, fields, proof));
        const { data, error } = await beforeDeadline(signal, () => client.rpc(
          "claim_registration_intake", { p_attempt: attempt, ...fingerprints },
        ));
        if (error || (data !== "allowed" && data !== "replay" && data !== "limited")) throw new Error("Intake unavailable");
        return data;
      },
    });
    for (const [name, value] of Object.entries(cors)) response.headers.set(name, value);
    return response;
  } catch {
    return unavailable();
  }
});
