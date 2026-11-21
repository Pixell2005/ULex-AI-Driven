// Build-time UI setting. The FastAPI guard is configured independently.
export const panelistSavedOnly = import.meta.env.VITE_PANELIST_SAVED_ONLY_MODE === "true";
export const stagingEmailHold = import.meta.env.MODE === "staging-full"
  ? "Staging email and account setup require separate approval."
  : null;
export const stagingOnboardingHold = import.meta.env.MODE === "staging-full"
  && import.meta.env.VITE_STAGING_ONBOARDING_ENABLED !== "true" ? stagingEmailHold : null;
