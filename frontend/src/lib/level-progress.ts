import { hasScore } from "./scores";

const LEVELS = new Set(["A1", "A2", "B1", "B2", "C1", "C2"]);

// Session CEFR is immutable historical evidence; never relabel old sessions.
export function currentLevelSessions<T extends { score: number | null; cefr_level_at_session?: string | null }>(
  sessions: readonly T[], currentLevel?: string,
): (T & { score: number })[] {
  if (!currentLevel || !LEVELS.has(currentLevel)) return [];
  return sessions.filter(hasScore).filter(session => session.cefr_level_at_session === currentLevel);
}
