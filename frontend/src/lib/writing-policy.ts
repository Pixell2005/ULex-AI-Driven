// Backend-owned policy is also the build-time UI source of truth.
import policy from "../../../backend/app/services/writing_policy.json";

export function writingPolicy(level: string) {
  const recommended = policy.recommended[level as keyof typeof policy.recommended];
  return { minimum: policy.minimum_submit, recommended };
}

export function writingWordCount(text: string): number {
  return text.split(new RegExp(policy.word_separator, "u")).filter(Boolean).length;
}
