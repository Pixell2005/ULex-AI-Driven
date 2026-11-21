import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";
import ExerciseGenerating from "../src/components/ExerciseGenerating";
import ClassroomMotif from "../src/components/ClassroomMotif";
import AppShell from "../src/components/layout/AppShell";
import Login from "../src/pages/auth/Login";
import ResetPassword from "../src/pages/auth/ResetPassword";
import AcceptInvite from "../src/pages/auth/AcceptInvite";
import Landing from "../src/pages/auth/Landing";

const state = vi.hoisted(() => ({ role: "student" }));
vi.mock("../src/context/AppContext", () => ({
  useApp: () => ({
    user: { id: "offline-user", role: state.role, name: "Demo User", email: "demo@example.invalid", status: "Active", level: "B1" },
    logout: vi.fn(),
  }),
}));

function dom(markup: string) {
  const node = document.createElement("div");
  node.innerHTML = markup;
  return node;
}

describe("Lavender Classroom presentation contracts", () => {
  const matrix = ["reading", "listening", "writing", "speaking"].flatMap(skill =>
    ["A1", "A2", "B1", "B2", "C1", "C2"].map(level => ({ skill, level })),
  );
  it.each(matrix)("keeps the $skill $level waiting state honest and accessible", ({ skill, level }) => {
    const node = dom(renderToStaticMarkup(<ExerciseGenerating skill={skill} level={level} />));
    const status = node.querySelector('[role="status"]');
    expect(status?.getAttribute("aria-live")).toBe("polite");
    expect(status?.textContent).toContain(`${skill[0].toUpperCase()}${skill.slice(1)} practice · ${level}`);
    expect(status?.textContent).toContain("Preparing your exercise");
    expect(node.querySelector(".exercise-generating-book")?.closest('[aria-hidden="true"]')).not.toBeNull();
    expect(node.querySelectorAll('button, input, audio, [role="progressbar"]')).toHaveLength(0);
    expect(status?.textContent).not.toMatch(/\d+%|verified|completed/i);
  });

  it("keeps classroom artwork non-interactive and outside the accessibility content", () => {
    const node = dom(renderToStaticMarkup(<ClassroomMotif />));
    expect(node.firstElementChild?.getAttribute("aria-hidden")).toBe("true");
    expect(node.querySelectorAll("button, input, a, [tabindex]")).toHaveLength(0);
  });

  it.each(["student", "teacher", "admin"])("preserves %s navigation and Unklab branding", role => {
    state.role = role;
    const node = dom(renderToStaticMarkup(<MemoryRouter initialEntries={[`/${role}`]}><AppShell /></MemoryRouter>));
    expect(node.querySelector('a[aria-current="page"]')?.textContent).toBe("Dashboard");
    expect(node.querySelectorAll('img[alt="Universitas Klabat"][src="/images/unklab-logo.png"]')).toHaveLength(2);
    expect(node.querySelectorAll('a[href="/admin/registrations"]')).toHaveLength(role === "admin" ? 1 : 0);
    expect(node.querySelectorAll('a[href="/teacher/materials"]')).toHaveLength(role === "teacher" ? 1 : 0);
    expect(node.querySelectorAll('a[href="/student/practice"]')).toHaveLength(role === "student" ? 1 : 0);
    expect(node.querySelector('button[aria-label="Open navigation menu"]')?.getAttribute("aria-expanded")).toBe("false");
  });

  it.each([["Login", Login], ["Reset password", ResetPassword], ["Account setup", AcceptInvite], ["Landing", Landing]] as const)(
    "%s uses the actual Unklab asset instead of a decorative brand icon", (_name, Page) => {
      const node = dom(renderToStaticMarkup(<MemoryRouter><Page /></MemoryRouter>));
      expect(node.querySelector('img[alt="Universitas Klabat"]')?.getAttribute("src")).toBe("/images/unklab-logo.png");
    },
  );
});
