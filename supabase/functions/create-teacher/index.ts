// supabase/functions/create-teacher/index.ts
//
// Edge Function: create-teacher
// Purpose: Admin-only endpoint to create a Teacher account:
//   1. [AUTH] Verifying caller is an authenticated, active Admin
//   2. Validates input
//   3. Checks for duplicate email in Auth and profiles
//   4. Creates a Supabase Auth user via invite (teacher sets own password via email)
//   5. Inserts a profiles row (role = "teacher")
//
// Called by: Admin Teacher management UI (POST with JSON body)
// Security: Uses SUPABASE_SERVICE_ROLE_KEY from Edge Function secrets (never in frontend)

import { createClient } from "jsr:@supabase/supabase-js@2";
import { findAuthUser } from "../_shared/auth-users.ts";
import { accountErrors, normalizePhone } from "../_shared/account-validation.ts";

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
  let body: { name?: string; email?: string; phone?: string };
  try {
    body = await req.json();
  } catch {
    return new Response(JSON.stringify({ error: "Invalid JSON body" }), {
      status: 400,
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  }

  if (!body || typeof body !== "object" || Array.isArray(body)) return new Response(JSON.stringify({ error: "Invalid account fields" }), { status: 400, headers: { ...corsHeaders, "Content-Type": "application/json" } });
  const fields = accountErrors(body);
  if (Object.keys(fields).length) return new Response(JSON.stringify({ error: "Check the highlighted fields.", field_errors: fields }), { status: 400, headers: { ...corsHeaders, "Content-Type": "application/json" } });
  const name = body.name!, email = body.email!, phone = body.phone;

  const normalizedEmail = email.trim().toLowerCase();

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

  // ── All privileged operations below use the service-role client ───────────
  const supabase = serviceClient;

  // ── Step 1: Check for duplicate in profiles table ─────────────────────────
  const { data: existingProfile, error: existingProfileError } = await supabase
    .from("profiles")
    .select("id, email")
    .ilike("email", normalizedEmail.replace(/[\\%_]/g, "\\$&"))
    .maybeSingle();

  if (existingProfileError) {
    return new Response(JSON.stringify({ error: "Failed to verify existing profiles" }), { status: 502, headers: { ...corsHeaders, "Content-Type": "application/json" } });
  }
  if (existingProfile) {
    return new Response(
      JSON.stringify({ error: "A profile with this email already exists.", field_errors: { email: "Email is already registered." } }),
      { status: 409, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  // ── Step 2: Check for duplicate in Auth users ─────────────────────────────
  let authEmailExists;
  try { authEmailExists = await findAuthUser(supabase.auth.admin, normalizedEmail); }
  catch {
    return new Response(JSON.stringify({ error: "Failed to verify existing accounts" }), {
      status: 502, headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  }
  if (authEmailExists) {
    return new Response(
      JSON.stringify({ error: "An account with this email already exists in authentication.", field_errors: { email: "Email is already registered." } }),
      { status: 409, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  // ── Step 3: Create the Auth user via invite (teacher sets own password) ────
  const { data: inviteData, error: inviteError } = await supabase.auth.admin.inviteUserByEmail(
    normalizedEmail,
    {
      data: {
        name: name.trim(),
        role: "teacher",
      },
      redirectTo: `${Deno.env.get("SITE_URL") ?? supabaseUrl}/accept-invite`,
    }
  );

  if (inviteError || !inviteData?.user) {
    console.error("Teacher invitation was not confirmed");
    return new Response(
      JSON.stringify({ error: "Failed to send teacher invitation. Please try again." }),
      { status: 500, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  const authUserId = inviteData.user.id;

  // ── Step 4: Insert the profiles row ──────────────────────────────────────
  const { error: profileError } = await supabase.from("profiles").insert({
    id: authUserId,
    name: name.trim(),
    email: normalizedEmail,
    role: "teacher",
    phone: phone?.trim() ? normalizePhone(phone) : null,
    status: "Active",
  });

  if (profileError) {
    console.error("Teacher profile creation was not confirmed");
    // Roll back: delete the newly created auth user
    let cleanupConfirmed = false;
    try {
      const { error: rollbackError } = await supabase.auth.admin.deleteUser(authUserId);
      cleanupConfirmed = !rollbackError;
    } catch { /* An ambiguous deletion is not a confirmed rollback. */ }
    if (!cleanupConfirmed) return new Response(JSON.stringify({ error: "Teacher provisioning incomplete; account cleanup could not be confirmed. Admin reconciliation required." }), { status: 502, headers: { ...corsHeaders, "Content-Type": "application/json" } });
    return new Response(
      JSON.stringify({ error: "Failed to create teacher profile. Auth account removal confirmed. The sent invitation email cannot be recalled." }),
      { status: 500, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  // ── Success ───────────────────────────────────────────────────────────────
  return new Response(
    JSON.stringify({
      success: true,
      message: `Teacher account created for ${normalizedEmail}. An invitation email has been sent.`,
      auth_user_id: authUserId,
    }),
    { status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" } }
  );
});
