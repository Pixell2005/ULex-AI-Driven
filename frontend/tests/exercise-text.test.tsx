import { expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import ExerciseText, { exerciseTextParts } from "../src/components/ExerciseText";

it.each([
  "Include: 1. Describe the situation. 2. Give a reason. 3. Suggest a solution.",
  "1) Compare the options. 2) Explain your decision.",
  "Task requirements:\n1. Describe the problem.\n2. Offer an alternative.",
  "Context: \u00c9lodie meets \u674e\u660e.\n1) Explain their decision. 2) Give a reason.",
])("separates explicit consecutive list items while preserving the exact text: %s", text => {
  const parts = exerciseTextParts(text);
  expect(parts.length).toBeGreaterThan(2);
  expect(parts.join("")).toBe(text);
  const host = document.createElement("div");
  host.innerHTML = renderToStaticMarkup(<ExerciseText text={text} />);
  expect(host.textContent).toBe(text);
  expect(host.querySelectorAll(".block").length).toBe(parts.length - 1);
});

it.each([
  "Revenue increased by 1.5 percent in 2026.",
  "Compare section 1. Introduction with section 2. Conclusions.",
  "Use these labels: 1. First. 3. Third.",
  "Include: 1. First. 2) Second.",
  "No numbered list.\nKeep this paragraph and its original line break.",
  "",
])("leaves ordinary text or ambiguous numbering intact: %s", text => {
  expect(exerciseTextParts(text)).toEqual([text]);
});

it("renders provider text as text, including HTML-looking content", () => {
  const text = 'Include: 1. <img src=x onerror=alert(1)> 2. <script>danger()</script>';
  const host = document.createElement("div");
  host.innerHTML = renderToStaticMarkup(<ExerciseText text={text} />);
  expect(host.querySelector("img,script")).toBeNull();
  expect(host.textContent).toBe(text);
});
