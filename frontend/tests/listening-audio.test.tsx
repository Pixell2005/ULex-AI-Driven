import { describe, it, expect, vi } from "vitest";
vi.mock("../src/lib/backend", () => ({ generateSessionAudio: vi.fn() }));
import { generateSessionAudio } from "../src/lib/backend";
import { audioForSession } from "../src/lib/listening-audio";

describe("Listening pending audio requests", () => {
  it("shares a concurrent same-owner/session request and keeps one Blob", async () => {
    let finish!: (value: Blob) => void;
    vi.mocked(generateSessionAudio).mockClear().mockImplementation(() => new Promise(resolve => { finish = resolve; }));
    const first = audioForSession("student-a", "session-a");
    const second = audioForSession("student-a", "session-a");
    expect(first).toBe(second);
    expect(generateSessionAudio).toHaveBeenCalledExactlyOnceWith("session-a");
    const blob = new Blob(["invented MP3"], { type: "audio/mpeg" });
    finish(blob);
    expect(await first).toBe(blob);
    expect(await second).toBe(blob);
  });
  it("does not share between accounts", async () => {
    vi.mocked(generateSessionAudio).mockClear().mockResolvedValue(new Blob());
    await Promise.all([audioForSession("a", "same"), audioForSession("b", "same")]);
    expect(generateSessionAudio).toHaveBeenCalledTimes(2);
  });
  it("evicts failed requests so an explicit retry can work", async () => {
    vi.mocked(generateSessionAudio).mockClear().mockRejectedValueOnce(new Error("Audio failure")).mockResolvedValue(new Blob());
    await expect(audioForSession("a", "failed")).rejects.toThrow("Audio failure");
    await expect(audioForSession("a", "failed")).resolves.toBeInstanceOf(Blob);
    expect(generateSessionAudio).toHaveBeenCalledTimes(2);
  });
  it("does not retain completed audio as a permanent cache", async () => {
    vi.mocked(generateSessionAudio).mockClear().mockResolvedValue(new Blob());
    await audioForSession("a", "done"); await audioForSession("a", "done");
    expect(generateSessionAudio).toHaveBeenCalledTimes(2);
  });
  it("requires account scope before requesting", async () => {
    vi.mocked(generateSessionAudio).mockClear();
    await expect(audioForSession("", "no-owner")).rejects.toThrow("sign in");
    expect(generateSessionAudio).not.toHaveBeenCalled();
  });
  it("bounds pending work and releases capacity after completion", async () => {
    const finish: Array<(blob: Blob) => void> = [];
    vi.mocked(generateSessionAudio).mockClear().mockImplementation(() => new Promise(resolve => { finish.push(resolve); }));
    const requests = Array.from({ length: 8 }, (_, i) => audioForSession("a", `bounded-${i}`));
    await expect(audioForSession("a", "over-bound")).rejects.toThrow("busy");
    expect(generateSessionAudio).toHaveBeenCalledTimes(8);
    finish.forEach(resolve => resolve(new Blob())); await Promise.all(requests);
    vi.mocked(generateSessionAudio).mockResolvedValue(new Blob());
    await expect(audioForSession("a", "over-bound")).resolves.toBeInstanceOf(Blob);
  });
});
