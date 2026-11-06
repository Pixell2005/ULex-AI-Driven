// supabase/functions/approve-registration/index.ts
//
// Edge Function: approve-registration
// Purpose: Retryable invitation plus atomic database provisioning (migration 005).
//   1. [AUTH] Verifying caller is an authenticated, active Admin
//   2. Validating registration, payment review and optional target Class
//   3. Creating a Supabase Auth user (invite flow — student sets own password via email)
//   4. Inserting a profiles row (role = "student")
//   5. Inserting a class_students row only if a Class is selected
//   6. Updating registrations to status = "Approved"
//
// Called by: Admin RegistrationDetail page (POST with JSON body)
// Security: Uses SUPABASE_SERVICE_ROLE_KEY from Edge Function secrets (never in frontend)

import { createClient } from "jsr:@supabase/supabase-js@2";
import { approveRegistration, ApprovalError } from "../_shared/registration-approval.ts";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

Deno.serve(async (req: Request) => {
  // Handle CORS preflight
  if (req.method === "OPTIONS") {
    return new Response("ok", { headers: corsHeaders });
  }

  if (req.method !== "POST") {
    return new Response(JSON.stringify({ error: "Method not allowed" }), {
      status: 405,
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  }

  // ── Parse and validate input ──────────────────────────────────────────────
  let body: { registration_id?: string; assigned_class_id?: string | null; payment_reviewed?: boolean };
  try {
    body = await req.json();
  } catch {
    return new Response(JSON.stringify({ error: "Invalid JSON body" }), {
      status: 400,
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  }

  if (!body || typeof body !== "object" || Array.isArray(body)) return new Response(JSON.stringify({ error: "Invalid approval fields" }), { status: 400, headers: { ...corsHeaders, "Content-Type": "application/json" } });
  const { registration_id, assigned_class_id } = body;

  if (typeof registration_id !== "string" || !registration_id.trim() || (assigned_class_id != null && (typeof assigned_class_id !== "string" || !assigned_class_id.trim()))) {
    return new Response(
      JSON.stringify({ error: "A registration and a valid optional Class are required" }),
      { status: 400, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  // ── Resolve environment variables ─────────────────────────────────────────
  const supabaseUrl = Deno.env.get("SUPABASE_URL");
  const serviceRoleKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  const anonKey = Deno.env.get("SUPABASE_ANON_KEY");

  if (!supabaseUrl || !serviceRoleKey || !anonKey) {
    return new Response(
      JSON.stringify({ error: "Server configuration error" }),
      { status: 500, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  // ── [AUTHORIZATION] Verify caller is an authenticated, active Admin ────────
  //
  // 1. Extract the JWT from the Authorization header sent by the frontend.
  // 2. Use a user-scoped client (anon key + caller JWT) to resolve the caller's
  //    identity from auth.users without bypassing RLS.
  // 3. Query profiles using the service-role client (bypasses RLS) to verify
  //    role = 'admin' AND status = 'Active'.
  // 4. Only proceed if both checks pass.

  const authHeader = req.headers.get("Authorization");
  const callerToken = authHeader?.startsWith("Bearer ") ? authHeader.slice(7) : null;

  if (!callerToken) {
    return new Response(
      JSON.stringify({ error: "Unauthorized: missing authentication token" }),
      { status: 401, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  // Resolve caller identity using the user-scoped client
  const userClient = createClient(supabaseUrl, anonKey, {
    auth: {
      autoRefreshToken: false,
      persistSession: false,
      detectSessionInUrl: false,
    },
    global: { headers: { Authorization: `Bearer ${callerToken}` } },
  });

  const { data: { user: callerUser }, error: userError } = await userClient.auth.getUser();

  if (userError || !callerUser) {
    return new Response(
      JSON.stringify({ error: "Unauthorized: invalid or expired token" }),
      { status: 401, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  // Verify admin role and active status using service-role client
  const serviceClient = createClient(supabaseUrl, serviceRoleKey, {
    auth: { autoRefreshToken: false, persistSession: false },
  });

  const { data: callerProfile, error: profileLookupError } = await serviceClient
    .from("profiles")
    .select("id, role, status")
    .eq("id", callerUser.id)
    .maybeSingle();

  if (profileLookupError || !callerProfile) {
    return new Response(
      JSON.stringify({ error: "Forbidden: caller profile not found" }),
      { status: 403, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  if (callerProfile.role !== "admin") {
    return new Response(
      JSON.stringify({ error: "Forbidden: caller is not an admin" }),
      { status: 403, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  if (callerProfile.status !== "Active") {
    return new Response(
      JSON.stringify({ error: "Forbidden: admin account is not active" }),
      { status: 403, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  // RPCs preserve caller identity and recheck Active Admin inside each transaction.
  try {
    if (body.payment_reviewed !== true) return new Response(JSON.stringify({ error: "Review the payment proof before approval." }), { status: 400, headers: { ...corsHeaders, "Content-Type": "application/json" } });
    const result = await approveRegistration(userClient, serviceClient.auth.admin,
      registration_id, assigned_class_id ?? null,
      `${Deno.env.get("SITE_URL") ?? supabaseUrl}/accept-invite`, true);
    return new Response(JSON.stringify(result), {
      status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  } catch (error) {
    const status = error instanceof ApprovalError ? error.status : 502;
    const message = error instanceof ApprovalError ? error.message : "Approval outcome unconfirmed. Reload and retry for reconciliation.";
    return new Response(JSON.stringify({ error: message, ...(error instanceof ApprovalError && error.issues.length ? { error_code: "REGISTRATION_CORRECTION_REQUIRED", issues: error.issues } : {}) }), {
      status, headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  }
});
