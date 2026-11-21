import { generateSessionAudio } from "./backend";

// Pending requests only: isolate accounts, bound concurrency, evict on success/error.
// A remount can join an in-flight request but replay uses the existing Blob URL.
const pending = new Map<string, Promise<Blob>>();
export function audioForSession(ownerId: string, sessionId: string): Promise<Blob> {
  if (!ownerId) return Promise.reject(new Error("Please sign in to load audio."));
  const key = JSON.stringify([ownerId, sessionId]);
  const existing = pending.get(key);
  if (existing) return existing;
  if (pending.size >= 8) return Promise.reject(new Error("Audio is busy. Please try again later."));
  const request = generateSessionAudio(sessionId).finally(() => { pending.delete(key); });
  pending.set(key, request);
  return request;
}
