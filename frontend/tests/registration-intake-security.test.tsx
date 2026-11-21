// @vitest-environment node
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import ts from "typescript";
import { expect, it, vi } from "vitest";
import * as intake from "../../supabase/functions/_shared/registration-intake";
import * as submit from "../../supabase/functions/_shared/registration-submit";

const code = ts.transpileModule(
  readFileSync(new URL("../../supabase/functions/submit-registration/index.ts", import.meta.url), "utf8"),
  { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } },
).outputText;
const attempt = "11111111-1111-4111-8111-111111111111";
const validEnvironment = {
  REGISTRATION_INTAKE_ENABLED: "true",
  REGISTRATION_INTAKE_HMAC_KEY: "af".repeat(32),
  SUPABASE_URL: "https://fixture.invalid",
  SUPABASE_SERVICE_ROLE_KEY: "fixture-key",
};

function request(options: { email?: string; filename?: string; signal?: AbortSignal } = {}) {
  const form = new FormData();
  form.set("name", "Test Student");
  form.set("email", options.email ?? "student@example.invalid");
  form.set("nim", "S001");
  form.set("phone", "081234567890");
  form.set("payment_proof", new Blob([new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10, 1])], { type: "image/png" }),
    options.filename ?? "receipt.png");
  return new Request("https://fixture.invalid", {
    method: "POST", body: form, signal: options.signal, headers: { "X-Forwarded-For": "untrusted" },
  });
}

function worker(overrides: Partial<Record<keyof typeof validEnvironment, string | undefined>> = {}) {
  let handle!: (req: Request) => Promise<Response>;
  const env = { ...validEnvironment, ...overrides };
  const deadline = new AbortController();
  const bodyDeadline = new AbortController();
  const rpc = vi.fn(async (name: string, _args?: Record<string, string>) => ({
    data: name === "start_registration_intake" ? attempt : "allowed", error: null,
  }));
  const upload = vi.fn().mockResolvedValue({ error: null });
  const insert = vi.fn().mockResolvedValue({ error: null });
  const remove = vi.fn().mockResolvedValue({ error: null });
  const fetch = vi.fn().mockResolvedValue(new Response());
  const client = { rpc, storage: { from: () => ({ upload, remove }) }, from: () => ({ insert }) };
  const createClient = vi.fn((_url: string, _key: string, _options: { global: { fetch: typeof globalThis.fetch } }) => client);
  runInNewContext(code, {
    exports: {}, Response, fetch,
    AbortSignal: { any: AbortSignal.any, timeout: (ms: number) => (ms === 20_000 ? bodyDeadline : deadline).signal },
    require: (name: string) => name.startsWith("jsr:") ? { createClient } : name.includes("registration-intake") ? intake : submit,
    Deno: { env: { get: (name: keyof typeof env) => env[name] }, serve: (handler: typeof handle) => { handle = handler; } },
  });
  return { handle, createClient, rpc, upload, insert, remove, deadline, bodyDeadline, fetch };
}

it.each([undefined, "false", "TRUE"])("holds intake closed with flag %s", async flag => {
  const f = worker({ REGISTRATION_INTAKE_ENABLED: flag });
  expect((await f.handle(request())).status).toBe(503);
  expect(f.createClient).not.toHaveBeenCalled();
});

it.each([undefined, "invalid"])("fails closed without a valid server HMAC key (%s)", async secret => {
  const f = worker({ REGISTRATION_INTAKE_HMAC_KEY: secret });
  expect((await f.handle(request())).status).toBe(503);
  expect(f.createClient).not.toHaveBeenCalled();
});

it("keeps the preflight public without admitting a registration", async () => {
  const f = worker();
  const response = await f.handle(new Request("https://fixture.invalid", { method: "OPTIONS" }));
  expect(response.headers.get("Access-Control-Allow-Origin")).toBe("*");
  expect(response.status).toBe(200);
  expect(f.createClient).not.toHaveBeenCalled();
});

it.each([
  [null, null, 429],
  [null, { code: "PGRST202" }, 503],
  ["invalid-rpc-result", null, 503],
] as const)("rejects denied or malformed start responses before reading the body", async (data, error, status) => {
  const f = worker();
  f.rpc.mockResolvedValueOnce({ data, error } as never);
  const req = request();
  const response = await f.handle(req);
  expect(response.status).toBe(status);
  if (status === 429) expect(response.headers.get("Retry-After")).toBe("60");
  expect(req.bodyUsed).toBe(false);
  expect(f.rpc).toHaveBeenCalledExactlyOnceWith("start_registration_intake");
  expect(f.upload).not.toHaveBeenCalled();
});

it.each([
  ["limited", null, 429],
  ["replay", null, 409],
  ["unavailable", null, 503],
  ["allowed", { code: "PGRST202" }, 503],
] as const)("claims before Storage and fails closed on %s", async (data, error, status) => {
  const f = worker();
  f.rpc.mockResolvedValueOnce({ data: attempt, error: null }).mockResolvedValueOnce({ data, error } as never);
  const response = await f.handle(request());
  expect(response.status).toBe(status);
  expect(response.headers.get("Access-Control-Allow-Origin")).toBe("*");
  expect(f.upload).not.toHaveBeenCalled();
  expect(f.insert).not.toHaveBeenCalled();
});

it("uses the same payload fingerprint across workers and multipart encoding", async () => {
  const first = worker();
  const second = worker();
  const seen = new Set<string>();
  for (const [index, f] of [first, second].entries()) {
    f.rpc.mockImplementation(async (name, args) => {
      if (name === "start_registration_intake") return { data: attempt.replace(/.$/, String(index + 1)), error: null };
      expect(args).toEqual({
        p_attempt: expect.stringMatching(/^[0-9a-f-]{36}$/),
        p_payload: expect.stringMatching(/^[0-9a-f]{64}$/),
        p_email: expect.stringMatching(/^[0-9a-f]{64}$/),
        p_nim: expect.stringMatching(/^[0-9a-f]{64}$/),
      });
      const replay = seen.has(args!.p_payload);
      seen.add(args!.p_payload);
      return { data: replay ? "replay" : "allowed", error: null };
    });
  }
  const results = await Promise.all([
    first.handle(request()), second.handle(request({ email: " STUDENT@example.invalid ", filename: "renamed.png" })),
  ]);
  expect(results.map(result => result.status).sort()).toEqual([200, 409]);
  const accepted = results.find(result => result.ok)!;
  expect(await accepted.json()).toEqual({ success: true, status: "Pending" });
  expect(first.upload.mock.calls.length + second.upload.mock.calls.length).toBe(1);
  expect(first.insert.mock.calls.length + second.insert.mock.calls.length).toBe(1);
});

it("enforces the body deadline even if stream cancellation never resolves", async () => {
  const f = worker();
  const cancelled = vi.fn(() => new Promise<void>(() => {}));
  const stream = new ReadableStream({
    pull() { f.bodyDeadline.abort(); },
    cancel: cancelled,
  }, { highWaterMark: 0 });
  const req = new Request("https://fixture.invalid", {
    method: "POST", headers: { "content-type": "multipart/form-data; boundary=fixture" },
    body: stream, duplex: "half",
  } as RequestInit);
  expect((await f.handle(req)).status).toBe(408);
  expect(cancelled).toHaveBeenCalledOnce();
  expect(f.rpc).toHaveBeenCalledTimes(1);
  expect(f.upload).not.toHaveBeenCalled();
});

it("rejects a late claim or a disconnected caller before upload", async () => {
  const f = worker();
  const caller = new AbortController();
  f.rpc.mockResolvedValueOnce({ data: attempt, error: null }).mockImplementationOnce(async () => {
    caller.abort();
    return { data: "allowed", error: null };
  });
  expect((await f.handle(request({ signal: caller.signal }))).status).toBe(408);
  expect(f.upload).not.toHaveBeenCalled();
});

it("expires an in-flight upload and never starts the insert", async () => {
  const f = worker();
  f.upload.mockImplementation(() => {
    f.deadline.abort();
    return new Promise(() => {});
  });
  expect((await f.handle(request())).status).toBe(502);
  expect(f.insert).not.toHaveBeenCalled();
  expect(f.remove).not.toHaveBeenCalled();
  const wrappedFetch = f.createClient.mock.calls[0][2].global.fetch;
  await wrappedFetch("https://fixture.invalid");
  expect(f.fetch.mock.calls[0][1].signal.aborted).toBe(true);
});

it("preserves the uploaded proof when the insert deadline makes the outcome uncertain", async () => {
  const f = worker();
  f.insert.mockImplementation(() => {
    f.deadline.abort();
    return new Promise(() => {});
  });
  const response = await f.handle(request());
  expect(response.status).toBe(502);
  expect((await response.json()).error).toContain("unconfirmed");
  expect(f.remove).not.toHaveBeenCalled();
});
