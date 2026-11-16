import { afterEach, expect, it, vi } from "vitest";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetModules();
});

it.each([
  ["development", undefined, false, false],
  ["staging-full", undefined, true, true],
  ["staging-full", "false", true, true],
  ["staging-full", "TRUE", true, true],
  ["staging-full", "true", false, true],
] as const)("applies the onboarding hold in %s with opt-in %s", async (mode, flag, onboardingHeld, recoveryHeld) => {
  vi.stubEnv("MODE", mode);
  vi.stubEnv("VITE_STAGING_ONBOARDING_ENABLED", flag);
  const gates = await import("../src/lib/panelist-mode");
  expect(Boolean(gates.stagingOnboardingHold)).toBe(onboardingHeld);
  expect(Boolean(gates.stagingEmailHold)).toBe(recoveryHeld);
});
