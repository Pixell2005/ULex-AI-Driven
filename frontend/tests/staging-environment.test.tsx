// @vitest-environment node
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { resolveConfig } from "vite";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { localStagingConfig } from "../vite.staging";

const LEGACY_URL = "https://legacy-project.invalid";
const STAGING_ENV = {
  VITE_SUPABASE_URL: "https://ykliudmkzuisbuesopel.supabase.co",
  VITE_SUPABASE_PUBLISHABLE_KEY: "sb_publishable_synthetic",
  VITE_BACKEND_URL: "http://127.0.0.1:8100",
  VITE_PANELIST_SAVED_ONLY_MODE: "true",
};

describe("isolated local Vite staging profile", () => {
  let root: string;
  let stagingDir: string;

  function stage(values: Record<string, string> = STAGING_ENV, mode = "staging") {
    writeFileSync(path.join(stagingDir, `.env.${mode}.local`),
      Object.entries(values).map(([name, value]) => `${name}=${value}`).join("\n"));
  }

  beforeEach(() => {
    for (const name of Object.keys(process.env)) {
      if (name.toUpperCase().startsWith("VITE_")) vi.stubEnv(name, undefined);
    }
    root = mkdtempSync(path.join(tmpdir(), "ulex-vite-stage-"));
    stagingDir = path.join(root, ".staging-env");
    mkdirSync(stagingDir);
    writeFileSync(path.join(root, ".env"), `VITE_SUPABASE_URL=${LEGACY_URL}\nVITE_LEGACY_ONLY=private-fixture`);
  });

  afterEach(() => {
    if (root && path.dirname(path.resolve(root)) === path.resolve(tmpdir())
      && path.basename(root).startsWith("ulex-vite-stage-")) {
      rmSync(root, { recursive: true, force: true });
    }
    vi.unstubAllEnvs();
  });

  it("isolates actual Vite resolution from the root dotenv and pins dev, preview and build", async () => {
    stage();
    const config = await resolveConfig({ root, configFile: false, mode: "staging", ...localStagingConfig(root) }, "serve");
    expect(Object.fromEntries(Object.entries(config.env).filter(([name]) => name.startsWith("VITE_")))).toEqual(STAGING_ENV);
    for (const server of [config.server, config.preview]) {
      expect(server).toMatchObject({ host: "127.0.0.1", port: 8543, strictPort: true });
    }
    expect(path.resolve(root, config.build.outDir)).toBe(path.join(root, "dist-staging"));
  });

  it("blocks missing staging config and any fallback file in the isolated env directory", () => {
    expect(() => localStagingConfig(root)).toThrow(/Could not read.*\.env\.staging\.local/);
    stage();
    writeFileSync(path.join(stagingDir, ".env"), `VITE_SUPABASE_URL=${LEGACY_URL}`);
    expect(() => localStagingConfig(root)).toThrow(/only loads/);
  });

  it("isolates Full Staging from Saved-Only, with its own ports and build output", async () => {
    stage();
    expect(() => localStagingConfig(root, "staging-full")).toThrow(/\.env\.staging-full\.local/);
    stage(STAGING_ENV, "staging-full");
    expect(() => localStagingConfig(root, "staging-full")).toThrow(/Full Staging/);
    const full = { ...STAGING_ENV, VITE_BACKEND_URL: "http://127.0.0.1:8101", VITE_PANELIST_SAVED_ONLY_MODE: "false" };
    stage(full, "staging-full");
    const config = await resolveConfig({ root, configFile: false, mode: "staging-full",
      ...localStagingConfig(root, "staging-full") }, "serve");
    expect(Object.fromEntries(Object.entries(config.env).filter(([name]) => name.startsWith("VITE_")))).toEqual(full);
    expect(config.server).toMatchObject({ host: "127.0.0.1", port: 8544, strictPort: true });
    expect(config.preview).toMatchObject({ host: "127.0.0.1", port: 8544, strictPort: true });
    expect(path.resolve(root, config.build.outDir)).toBe(path.join(root, "dist-staging-full"));
    expect(localStagingConfig(root).server?.port).toBe(8543);
  });

  it("pins the mock browser to its own loopback Supabase, backend and frontend", async () => {
    const mode = "local-mock-ai";
    stage(STAGING_ENV, mode);
    expect(() => localStagingConfig(root, mode)).toThrow(/loopback Supabase URL/);
    const offline = { ...STAGING_ENV, VITE_SUPABASE_URL: "http://127.0.0.1:54321",
      VITE_BACKEND_URL: "http://127.0.0.1:8102", VITE_PANELIST_SAVED_ONLY_MODE: "false" };
    stage({ ...offline, VITE_STAGING_ONBOARDING_ENABLED: "true" }, mode);
    expect(() => localStagingConfig(root, mode)).toThrow(/only accepts/);
    stage(offline, mode);
    const config = await resolveConfig({ root, configFile: false, mode, ...localStagingConfig(root, mode) }, "serve");
    expect(Object.fromEntries(Object.entries(config.env).filter(([name]) => name.startsWith("VITE_")))).toEqual(offline);
    expect(config.server).toMatchObject({ host: "127.0.0.1", port: 8545, strictPort: true });
    expect(config.preview).toMatchObject({ host: "127.0.0.1", port: 8545, strictPort: true });
    expect(path.resolve(root, config.build.outDir)).toBe(path.join(root, "dist-local-mock-ai"));
  });

  it("accepts onboarding opt-in only in the isolated Full Staging file", async () => {
    const optIn = { VITE_STAGING_ONBOARDING_ENABLED: "true" };
    stage({ ...STAGING_ENV, ...optIn });
    expect(() => localStagingConfig(root)).toThrow(/only accepts/);
    const full = { ...STAGING_ENV, VITE_BACKEND_URL: "http://127.0.0.1:8101", VITE_PANELIST_SAVED_ONLY_MODE: "false" };
    stage({ ...full, VITE_STAGING_ONBOARDING_ENABLED: "TRUE" }, "staging-full");
    expect(() => localStagingConfig(root, "staging-full")).toThrow(/explicitly set/);
    stage({ ...full, ...optIn }, "staging-full");
    const config = await resolveConfig({ root, configFile: false, mode: "staging-full",
      ...localStagingConfig(root, "staging-full") }, "serve");
    expect(config.env.VITE_STAGING_ONBOARDING_ENABLED).toBe("true");
    vi.stubEnv("VITE_STAGING_ONBOARDING_ENABLED", "true");
    expect(() => localStagingConfig(root, "staging-full")).toThrow(/Clear inherited/);
  });

  it.each([
    ["VITE_SUPABASE_URL", LEGACY_URL, /pinned staging project/],
    ["VITE_SUPABASE_URL", STAGING_ENV.VITE_SUPABASE_URL + ".invalid", /pinned staging project/],
    ["VITE_SUPABASE_PUBLISHABLE_KEY", "", /sb_publishable_/],
    ["VITE_SUPABASE_PUBLISHABLE_KEY", "sb_secret_synthetic", /sb_publishable_/],
    ["VITE_SUPABASE_SERVICE_ROLE_KEY", "sb_secret_synthetic", /only accepts/],
    ["VITE_BACKEND_URL", "http://localhost:8000", /loopback backend/],
    ["VITE_PANELIST_SAVED_ONLY_MODE", "false", /Saved-Only mode/],
  ] as const)("rejects incorrect %s", (name, value, error) => {
    stage({ ...STAGING_ENV, [name]: value });
    expect(() => localStagingConfig(root)).toThrow(error);
  });

  it.each(["VITE_SUPABASE_URL", "VITE_SUPABASE_SERVICE_ROLE_KEY"])("blocks inherited %s before Vite loads it", name => {
    stage();
    vi.stubEnv(name, "synthetic_do_not_echo");
    expect(() => localStagingConfig(root)).toThrow("Clear inherited VITE_* variables before starting ULex staging.");
  });

  it("rejects a CLI-style bind override", async () => {
    stage();
    const config = localStagingConfig(root);
    await expect(resolveConfig({ root, configFile: false, mode: "staging", ...config,
      server: { ...config.server, host: "0.0.0.0" } }, "serve")).rejects.toThrow(/loopback-only frontend/);
  });
});
