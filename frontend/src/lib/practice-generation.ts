import { generateExercise, type ExerciseRequest, type ExerciseResponse } from "./backend";

// One navigation action shares its in-flight/result promise across StrictMode and
// same-action remounts. Keys include the authenticated identity; no keys/answers here.
const actions = new Map<string, Promise<ExerciseResponse>>();
export function generateForAction(action: string, request: ExerciseRequest): Promise<ExerciseResponse> {
  const existing = actions.get(action);
  if (existing) return existing;
  const entry = generateExercise(request);
  actions.set(action, entry);
  entry.catch(() => {
    if (actions.get(action) === entry) actions.delete(action);
  });
  return entry;
}
