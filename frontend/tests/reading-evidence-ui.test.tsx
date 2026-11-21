import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { webcrypto } from "node:crypto";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import ResultExperience from "../src/components/ResultExperience";
import { verifyReadingEvidence } from "../src/lib/reading-evidence";
import type { EvaluateResponse } from "../src/lib/backend";
import { localQuote, readingEvidenceFixture, repeatedQuote } from "./reading-evidence-fixture";

let root: Root, host: HTMLDivElement;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  vi.stubGlobal("crypto", webcrypto);
  vi.stubGlobal("fetch", vi.fn(() => { throw new Error("LIVE_NETWORK_FORBIDDEN"); }));
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); vi.unstubAllGlobals(); });
async function render(data: EvaluateResponse) {
  await act(async () => root.render(<ResultExperience data={data} onNavigate={() => {}} />));
  await act(async () => { await new Promise(resolve => setTimeout(resolve, 25)); });
}
const articles = () => [...host.querySelectorAll("article")];
const passage = () => host.querySelector<HTMLDivElement>('[aria-label="Saved Reading passage"]')!;
const evidenceButton = (i: number) => articles()[i].querySelector<HTMLButtonElement>("button")!;

it.each([0, 20, 40, 60, 80, 100])("keeps score %i, question order, saved explanations and the five cards", async score => {
  const data = await readingEvidenceFixture(score);
  await render(data);
  expect(host.querySelector('[aria-label="Practice score"]')?.textContent).toContain(`${score}%`);
  expect(articles()).toHaveLength(5);
  expect(articles().map(a => a.querySelector("h3")!.textContent)).toEqual([1, 2, 3, 4, 5].map(i => `Question ${i}`));
  expect(articles().filter(a => a.querySelector("details")?.open)).toHaveLength(5 - score / 20);
  data.review!.question_reviews!.forEach((q, i) => {
    const body = articles()[i].textContent!;
    expect(body).toContain(q.selected_answer);
    expect(body).toContain(q.correct_answer);
    expect(body).toContain(q.explanation);
    if (q.selected_explanation) expect(body).toContain(q.selected_explanation);
  });
  expect(fetch).not.toHaveBeenCalled();
});

it("handles the four statuses inside the original cards and never adds a guessed position", async () => {
  await render(await readingEvidenceFixture());
  expect(articles()[0].querySelector("blockquote")?.textContent).toContain(localQuote);
  expect(evidenceButton(0).textContent).toBe("Show in passage");
  expect(evidenceButton(1).textContent).toBe("Read the full passage");
  expect(articles()[1].querySelector("blockquote")).toBeNull();
  expect(articles()[3].textContent).toContain("appears more than once");
  expect(articles()[3].querySelector("blockquote")?.textContent).toContain(repeatedQuote);
  expect(evidenceButton(3)).toBeNull();
  expect(articles()[4].textContent).toContain("Specific passage evidence is unavailable");
  expect(articles()[4].querySelector("blockquote,button")).toBeNull();
  expect(host.querySelector("mark")).toBeNull();
});

it("focuses the verified excerpt, keeps the exact passage, and restores focus on Escape", async () => {
  const data = await readingEvidenceFixture(0);
  await render(data);
  const first = evidenceButton(0), same = evidenceButton(2), whole = evidenceButton(1);
  await act(async () => first.click());
  const mark = passage().querySelector("mark")!;
  expect(document.activeElement).toBe(mark);
  expect(mark.textContent).toBe(localQuote);
  expect(mark.getAttribute("aria-label")).toContain("Question 1");
  expect(passage().textContent).toBe(data.reading_context!.passage);
  await act(async () => same.click());
  expect(passage().querySelectorAll("mark")).toHaveLength(1);
  expect(passage().querySelector("mark")!.getAttribute("aria-label")).toContain("Question 3");
  expect(first.getAttribute("aria-pressed")).toBe("false");
  expect(same.getAttribute("aria-pressed")).toBe("true");
  await act(async () => document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })));
  expect(document.activeElement).toBe(same);
  expect(passage().querySelector("mark")).toBeNull();
  await act(async () => whole.click());
  expect(document.activeElement).toBe(passage());
  expect(passage().querySelector("mark")).toBeNull();
  expect(passage().textContent).toBe(data.reading_context!.passage);
  expect(fetch).not.toHaveBeenCalled();
});

it.each(["hash", "offset", "quote", "foreign question", "scope", "version", "grapheme", "forged first occurrence"])("falls back for %s without hiding the stored score or explanation", async variant => {
  const data = await readingEvidenceFixture(20);
  const row = data.review!.question_reviews![0], proof = row.reading_evidence as any;
  if (variant === "hash") proof.passage_sha256 = "0".repeat(64);
  if (variant === "offset") proof.anchor = { ...proof.anchor, start: proof.anchor.start + 1 };
  if (variant === "quote") proof.anchor = { ...proof.anchor, quote: "FORGED" };
  if (variant === "foreign question") row.question_id = "Q2";
  if (variant === "scope") proof.scope = "WHOLE_PASSAGE";
  if (variant === "version") proof.version = 2;
  if (variant === "grapheme") {
    const points = Array.from(data.reading_context!.passage);
    const start = points.indexOf("\u0301");
    row.evidence = "\u0301 notebook.";
    proof.anchor = { ...proof.anchor, start, end: start + Array.from(row.evidence).length, quote: row.evidence };
  }
  if (variant === "forged first occurrence") {
    const start = Array.from(data.reading_context!.passage.split(repeatedQuote)[0]).length;
    row.evidence = repeatedQuote;
    proof.anchor = { ...proof.anchor, start, end: start + Array.from(repeatedQuote).length, quote: repeatedQuote };
  }
  await render(data);
  expect(articles()[0].textContent).toContain("Specific passage evidence is unavailable");
  expect(articles()[0].querySelector("blockquote,button")).toBeNull();
  expect(articles()[0].textContent).toContain(row.explanation);
  expect(host.querySelector('[aria-label="Practice score"]')?.textContent).toContain("20%");
});

it("requires the canonical passage and never uses an unverified quote as a replacement", async () => {
  const data = await readingEvidenceFixture();
  delete data.reading_context;
  await render(data);
  expect(passage()).toBeNull();
  expect(articles()[0].textContent).toContain("Specific passage evidence is unavailable");
  expect(articles()[0].querySelector("blockquote,button")).toBeNull();
  expect(host.textContent).toContain("40%");
});

it("keeps a legacy excerpt and explanation without assigning it a location", async () => {
  const data = await readingEvidenceFixture();
  data.review!.question_reviews!.forEach(row => { delete row.question_id; delete row.reading_evidence; });
  await render(data);
  expect(articles()[0].querySelector("blockquote")?.textContent).toContain("Saved excerpt");
  expect(articles()[0].querySelector("button")).toBeNull();
  expect(host.textContent).toContain("40%");
});

it("fails closed when cryptographic or grapheme support is unavailable", async () => {
  const data = await readingEvidenceFixture();
  const rows = data.review!.question_reviews!, text = data.reading_context!.passage;
  vi.stubGlobal("crypto", {});
  expect((await verifyReadingEvidence(text, rows)).every(row => row.status === "UNAVAILABLE")).toBe(true);
  vi.stubGlobal("crypto", webcrypto);
  vi.stubGlobal("Intl", {});
  const evidence = await verifyReadingEvidence(text, rows);
  expect(evidence[0].status).toBe("UNAVAILABLE");
  expect(evidence[1].status).toBe("GLOBAL_CONTEXT");
});

it("invalidates a selected highlight when the saved projection changes", async () => {
  const data = await readingEvidenceFixture(0);
  await render(data);
  await act(async () => evidenceButton(0).click());
  expect(passage().querySelector("mark")).not.toBeNull();
  data.reading_context!.passage += " Changed text.";
  await render(data);
  expect(passage().querySelector("mark")).toBeNull();
  expect(evidenceButton(0)).toBeNull();
});

it("renders even a marked HTML-like excerpt as inert text", async () => {
  const quote = '<img src=x onerror="unsafe()"><script>unsafe()</script>';
  const data = await readingEvidenceFixture(0, quote);
  await render(data);
  await act(async () => evidenceButton(0).click());
  expect(host.querySelector("mark")?.textContent).toBe(quote);
  expect(host.querySelector("img,script")).toBeNull();
  expect(fetch).not.toHaveBeenCalled();
});
