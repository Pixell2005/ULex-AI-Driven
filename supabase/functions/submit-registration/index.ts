import { createClient } from "jsr:@supabase/supabase-js@2";
import { submitRegistration } from "../_shared/registration-submit.ts";
const cors = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type", "Access-Control-Allow-Methods": "POST, OPTIONS" };
Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  if (req.method !== "POST") return new Response("Method not allowed", { status: 405, headers: cors });
  // Remain closed until the reviewed gateway/shared abuse controls are deployed.
  if (Deno.env.get("REGISTRATION_INTAKE_ENABLED") !== "true") return new Response(JSON.stringify({ error: "Registration is temporarily unavailable. Please contact the administrator." }), { status: 503, headers: { ...cors, "Content-Type": "application/json" } });
  const response = await submitRegistration(req, () => {
    const url = Deno.env.get("SUPABASE_URL"), key = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
    if (!url || !key) throw new Error("Unavailable");
    return createClient(url, key, { auth: { persistSession: false, autoRefreshToken: false } });
  });
  for (const [key, value] of Object.entries(cors)) response.headers.set(key, value);
  return response;
});
