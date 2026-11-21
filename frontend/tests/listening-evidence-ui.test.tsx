import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { webcrypto } from "node:crypto";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import ResultExperience from "../src/components/ResultExperience";
import type { EvaluateResponse } from "../src/lib/backend";
import { listeningReviewData, verifyListeningEvidence } from "../src/lib/listening-evidence";
import { listeningEvidenceFixture, repeatedQuote, savedQuote, scriptHash, scriptSpan } from "./listening-evidence-fixture";

let root: Root;
let host: HTMLDivElement;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  vi.stubGlobal("crypto", webcrypto);
  vi.stubGlobal("fetch", vi.fn(() => { throw new Error("Unexpected live request"); }));
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => {
  await act(async () => root.unmount()); host.remove(); vi.unstubAllGlobals();
});

const rows = (data: EvaluateResponse) => data.review!.question_reviews!;
const script = (data: EvaluateResponse) => data.review!.transcript!;
const verify = (data: EvaluateResponse) => verifyListeningEvidence(script(data), rows(data));
const card = (index: number) => host.querySelectorAll("article")[index];
const button = (label: string) => host.querySelector<HTMLButtonElement>(`[aria-label="${label}"]`)!;
const savedScript = () => host.querySelector('[aria-label="Saved Listening script"]')!;
const show = async (data: EvaluateResponse) => {
  await act(async () => root.render(<ResultExperience data={listeningReviewData(data)} onNavigate={() => {}} />));
  await act(async () => { await new Promise(resolve => setTimeout(resolve, 25)); });
};
const click = async (element: HTMLElement) => act(async () => element.click());

it.each([0, 20, 40, 60, 80, 100])("keeps five saved questions and answer outcomes at %i%% across A1–C2", async score => {
  for (const level of ["A1", "A2", "B1", "B2", "C1", "C2"]) {
    const data = await listeningEvidenceFixture(score, level);
    const before = JSON.stringify(data);
    await show(data);
    expect(host.querySelector('[aria-label="Practice score"]')?.textContent).toContain(`${score}%`);
    expect(host.textContent).toContain(`Listening task · ${level}`);
    expect([...host.querySelectorAll("article h3")].map(h => h.textContent)).toEqual(["Question 1", "Question 2", "Question 3", "Question 4", "Question 5"]);
    for (const q of rows(data)) {
      const body = card(q.question_index).textContent;
      expect(body).toContain(q.is_correct ? "✓ Correct" : "✗ Incorrect");
      expect(body).toContain(q.selected_answer);
      expect(body).toContain(q.correct_answer);
      expect(body).toContain(q.explanation);
      if (q.selected_explanation) expect(body).toContain(q.selected_explanation);
    }
    expect(JSON.stringify(data)).toBe(before);
  }
  expect(fetch).not.toHaveBeenCalled();
});

it("navigates unique and shared spans, repeated quotes, and whole script without changing text", async () => {
  const data = await listeningEvidenceFixture(0);
  await show(data);
  expect(savedScript().textContent).toBe("");
  expect(card(3).textContent).toContain(repeatedQuote);
  expect(card(3).textContent).toContain("appears more than once");
  expect(card(3).querySelector("button")).toBeNull();
  expect(card(4).textContent).toContain("Specific script evidence is unavailable");
  expect(card(4).querySelector("button,blockquote")).toBeNull();
  const first = button("Show in script for Question 1");
  await click(first);
  expect(savedScript().textContent).toBe(script(data));
  expect(document.activeElement?.tagName).toBe("MARK");
  expect(document.activeElement?.textContent).toBe(savedQuote);
  expect(first.getAttribute("aria-pressed")).toBe("true");
  const third = button("Show in script for Question 3");
  await click(third);
  expect(host.querySelectorAll("mark")).toHaveLength(1);
  expect(document.activeElement?.getAttribute("aria-label")).toContain("Question 3");
  expect(first.getAttribute("aria-pressed")).toBe("false");
  await act(async () => document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })));
  expect(document.activeElement).toBe(third);
  expect(host.querySelector("mark")).toBeNull();
  await click(button("Read the full script for Question 2"));
  expect(document.activeElement).toBe(savedScript());
  expect(host.querySelector("mark")).toBeNull();
  expect(host.textContent).toContain("Full script for Question 2");
  expect(host.querySelector("button button")).toBeNull();
  expect(fetch).not.toHaveBeenCalled();
});

it.each(["hash", "quote", "offset", "version", "question ID", "scope", "unsupported status"] as const)(
  "suppresses an anchor with invalid %s and keeps the saved answer", async kind => {
    const data = await listeningEvidenceFixture(0);
    const first = rows(data)[0];
    const proof = first.listening_evidence as Record<string, unknown> & { anchor: Record<string, unknown> };
    if (kind === "hash") proof.script_sha256 = "0".repeat(64);
    if (kind === "quote") proof.anchor.quote = "Altered quote";
    if (kind === "offset") proof.anchor.start = 1.5;
    if (kind === "version") proof.version = 2;
    if (kind === "question ID") first.question_id = "Q4";
    if (kind === "scope") proof.scope = "WHOLE_SCRIPT";
    if (kind === "unsupported status") proof.status = "UNSUPPORTED";
    expect((await verify(data))[0].status).toBe("UNAVAILABLE");
    await show(data);
    expect(card(0).textContent).toContain(first.explanation);
    expect(card(0).textContent).toContain("Specific script evidence is unavailable");
    expect(card(0).querySelector("button,blockquote")).toBeNull();
  },
);

it("rejects spans through labels, between turns and inside grapheme clusters", async () => {
  const data = await listeningEvidenceFixture(0);
  const source = script(data);
  const first = rows(data)[0];
  const proof = first.listening_evidence as Record<string, unknown>;
  for (const quote of ["Ava: Look", "soil.\r\nMilo: The leaves", "Cafe", "\r"]) {
    first.evidence = quote;
    proof.anchor = scriptSpan(source, quote);
    expect((await verify(data))[0].status).toBe("UNAVAILABLE");
  }
});

it("does not choose a first match for overlapping occurrences", async () => {
  const data = await listeningEvidenceFixture();
  const source = "Ava: The children repeat the roots and the roots and the roots.";
  const quote = "the roots and the roots";
  data.review!.transcript = source;
  const q = rows(data)[0];
  q.evidence = quote;
  const proof = { version: 1, scope: "LOCAL", script_sha256: await scriptHash(source) };
  q.listening_evidence = { ...proof, status: "ANCHORED", anchor: scriptSpan(source, quote) };
  expect((await verify(data))[0].status).toBe("UNAVAILABLE");
  q.listening_evidence = { ...proof, status: "AMBIGUOUS", anchor: null };
  expect((await verify(data))[0]).toEqual({ status: "AMBIGUOUS", quote });
});

it("keeps legacy content and withholds unverified anchors and optional invalid explanations", async () => {
  const data = await listeningEvidenceFixture(20);
  for (const row of rows(data)) {
    delete row.question_id;
    delete row.listening_evidence;
  }
  delete rows(data)[0].selected_explanation;
  (rows(data)[1] as { selected_explanation: unknown }).selected_explanation = { unknown: "INVALID" };
  rows(data)[2].selected_explanation = " ";
  rows(data)[3].selected_explanation = "x".repeat(401);
  await show(data);
  expect(host.textContent).not.toContain("Why your answer is incorrect");
  expect(host.textContent).not.toContain("INVALID");
  expect(card(0).textContent).toContain("Saved excerpt");
  expect(card(0).textContent).toContain(rows(data)[0].explanation);
  expect(host.querySelectorAll("article button")).toHaveLength(0);
  await click(host.querySelector<HTMLButtonElement>('button[aria-expanded="false"]')!);
  expect(savedScript().textContent).toBe(script(data));
});

it("keeps the exact script and evidence as inert React text", async () => {
  const quote = '<img src=x onerror="unsafe()"><script>unsafe()</script>';
  const data = await listeningEvidenceFixture(0, "B1", quote);
  await show(data);
  await click(button("Show in script for Question 1"));
  expect(host.querySelector("mark")?.textContent).toBe(quote);
  expect(savedScript().textContent).toBe(script(data));
  expect(host.querySelector("img,script")).toBeNull();
  expect(fetch).not.toHaveBeenCalled();
});

it("hides anchors when Web Crypto is unavailable", async () => {
  const data = await listeningEvidenceFixture(40);
  vi.stubGlobal("crypto", {});
  expect((await verify(data)).every(evidence => evidence.status === "UNAVAILABLE")).toBe(true);
  await show(data);
  expect(card(0).textContent).toContain(rows(data)[0].explanation);
  expect(host.querySelector("article button, mark")).toBeNull();
});

it("does not split a saved script when grapheme boundaries are unavailable", async () => {
  const data = await listeningEvidenceFixture();
  vi.stubGlobal("Intl", { Segmenter: undefined });
  expect((await verify(data)).map(evidence => evidence.status)).toEqual([
    "UNAVAILABLE", "GLOBAL_CONTEXT", "UNAVAILABLE", "AMBIGUOUS", "UNAVAILABLE",
  ]);
});

it("discards the active highlight when the saved projection changes", async () => {
  const data = await listeningEvidenceFixture(40);
  await show(data);
  await click(button("Show in script for Question 1"));
  expect(host.querySelector("mark")?.textContent).toBe(savedQuote);
  const next = await listeningEvidenceFixture(40, "B1", "The soil is dry. The plants need water.");
  await show(next);
  expect(host.querySelector("mark")).toBeNull();
  await click(button("Show in script for Question 1"));
  expect(savedScript().textContent).toBe(script(next));
  expect(host.querySelector("mark")?.textContent).toBe(rows(next)[0].evidence);
});
