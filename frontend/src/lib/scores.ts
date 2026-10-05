// NULL means no completed scored data; zero is a valid score.
export function averageScore(scores: readonly (number | null | undefined)[]): number | null {
  const completed = scores.filter((score): score is number => typeof score === "number" && Number.isFinite(score));
  return completed.length ? Math.round(completed.reduce((sum, score) => sum + score, 0) / completed.length) : null;
}
export function hasScore<T extends { score: number | null }>(row: T): row is T & { score: number } {
  return typeof row.score === "number" && Number.isFinite(row.score);
}
