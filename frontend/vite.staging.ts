import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { parseEnv } from "node:util";
import type { UserConfig } from "vite";

const STAGING_URL = "https://ykliudmkzuisbuesopel.supabase.co";
const PUBLIC_VARIABLES = new Set([
  "VITE_SUPABASE_URL", "VITE_SUPABASE_PUBLISHABLE_KEY", "VITE_BACKEND_URL", "VITE_PANELIST_SAVED_ONLY_MODE",
]);
const ONBOARDING = "VITE_STAGING_ONBOARDING_ENABLED";

export function localStagingConfig(root: string, mode: "staging" | "staging-full" | "local-mock-ai" = "staging"): UserConfig {
  if (Object.keys(process.env).some(name => name.toUpperCase().startsWith("VITE_"))) {
    throw new Error("Clear inherited VITE_* variables before starting ULex staging.");
  }
  const mockAi = mode === "local-mock-ai";
  const full = mode === "staging-full" || mockAi;
  const server = { host: "127.0.0.1", port: mockAi ? 8545 : full ? 8544 : 8543, strictPort: true };
  const backendUrl = `http://127.0.0.1:${mockAi ? 8102 : full ? 8101 : 8100}`;
  const filename = `.env.${mode}.local`;
  const envDir = path.join(root, ".staging-env");
  if ([".env", ".env.local", `.env.${mode}`].some(name => existsSync(path.join(envDir, name)))) {
    throw new Error(`ULex staging only loads frontend/.staging-env/${filename} for the selected mode.`);
  }
  let values: ReturnType<typeof parseEnv>;
  try {
    values = parseEnv(readFileSync(path.join(envDir, filename), "utf8"));
  } catch {
    throw new Error(`Could not read frontend/.staging-env/${filename} for ULex staging.`);
  }
  const allowed = new Set(PUBLIC_VARIABLES);
  if (mode === "staging-full") allowed.add(ONBOARDING);
  if (Object.keys(values).some(name => !allowed.has(name))) {
    throw new Error("Frontend staging config only accepts the documented VITE_* variables for this mode.");
  }
  if (ONBOARDING in values && !["false", "true"].includes(values[ONBOARDING] ?? "")) {
    throw new Error("Full Staging onboarding must be explicitly set to true or false.");
  }
  if (values.VITE_SUPABASE_URL !== (mockAi ? "http://127.0.0.1:54321" : STAGING_URL)) {
    throw new Error(mockAi ? "Offline AI requires the pinned loopback Supabase URL." :
      "Frontend staging VITE_SUPABASE_URL must match the pinned staging project.");
  }
  const key = values.VITE_SUPABASE_PUBLISHABLE_KEY ?? "";
  const localLegacyKey = mockAi && /^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/.test(key);
  if (!/^sb_publishable_[A-Za-z0-9_-]+$/.test(key) && !localLegacyKey) {
    throw new Error(`Supply a staging sb_publishable_ key in frontend/.staging-env/${filename}.`);
  }
  if (values.VITE_BACKEND_URL !== backendUrl || values.VITE_PANELIST_SAVED_ONLY_MODE !== String(!full)) {
    const profile = mockAi ? "Offline AI" : full ? "Full Staging" : "Saved-Only";
    throw new Error(`Frontend staging requires the loopback backend at ${backendUrl} and ${profile} mode.`);
  }
  const outDir = path.join(root, `dist-${mode}`);
  return {
    base: "/",
    envDir,
    envPrefix: "VITE_",
    server,
    preview: server,
    build: { outDir },
    plugins: [{
      name: "ulex-local-staging",
      configResolved(config) {
        const clientEnv = Object.entries(config.env).filter(([name]) => name.startsWith("VITE_"));
        if (config.mode !== mode || config.envPrefix !== "VITE_"
          || config.envDir === false || path.resolve(config.envDir) !== path.resolve(envDir)
          || clientEnv.length !== Object.keys(values).length
          || clientEnv.some(([name, value]) => !allowed.has(name) || values[name] !== value)) {
          throw new Error("Resolved Vite environment differs from the isolated ULex staging profile.");
        }
        if ([config.server, config.preview].some(options =>
          options.host !== server.host || options.port !== server.port || options.strictPort !== true)
          || path.resolve(config.root, config.build.outDir) !== path.resolve(outDir)) {
          throw new Error(`ULex staging requires a loopback-only frontend on port ${server.port} and a separate build directory.`);
        }
      },
    }],
  };
}
