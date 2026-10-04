// supabase/functions/approve-registration/index.ts
//
// Edge Function: approve-registration
// Purpose: Atomically approves a student registration by:
//   1. [AUTH] Verifying caller is an authenticated, active Admin
//   2. Validating the registration and target class
//   3. Creating a Supabase Auth user (invite flow — student sets own password via email)
//   4. Inserting a profiles row (role = "student")
//   5. Inserting a class_students row
//   6. Updating registrations to status = "Approved"
//
// Called by: Admin RegistrationDetail page (POST with JSON body)
// Security: Uses SUPABASE_SERVICE_ROLE_KEY from Edge Function secrets (never in frontend)

import { createClient } from "jsr:@supabase/supabase-js@2";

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
  let body: { registration_id?: string; assigned_class_id?: string };
  try {
    body = await req.json();
  } catch {
    return new Response(JSON.stringify({ error: "Invalid JSON body" }), {
      status: 400,
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  }

  const { registration_id, assigned_class_id } = body;

  if (!registration_id || !assigned_class_id) {
    return new Response(
      JSON.stringify({ error: "registration_id and assigned_class_id are required" }),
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

  // ── All privileged operations below use the service-role client ───────────
  const supabase = serviceClient;

  // ── Step 1: Fetch and validate the registration ───────────────────────────
  const { data: registration, error: regError } = await supabase
    .from("registrations")
    .select("id, name, email, nim, phone, status, payment_proof_url")
    .eq("id", registration_id)
    .single();

  if (regError || !registration) {
    return new Response(
      JSON.stringify({ error: "Registration not found" }),
      { status: 404, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  if (registration.status !== "Pending") {
    return new Response(
      JSON.stringify({
        error: `Registration is already ${registration.status}. Only Pending registrations can be approved.`,
      }),
      { status: 409, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  // ── Step 2: Validate the assigned class ───────────────────────────────────
  const { data: cls, error: clsError } = await supabase
    .from("classes")
    .select("id, name, status, capacity")
    .eq("id", assigned_class_id)
    .single();

  if (clsError || !cls) {
    return new Response(
      JSON.stringify({ error: "Assigned class not found" }),
      { status: 404, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  if (cls.status !== "Active") {
    return new Response(
      JSON.stringify({ error: "Cannot assign student to an inactive class" }),
      { status: 409, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  // ── Step 3: Check for an existing Auth user with this email ───────────────
  // Prevents duplicate account creation on retry.
  const { data: existingUsers, error: listError } = await supabase.auth.admin.listUsers();
  if (listError) {
    console.error("Failed to list users:", listError);
    return new Response(
      JSON.stringify({ error: "Failed to verify existing accounts" }),
      { status: 500, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }
  const alreadyExists = existingUsers.users.some(
    (u) => u.email?.toLowerCase() === registration.email.toLowerCase()
  );
  if (alreadyExists) {
    return new Response(
      JSON.stringify({
        error: "An account with this email already exists. The registration may have already been approved.",
      }),
      { status: 409, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  // ── Step 4: Create the Auth user via invite (student sets own password) ───
  const { data: inviteData, error: inviteError } = await supabase.auth.admin.inviteUserByEmail(
    registration.email,
    {
      data: {
        name: registration.name,
        role: "student",
      },
      redirectTo: `${Deno.env.get("SITE_URL") ?? supabaseUrl}/accept-invite`,
    }
  );

  if (inviteError || !inviteData?.user) {
    console.error("Auth invite error:", inviteError);
    return new Response(
      JSON.stringify({ error: "Failed to create student account. Please try again." }),
      { status: 500, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  const authUserId = inviteData.user.id;

  // ── Step 5: Insert the profiles row ──────────────────────────────────────
  const { error: profileError } = await supabase.from("profiles").insert({
    id: authUserId,
    name: registration.name,
    email: registration.email.toLowerCase(),
    role: "student",
    nim: registration.nim,
    phone: registration.phone ?? null,
    status: "Active",
  });

  if (profileError) {
    console.error("Profile insert error:", profileError);
    // Roll back: delete the newly created auth user
    await supabase.auth.admin.deleteUser(authUserId);
    return new Response(
      JSON.stringify({ error: "Failed to create student profile. Account creation rolled back." }),
      { status: 500, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  // ── Step 6: Insert the class_students row ─────────────────────────────────
  const { error: classStudentError } = await supabase.from("class_students").insert({
    class_id: assigned_class_id,
    student_id: authUserId,
  });

  if (classStudentError) {
    console.error("class_students insert error:", classStudentError);
    // Roll back: remove profile (auth user cascade will handle auth.users)
    await supabase.from("profiles").delete().eq("id", authUserId);
    await supabase.auth.admin.deleteUser(authUserId);
    return new Response(
      JSON.stringify({ error: "Failed to enroll student in class. Account creation rolled back." }),
      { status: 500, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  // ── Step 7: Update the registration to Approved ───────────────────────────
  const { error: updateError } = await supabase
    .from("registrations")
    .update({ status: "Approved", assigned_class_id })
    .eq("id", registration_id);

  if (updateError) {
    console.error("Registration update error:", updateError);
    // The auth user, profile, and class enrollment are already created.
    // Only the status update failed — do not roll back account creation.
    // Log and return a partial-success warning.
    return new Response(
      JSON.stringify({
        warning: "Student account created and enrolled, but registration status could not be updated. Please refresh.",
        auth_user_id: authUserId,
      }),
      { status: 207, headers: { ...corsHeaders, "Content-Type": "application/json" } }
    );
  }

  // ── Success ───────────────────────────────────────────────────────────────
  return new Response(
    JSON.stringify({
      success: true,
      message: `Student account created for ${registration.email}. An invitation email has been sent.`,
      auth_user_id: authUserId,
      class_name: cls.name,
    }),
    { status: 200, headers: { ...corsHeaders, "Content-Type": "application/json" } }
  );
});
