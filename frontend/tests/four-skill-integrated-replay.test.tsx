import { readFileSync } from "node:fs";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

const state = vi.hoisted(() => ({
  profile: null as any,
  session: null as any,
  authEvent: null as null | ((event: string, session: unknown) => void),
  tables: {} as Record<string, any[]>,
  chapters: [] as any[],
  recording: null as Blob | null,
}));
vi.mock("../src/lib/supabase", () => ({
  supabase: {
    auth: {
      onAuthStateChange(callback: typeof state.authEvent) {
        state.authEvent = callback;
        queueMicrotask(() => callback?.("INITIAL_SESSION", null));
        return { data: { subscription: { unsubscribe() { state.authEvent = null; } } } };
      },
      getSession: async () => ({ data: { session: state.session }, error: null }),
      async signInWithPassword(input: { email: string; password: string }) {
        expect(input.email).toBe(state.profile.email);
        expect(input.password).toBe("synthetic-demo-only");
        state.session = { access_token: "synthetic-owner", user: { id: state.profile.id } };
        state.authEvent?.("SIGNED_IN", state.session);
        return { data: { session: state.session, user: state.session.user }, error: null };
      },
      async signOut() {
        state.session = null;
        state.authEvent?.("SIGNED_OUT", null);
      },
    },
    async rpc(name: string) {
      expect(name).toBe("list_class_chapters");
      return { data: state.chapters, error: null };
    },
    from(table: string) {
      expect(Object.keys(state.tables)).toContain(table);
      let rows = [...state.tables[table]];
      const result = () => ({ data: rows, error: null });
      const q = {
        select: () => q,
        eq: (column: string, value: unknown) => {
          rows = rows.filter(row => row[column] === value);
          return q;
        },
        in: (column: string, values: unknown[]) => {
          rows = rows.filter(row => values.includes(row[column]));
          return q;
        },
        not: (column: string, operator: string, value: unknown) => {
          expect(operator).toBe("is");
          rows = rows.filter(row => row[column] !== value);
          return q;
        },
        order: (column: string, options: { ascending?: boolean } = {}) => {
          rows.sort((a, b) => String(a[column]).localeCompare(String(b[column])) * (options.ascending === false ? -1 : 1));
          return q;
        },
        maybeSingle: async () => ({ data: rows[0] ?? null, error: null }),
        then: (resolve: (v: ReturnType<typeof result>) => unknown, reject: (reason: unknown) => unknown) =>
          Promise.resolve(result()).then(resolve, reject),
      };
      return q;
    },
  },
}));
vi.mock("../src/lib/speaking-recorder", () => ({
  useSpeakingRecorder: () => ({
    status: "ready", seconds: 5, blob: state.recording, url: "blob:recording",
    start: vi.fn(), stop: vi.fn(), reset: vi.fn(),
  }),
  recordingFilename: () => "recording.wav",
}));
vi.mock("recharts", () => {
  const Wrapper = ({ children }: { children?: React.ReactNode }) => <div>{children}</div>;
  const Empty = () => null;
  return { ResponsiveContainer: Wrapper, LineChart: Wrapper, Line: Empty, XAxis: Empty,
    YAxis: Empty, CartesianGrid: Empty, Tooltip: Empty };
});

import { AppProvider } from "../src/context/AppContext";
import { router as applicationRouter } from "../src/routes";
import { syntheticIntegrationFixture } from "./four-skill-synthetic-fixture";

type Skill = "reading" | "listening" | "writing" | "speaking";
type Run = {
  level: string;
  skill: Skill;
  download: { url: string; expires_in: number };
  exercise: { session_id: string; questions?: { options: string[] }[] };
  submission: { answers?: Record<string, number>; answer?: string; transcription_receipt?: string };
  evaluation: { score: number };
  saved: Record<string, unknown>;
  session: { id: string; score: number; skill: Skill; cefr_level_at_session: string };
  audio?: string;
  stt?: { receipt: string; transcript: string };
};
type Fixture = {
  owner: string;
  class: string;
  material: { id: string; title: string };
  chapters: { id: string; title: string }[];
  history: { id: string; score: number; cefr_level_at_session: string }[];
  rows: Run[];
};
const fixturePath = process.env.ULEX_INTEGRATION_FIXTURE;
const fixture: Fixture = fixturePath ? JSON.parse(readFileSync(fixturePath, "utf8")) : syntheticIntegrationFixture;
let host: HTMLDivElement;
let root: Root;
let router: ReturnType<typeof createMemoryRouter> | undefined;

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  sessionStorage.clear();
  state.session = null;
  state.recording = new Blob(["synthetic WAV"], { type: "audio/wav" });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  vi.stubGlobal("fetch", vi.fn(() => { throw new Error("LIVE_NETWORK_FORBIDDEN"); }));
  vi.stubGlobal("scrollTo", vi.fn());
  vi.stubGlobal("matchMedia", vi.fn(() => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() })));
  vi.stubGlobal("open", vi.fn());
  URL.createObjectURL = vi.fn(() => "blob:fixture");
  URL.revokeObjectURL = vi.fn();
});
afterEach(async () => {
  await act(async () => root.unmount());
  router?.dispose();
  router = undefined;
  host.remove();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

async function settle(action: () => void | Promise<unknown> = () => {}) {
  await act(async () => { await action(); await new Promise(resolve => setTimeout(resolve, 8)); });
}
function control(text: string) {
  const items = [...host.querySelectorAll<HTMLElement>("button, a")];
  const match = items.find(item => item.textContent?.trim() === text);
  if (!match) throw new Error("Missing UI control " + text + "\n" + host.textContent?.slice(0, 1200));
  return match;
}
async function click(text: string) {
  await settle(() => control(text).click());
}
function fill(input: HTMLInputElement | HTMLTextAreaElement, value: string) {
  Object.getOwnPropertyDescriptor(Object.getPrototypeOf(input), "value")!.set!.call(input, value);
  input.dispatchEvent(new Event("input", { bubbles: true }));
  input.dispatchEvent(new Event("change", { bubbles: true }));
}
const json = (value: unknown) => new Response(JSON.stringify(value), { headers: { "Content-Type": "application/json" } });
const label = (skill: Skill) => skill[0].toUpperCase() + skill.slice(1);

it("has a complete synthetic integration fixture", () => {
  expect(new Set(fixture.rows.map(row => row.skill + row.level)).size).toBe(24);
  expect(fixture.history).toHaveLength(26);
});

for (const run of fixture.rows) {
  const source = fixturePath ? "PostgreSQL export" : "deterministic fixture";
  it(run.level + " " + run.skill + " login to saved Progress using " + source, async () => {
    const data = fixture;
    const index = data.rows.indexOf(run);
    const completed = new Set(data.rows.slice(0, index).map(row => row.session.id));
    const active = data.history.filter(row => completed.has(row.id));
    const sid = run.session.id;
    const skill = label(run.skill);
    state.profile = { id: data.owner, role: "student", status: "Active", cefr_level: run.level,
      name: "Offline Student", email: "fixture@offline.invalid", avatar_url: null };
    state.chapters = data.chapters;
    state.tables = { profiles: [state.profile], class_students: [{ student_id: data.owner, class_id: data.class }],
      materials: [data.material], practice_sessions: active };
    const paths: string[] = [];
    let speakingAction: string | undefined;
    const play = vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue();
    vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit) => {
      const path = new URL(url).pathname;
      paths.push(path);
      expect(new Headers(init.headers).get("Authorization")).toBe("Bearer synthetic-owner");
      if (path === "/api/materials/" + data.material.id + "/download-url") return json(run.download);
      if (path === "/api/ai/speaking/start-new/" + data.material.id && run.skill === "speaking") {
        const body = JSON.parse(init.body as string);
        expect(body.fresh).toBe(true);
        speakingAction = body.action_id;
        return json({ success: true, action_id: speakingAction });
      }
      if (path === "/api/ai/exercise") {
        const body = JSON.parse(init.body as string);
        expect(body).toMatchObject({ skill: run.skill, material_id: data.material.id, level: run.level });
        if (speakingAction) expect(body.action_id).toBe(speakingAction);
        return json(run.exercise);
      }
      if (path === "/api/ai/tts/session/" + sid && run.audio) {
        return new Response(Uint8Array.from(Buffer.from(run.audio, "base64")), { headers: { "Content-Type": "audio/mpeg" } });
      }
      if (path === "/api/ai/transcribe" && run.stt) {
        const body = init.body as FormData;
        expect(body.get("session_id")).toBe(sid);
        expect(body.get("audio")).toBeInstanceOf(Blob);
        return json(run.stt);
      }
      if (path === "/api/ai/evaluate") {
        const body = JSON.parse(init.body as string);
        expect(body.session_id).toBe(sid);
        if (run.submission.answers) expect(body.answers).toEqual(run.submission.answers);
        if (run.submission.answer) expect(body.answer).toBe(run.submission.answer);
        if (run.stt) expect(body.transcription_receipt).toBe(run.stt.receipt);
        expect(body).not.toHaveProperty("score");
        state.tables.practice_sessions = [run.session, ...active];
        return json(run.evaluation);
      }
      if (path === "/api/ai/review/" + sid) {
        expect(paths).toContain("/api/ai/evaluate");
        return json(run.saved);
      }
      throw new Error("Unexpected offline endpoint " + path);
    }));
    router = createMemoryRouter(applicationRouter.routes, { initialEntries: ["/login"] });
    await settle(() => root.render(<AppProvider><RouterProvider router={router!} /></AppProvider>));
    await settle(() => {
      fill(host.querySelector('input[type="email"]')!, state.profile.email);
      fill(host.querySelector('input[type="password"]')!, "synthetic-demo-only");
    });
    await click("Sign in");
    await settle();
    expect(router.state.location.pathname).toBe("/student");
    expect(host.textContent).toContain(run.level);
    await click("All Chapters");
    const chapter = data.chapters[0];
    const chapterButton = [...host.querySelectorAll("button")].find(b => b.textContent?.includes(chapter.title));
    expect(chapterButton).toBeDefined();
    await settle(() => chapterButton!.click());
    const materialButton = [...host.querySelectorAll("button")].find(b => b.textContent?.includes(data.material.title));
    expect(materialButton).toBeDefined();
    await settle(() => materialButton!.click());
    await click("View full document");
    expect(window.open).toHaveBeenCalledWith(run.download.url, "_blank", "noopener,noreferrer");
    const skillButton = [...host.querySelectorAll("button")].find(b => b.textContent?.startsWith(skill));
    expect(skillButton).toBeDefined();
    await settle(() => skillButton!.click());
    await click("Generate " + skill + " Practice");
    await click("Start Practice");
    if (run.skill === "listening") {
      const audio = host.querySelector("audio");
      expect(audio?.getAttribute("src")).toBe("blob:fixture");
      const playButton = host.querySelector<HTMLButtonElement>('button[aria-label="Play"]');
      expect(playButton).not.toBeNull();
      await settle(() => playButton!.click());
      expect(play).toHaveBeenCalledTimes(1);
    }
    if (run.submission.answers) {
      const questions = run.exercise.questions!;
      for (let i = 0; i < questions.length; i++) {
        const choice = questions[i].options[run.submission.answers[i]];
        const button = [...host.querySelectorAll("button")].find(b => b.textContent?.includes(choice));
        expect(button).toBeDefined();
        await settle(() => button!.click());
        if (i < questions.length - 1) await click("Next");
      }
      await click("Submit Practice");
    } else {
      if (run.skill === "writing") {
        await settle(() => fill(host.querySelector("textarea")!, run.submission.answer!));
      } else {
        await click("Transcribe Recording");
        expect(host.textContent).toContain(run.stt?.transcript);
      }
      await click("Submit Answer");
    }
    expect(router.state.location.pathname).toBe("/student/result");
    expect(host.textContent).toContain(run.session.score + "%");
    await settle(() => router!.navigate("/student/history"));
    const row = [...host.querySelectorAll("tbody tr")].find(tr => {
      const cells = [...tr.querySelectorAll("td")].map(cell => cell.textContent?.trim());
      return cells[2] === skill && cells[3] === run.level && cells[4] === run.session.score + "%";
    });
    expect(row).toBeDefined();
    await settle(() => row!.dispatchEvent(new MouseEvent("click", { bubbles: true })));
    expect(router.state.location.pathname).toBe("/student/history/" + sid);
    expect(host.textContent).toContain(run.session.score + "%");
    await settle(() => router!.navigate("/student/progress"));
    const scores = state.tables.practice_sessions.filter(r => r.cefr_level_at_session === run.level).map(r => r.score);
    expect(host.textContent).toContain(Math.round(scores.reduce((a, b) => a + b, 0) / scores.length) + "%");
    expect(paths.filter(path => path === "/api/ai/exercise")).toHaveLength(1);
    expect(paths.filter(path => path === "/api/ai/evaluate")).toHaveLength(1);
  });
}
