import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { webcrypto } from "node:crypto";
import { writeFileSync } from "node:fs";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import SpeakingSavedResult from "../src/components/SpeakingSavedResult";
import { verifiedSpeakingCorrections, speakingSegments, type SpeakingCorrections } from "../src/lib/speaking-corrections";
import { writingDigest } from "../src/lib/writing-corrections";
import { speakingSavedData } from "../src/lib/speaking-review";
import { finalizeSpeakingFixture, speakingCorrectionFixture, speakingOwner } from "./speaking-corrections-fixture";
import type { EvaluateResponse } from "../src/lib/backend";

let root: Root, host: HTMLDivElement;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true }); vi.stubGlobal("crypto", webcrypto);
  vi.stubGlobal("fetch", vi.fn(() => { throw new Error("LIVE_NETWORK_FORBIDDEN"); }));
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); vi.unstubAllGlobals(); });
async function render(data: EvaluateResponse, ownerId = speakingOwner) {
  await act(async () => root.render(<SpeakingSavedResult data={data} ownerId={ownerId} onNavigate={() => {}} />));
  await act(async () => { await new Promise(r => setTimeout(r, 35)); });
}
const visible = () => [...host.querySelectorAll<HTMLElement>("[data-speaking-detail]")].filter(el => !el.hidden);
const original = () => host.querySelector('[aria-label="Original Speaking transcript"]')!;

for (const count of [0, 1, 5, 10, 20]) it(`renders ${count} exact findings with five-first disclosure and unchanged transcript`, async () => {
  const data = await speakingCorrectionFixture(count);
  expect(await verifiedSpeakingCorrections(data, speakingOwner)).not.toBeNull(); await render(data);
  expect(original().textContent).toBe(data.speaking_context!.transcript);
  expect(original().querySelectorAll("[data-speaking-highlight]")).toHaveLength(count);
  expect(visible()).toHaveLength(Math.min(count, 5));
  if (count > 5) {
    const toggle = [...host.querySelectorAll("button")].find(b => b.textContent?.startsWith("Show All"))!;
    const side = data.speaking_corrections as SpeakingCorrections;
    expect(visible()[0].id).toContain(side.items[count - 1].id); // HIGH priority wins.
    await act(async () => toggle.click()); expect(visible()).toHaveLength(count);
    await act(async () => toggle.click()); expect(visible()).toHaveLength(5);
  }
  expect(host.textContent).toContain("55%"); expect(host.querySelectorAll("details")).toHaveLength(4);
  expect(fetch).not.toHaveBeenCalled(); expect(host.querySelector("audio")).toBeNull();
});

it("uses all categories, partial context and honest AI/STT wording without a new layout", async () => {
  const data = await speakingCorrectionFixture(10, true), side = data.speaking_corrections as SpeakingCorrections;
  side.coverage.status = "PARTIAL"; side.coverage.limitation = "INSUFFICIENT_CONTEXT";
  await render(data);
  for (const label of ["Grammar", "Vocabulary", "Mixed Language"]) expect(host.textContent).toContain(label);
  expect(host.textContent).toContain("some wording or context is uncertain"); expect(host.textContent).toContain("not reviewed by a person");
  expect(host.textContent).not.toContain("human-verified"); expect(host.textContent).not.toContain("INDEPENDENT_VERIFIER_ACCEPTED");
  expect([...host.querySelectorAll("h2")].map(el => el.textContent)).toEqual(["Overall Score", "Speaking Context", "Speaking Task", "Your Transcript", "Criteria", "Saved Feedback", "Strengths", "Areas to Improve", "Next learning goal", "Criterion Review", "Improved Example"]);
  expect([...host.firstElementChild!.children].map(el => el.tagName)).toEqual(["HEADER", ...Array(10).fill("SECTION"), "NAV"]);
  expect(host.textContent).toContain("Practice Time: 1:37");
});

it("uses Unicode CP, combining marks, CRLF and repeated locations exactly", async () => {
  const data = await speakingCorrectionFixture(5), side = data.speaking_corrections as SpeakingCorrections;
  const text = data.speaking_context!.transcript!;
  expect(text.slice(side.items[1].start, side.items[1].end)).not.toBe(side.items[1].original);
  expect(Array.from(text).slice(side.items[1].start, side.items[1].end).join("")).toBe(side.items[1].original);
  expect(new Set(side.items.map(r => r.id)).size).toBe(5);
  const segments = speakingSegments(text, side.items);
  expect(segments.map(s => s.text).join("")).toBe(text); await render(data);
  expect(original().textContent).toBe(text); expect(original().textContent).toContain("Cafe\u0301 —\r\n");
});

it("groups multiple categories and overlaps in non-nested interactive segments", async () => {
  const data = await speakingCorrectionFixture(1), side = data.speaking_corrections as SpeakingCorrections, first = side.items[0];
  side.items.push({ ...first, category: "VOCABULARY", criterion: "vocabulary", kind: "IMPROVEMENT", suggestion: "She attends", explanation: "Optional alternate wording." });
  side.items.push({ ...first, start: first.start + 4, original: "go", suggestion: "goes", explanation: "Match the verb to the subject." });
  await finalizeSpeakingFixture(data); expect(await verifiedSpeakingCorrections(data, speakingOwner)).not.toBeNull(); await render(data);
  expect(host.querySelector("button button")).toBeNull(); expect(visible()).toHaveLength(3);
  const grouped = [...host.querySelectorAll<HTMLButtonElement>("[data-speaking-highlight]")].find(el => el.dataset.issues!.split(" ").length === 3)!;
  expect(grouped).toBeTruthy(); await act(async () => grouped.click());
  expect(visible().filter(el => el.className.includes("border-brand-500"))).toHaveLength(3);
  expect(visible().includes(document.activeElement as HTMLElement)).toBe(true);
  expect(original().textContent).toBe(data.speaking_context!.transcript);
});

it("opens a hidden detail, restores highlight focus and handles Escape", async () => {
  const data = await speakingCorrectionFixture(20), side = data.speaking_corrections as SpeakingCorrections; await render(data);
  const highlight = host.querySelector<HTMLButtonElement>(`[data-issues="${side.items[9].id}"]`)!;
  expect(highlight.type).toBe("button"); highlight.focus(); await act(async () => highlight.click());
  const detail = host.querySelector<HTMLElement>('[aria-label="Grammar detail 10"]')!;
  expect(detail.hidden).toBe(false); expect(document.activeElement).toBe(detail); expect(visible()).toHaveLength(20);
  await act(async () => detail.querySelector("button")!.click()); expect(document.activeElement).toBe(highlight);
  await act(async () => highlight.click());
  await act(async () => detail.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })));
  expect(document.activeElement).toBe(highlight); expect(highlight.getAttribute("aria-pressed")).toBe("false");
});

it("renders transcript and AI markup as inert text", async () => {
  const data = await speakingCorrectionFixture(1), side = data.speaking_corrections as SpeakingCorrections;
  data.speaking_context!.transcript += '<script>alert("no")</script>';
  side.items[0].suggestion = '<img src=x onerror="alert(1)">'; await finalizeSpeakingFixture(data); await render(data);
  expect(original().textContent).toBe(data.speaking_context!.transcript);
  expect(host.textContent).toContain('<img src=x'); expect(host.querySelector("img,script")).toBeNull(); expect(fetch).not.toHaveBeenCalled();
});

it("rejects tampered or foreign sidecars and leaves score/transcript/legacy review intact", async () => {
  const mutations: ((d: EvaluateResponse, s: SpeakingCorrections) => void)[] = [
    (_d, s) => { s.binding.owner_id = "99999999-9999-4999-8999-999999999999"; },
    (_d, s) => { s.binding.session_id = "99999999-9999-4999-8999-999999999999"; },
    (_d, s) => { s.binding.level = "C2"; },
    (_d, s) => { s.binding.receipt = "not-a-receipt"; },
    (_d, s) => { s.binding.action_id = "foreign"; },
    (_d, s) => { s.binding.material_id = "foreign"; },
    (_d, s) => { s.binding.snapshot_sha256 = "wrong"; },
    (_d, s) => { s.binding.transcript_sha256 = "0".repeat(64); },
    (_d, s) => { s.binding.review_sha256 = "0".repeat(64); },
    (_d, s) => { s.items[0].original = "Invented"; },
    (_d, s) => { s.items[0].start++; },
    (_d, s) => { s.items[0].suggestion = "A different suggestion."; },
    (_d, s) => { s.items[0].id = "sc_" + "0".repeat(32); },
    (_d, s) => { (s as any).semantic_status = "HUMAN_VERIFIED"; },
    (_d, s) => { (s as any).confidence = 1; },
    (_d, s) => { s.verifier_checks.pop(); },
    (_d, s) => { s.coverage.returned_count = 20; },
    (_d, s) => { s.strength_evidence = []; },
    (_d, s) => { s.legacy_projection.total_findings++; },
    (d) => { d.review!.criteria_reviews![0].explanation = "A changed review."; },
  ];
  for (const mutate of mutations) {
    const data = await speakingCorrectionFixture(1); mutate(data, data.speaking_corrections as SpeakingCorrections);
    expect(await verifiedSpeakingCorrections(data, speakingOwner)).toBeNull(); await render(data);
    expect(host.querySelector("[data-speaking-highlight]")).toBeNull(); expect(host.querySelector("[data-speaking-detail]")).toBeNull();
    expect(original().textContent).toBe(data.speaking_context!.transcript); expect(host.textContent).toContain("55%");
    expect(host.textContent).toContain("could not yet be confirmed");
  }
});

it("falls back for split graphemes and missing cryptographic support", async () => {
  const data = await speakingCorrectionFixture(1), side = data.speaking_corrections as SpeakingCorrections;
  const start = Array.from(data.speaking_context!.transcript!.slice(0, data.speaking_context!.transcript!.indexOf("e\u0301"))).length;
  side.items[0] = { ...side.items[0], start, end: start + 1, original: "e", suggestion: "é" }; await finalizeSpeakingFixture(data);
  expect(await verifiedSpeakingCorrections(data, speakingOwner)).toBeNull(); await render(data); expect(host.querySelector("[data-speaking-highlight]")).toBeNull();
  const valid = await speakingCorrectionFixture(0);
  vi.stubGlobal("crypto", {}); expect(await verifiedSpeakingCorrections(valid, speakingOwner)).toBeNull();
});

it("does not keep verified highlights after owner or mutable transcript changes", async () => {
  const data = await speakingCorrectionFixture(1); await render(data); expect(host.querySelector("[data-speaking-highlight]")).not.toBeNull();
  await render(data, "99999999-9999-4999-8999-999999999999"); expect(host.querySelector("[data-speaking-highlight]")).toBeNull();
  await render(data); data.speaking_context!.transcript = "A changed transcript."; await render(data);
  expect(original().textContent).toBe("A changed transcript."); expect(host.querySelector("[data-speaking-highlight]")).toBeNull();
});

it("preserves legacy History and malformed notice safely without false certification", async () => {
  const data = await speakingCorrectionFixture(0); delete data.speaking_corrections; await render(data);
  expect(original().textContent).toBe(data.speaking_context!.transcript); expect(host.textContent).toContain(data.feedback);
  expect(host.querySelector("[data-speaking-highlight]")).toBeNull(); expect(host.textContent).not.toContain("Accepted by an AI");
  const clean = speakingSavedData({ ...data, answers: { secret: "PRIVATE" } } as any);
  expect(JSON.stringify(clean)).not.toContain("PRIVATE");
  data.speaking_corrections = { version: 99 }; (data as any).speaking_corrections_notice = { untrusted: true };
  await render(data); expect(host.textContent).toContain("could not yet be confirmed");
});

it("exports synthetic contract cases for independent backend parity checking", async () => {
  const cases = await Promise.all([0, 1, 5, 10, 20].map(n => speakingCorrectionFixture(n, true)));
  if (process.env.ULEX_SPEAKING_UI_CONTRACT) writeFileSync(process.env.ULEX_SPEAKING_UI_CONTRACT, JSON.stringify(cases));
  expect(await writingDigest({ z: "é😀", a: [1, "\r\n"] })).toBe("1b1e2c4e397f97dd4d327e707c59c4f043fb44064be45f72feee6baf8716f512");
});
