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
// Security: Reads service credentials only from the Edge runtime.

import { createClient } from "jsr:@supabase/supabase-js@2";
import { approveRegistration, ApprovalError } from "../_shared/registration-approval.ts";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

const stagingRef = "ykliudmkzuisbuesopel";
const stagingUrl = `https://${stagingRef}.supabase.co`;
const approvalBuild = "f0361a57b62cc9d24c8b449b720cd32953e67f99525c3048be9ae13a155f1de9";
const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
const legacyJwt = /^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/;

function openBuildProblem() {
  const pin = Deno.env.get("ULEX_APPROVAL_OPEN_BUILD");
  if (!pin) return "OPEN_BUILD_MISSING";
  if (pin !== approvalBuild) return "OPEN_BUILD_MISMATCH";
  return null;
}

function readApiKey(managedName: string, legacyName: string, opaquePattern: RegExp) {
  const managed = Deno.env.get(managedName);
  if (managed !== undefined) {
    try {
      const key = JSON.parse(managed)?.default;
      if (typeof key === "string" && key === key.trim() && opaquePattern.test(key)) {
        return { key, source: "MANAGED_DEFAULT" } as const;
      }
    } catch {
      // Never log the configuration or JSON parse error.
    }
    return "MANAGED_KEY_INVALID";
  }
  const key = Deno.env.get(legacyName);
  if (!key) return "KEY_MISSING";
  if (key !== key.trim()) return "KEY_INVALID";
  if (opaquePattern.test(key)) return { key, source: "LEGACY_VARIABLE_OPAQUE" } as const;
  if (legacyJwt.test(key)) return { key, source: "LEGACY_JWT" } as const;
  return "KEY_INVALID";
}

type ApiKey = Exclude<ReturnType<typeof readApiKey>, string>;

function approvalRuntime() {
  const supabaseUrl = Deno.env.get("SUPABASE_URL");
  if (supabaseUrl !== stagingUrl) return "API_ORIGIN_MISMATCH";
  const service = readApiKey("SUPABASE_SECRET_KEYS", "SUPABASE_SERVICE_ROLE_KEY", /^sb_secret_[A-Za-z0-9_-]+$/);
  if (typeof service === "string") return `SERVICE_${service}` as const;
  const user = readApiKey("SUPABASE_PUBLISHABLE_KEYS", "SUPABASE_ANON_KEY", /^sb_publishable_[A-Za-z0-9_-]+$/);
  if (typeof user === "string") return `ANON_${user}` as const;
  return { supabaseUrl, service, user };
}

function serviceFetch(service: ApiKey): typeof fetch {
  return async (input, init) => {
    const request = new Request(input, init);
    if (new URL(request.url).origin !== stagingUrl) throw new Error("Approval API origin mismatch");
    const headers = new Headers(request.headers);
    headers.set("apikey", service.key);
    // Some SDK versions send the opaque key as a Bearer fallback on REST and Auth.
    if (service.source === "LEGACY_JWT") headers.set("Authorization", `Bearer ${service.key}`);
    else headers.delete("Authorization");
    return fetch(new Request(request, { headers, redirect: "error" }));
  };
}

type BuildProblem = NonNullable<ReturnType<typeof openBuildProblem>>;
type RuntimeProblem = Extract<ReturnType<typeof approvalRuntime>, string>;
type ApprovalUnavailableReason = BuildProblem | RuntimeProblem |
  "TARGET_MISMATCH" | "BUILD_INVALID" | "MODE_CLOSED" | "MODE_INVALID" |
  "SMOKE_CONFIG_INVALID" | "SMOKE_TARGET_MISMATCH" | "SMOKE_ADMIN_MISMATCH" | "SMOKE_ACCOUNT_UNAVAILABLE";

function approvalGate() {
  const deployment = Deno.env.get("DENO_DEPLOYMENT_ID");
  if (!deployment?.startsWith(`${stagingRef}_`)) return approvalUnavailable("TARGET_MISMATCH");
  if (!/^[0-9a-f]{64}$/.test(approvalBuild)) return approvalUnavailable("BUILD_INVALID");
  const mode = Deno.env.get("ULEX_APPROVAL_MODE");
  if (mode === "open") {
    const problem = openBuildProblem();
    return problem ? approvalUnavailable(problem) : { mode: "open" } as const;
  }
  if (mode === "closed") {
    // A closed probe can check the pin and injected configuration without creating a client.
    const problem = openBuildProblem();
    if (problem) return approvalUnavailable("MODE_CLOSED", problem);
    const runtime = approvalRuntime();
    if (typeof runtime === "string") return approvalUnavailable("MODE_CLOSED", runtime);
    return approvalUnavailable("MODE_CLOSED", "READY", runtime.service.source);
  }
  if (mode === undefined) return approvalUnavailable("MODE_CLOSED");
  if (mode !== "smoke") return approvalUnavailable("MODE_INVALID");
  const adminId = Deno.env.get("ULEX_APPROVAL_SMOKE_ADMIN_ID") ?? "";
  const registrationId = Deno.env.get("ULEX_APPROVAL_SMOKE_REGISTRATION_ID") ?? "";
  const classId = Deno.env.get("ULEX_APPROVAL_SMOKE_CLASS_ID") ?? "";
  const accountId = Deno.env.get("ULEX_APPROVAL_SMOKE_ACCOUNT_ID") ?? "";
  if (![adminId, registrationId, classId, accountId].every(id => uuid.test(id))) return approvalUnavailable("SMOKE_CONFIG_INVALID");
  return { mode: "smoke", adminId: adminId.toLowerCase(), registrationId: registrationId.toLowerCase(),
    classId: classId.toLowerCase(), accountId: accountId.toLowerCase() } as const;
}

function approvalUnavailable(reason: ApprovalUnavailableReason, readiness?: BuildProblem | RuntimeProblem | "READY",
  serviceSource?: ApiKey["source"]) {
  console.warn(JSON.stringify({ event: "ulex_approval_unavailable", reason, readiness, service_source: serviceSource }));
  return new Response(JSON.stringify({ error: "Approval is unavailable." }), {
    status: 503, headers: { ...corsHeaders, "Content-Type": "application/json" },
  });
}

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

  const gate = approvalGate();
  if (gate instanceof Response) return gate;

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

  if (gate.mode === "smoke" && (registration_id.toLowerCase() !== gate.registrationId ||
      assigned_class_id?.toLowerCase() !== gate.classId)) return approvalUnavailable("SMOKE_TARGET_MISMATCH");

  // ── Resolve environment variables ─────────────────────────────────────────
  const runtime = approvalRuntime();
  if (typeof runtime === "string") return approvalUnavailable(runtime);
  const { supabaseUrl, service, user } = runtime;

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

  if (!callerToken || !legacyJwt.test(callerToken)) {
    return new Response(
      JSON.stringify({ error: "Unauthorized: missing authentication token" }),
      { status: 401, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  // Resolve caller identity using the user-scoped client
  const userClient = createClient(supabaseUrl, user.key, {
    auth: {
      autoRefreshToken: false,
      persistSession: false,
      detectSessionInUrl: false,
    },
    global: { headers: { Authorization: `Bearer ${callerToken}` } },
  });

  const { data: { user: callerUser }, error: userError } = await userClient.auth.getUser(callerToken);

  if (userError || !callerUser) {
    return new Response(
      JSON.stringify({ error: "Unauthorized: invalid or expired token" }),
      { status: 401, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  if (gate.mode === "smoke" && callerUser.id.toLowerCase() !== gate.adminId) return approvalUnavailable("SMOKE_ADMIN_MISMATCH");

  // Verify admin role and active status using service-role client
  const fetchService = serviceFetch(service);
  const serviceClient = createClient(supabaseUrl, service.key, {
    auth: { autoRefreshToken: false, persistSession: false },
    global: { fetch: fetchService },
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

  // SQL trusts the service role and rechecks the actor verified by this handler.
  try {
    if (body.payment_reviewed !== true) return new Response(JSON.stringify({ error: "Review the payment proof before approval." }), { status: 400, headers: { ...corsHeaders, "Content-Type": "application/json" } });
    let approvalAdmin: Parameters<typeof approveRegistration>[1] = serviceClient.auth.admin;
    if (gate.mode === "smoke") {
      const { data, error } = await serviceClient.auth.admin.getUserById(gate.accountId);
      const account = data?.user;
      if (error || !account || account.id.toLowerCase() !== gate.accountId) return approvalUnavailable("SMOKE_ACCOUNT_UNAVAILABLE");
      // Smoke may reconcile only the pre-created synthetic account. No invitation can be sent.
      approvalAdmin = {
        async listUsers() { return { data: { users: [account] }, error: null }; },
        async inviteUserByEmail() { throw new ApprovalError(409, "Synthetic account does not match registration."); },
      };
    }
    const approvalRpcClient = createClient(supabaseUrl, service.key, {
      auth: { autoRefreshToken: false, persistSession: false },
      global: { fetch: fetchService, headers: {
        "x-ulex-approval-admin": callerUser.id,
        "x-ulex-payment-reviewed": "true",
      } },
    });
    const result = await approveRegistration(approvalRpcClient, approvalAdmin,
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
