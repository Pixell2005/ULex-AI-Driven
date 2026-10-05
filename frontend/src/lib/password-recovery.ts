import { supabase } from "./supabase";
// Only a recovery event marks this session; a normal signed-in session is insufficient.
// Store only the user ID, never recovery URLs, tokens or passwords.
const marker = "ulex-password-recovery-user";
export function recoveryUserId(): string | null {
  try { return sessionStorage.getItem(marker); } catch { return null; }
}
export function clearRecovery(): void {
  try { sessionStorage.removeItem(marker); } catch { /* fail closed */ }
}
supabase.auth.onAuthStateChange((event, session) => {
  if (event === "PASSWORD_RECOVERY" && session) {
    try { sessionStorage.setItem(marker, session.user.id); } catch { /* fail closed */ }
  } else if (event === "SIGNED_OUT") clearRecovery();
});
