// Repository Vitest discovery includes *.test.tsx, including pure helper tests.
import {describe,it,expect} from "vitest";
import {safeError} from "../src/lib/errors";

describe("Generation singleflight errors",()=>{
  it("keeps duplicate retries on the same action",()=>{
    const error=safeError({detail:{code:"generation_in_progress",message:"PRIVATE_UPSTREAM"}},409);
    expect(error.message).toContain("retry this same practice");
    expect(error.message).not.toContain("PRIVATE");
  });
  it("explains terminal uncertain attempts without automatic regeneration",()=>{
    const error=safeError({detail:{code:"generation_recovery_required",message:"PRIVATE_UPSTREAM"}},409);
    expect(error.message).toContain("Check History");
    expect(error.message).toContain("explicitly start a new exercise");
    expect(error.message).not.toContain("PRIVATE");
  });
  it.each(["generation_coordination_unavailable","generation_claim_lost","generation_deadline"])("handles %s with safe status guidance",code=>{
    const error=safeError({detail:{code,message:"PRIVATE_UPSTREAM"}},503);
    expect(error.message).toContain("check its status");
    expect(error.message).not.toContain("PRIVATE");
  });
  it("shows the allowlisted difficulty reason without using provider text", () => {
    const error = safeError({ detail: { code: "generation_invalid", reason_code: "CEFR_TOO_EASY", message: "PRIVATE_UPSTREAM" } }, 422);
    expect(error.code).toBe("GENERATION_REJECTED");
    expect(error.message).toContain("too easy");
    expect(error.message).not.toContain("PRIVATE");
  });

  it("uses the saved evaluation status path when Speaking feedback was rejected", () => {
    const error = safeError({ detail: { code: "speaking_feedback_retryable", message: "PRIVATE_UPSTREAM" } }, 422);
    expect(error.code).toBe("EVALUATION_RETRY_REQUIRED");
    expect(error.message).toContain("transcript is saved");
    expect(error.message).not.toContain("PRIVATE");
  });

  it("does not let a claimed busy code hide authorization failure",()=>{
    expect(safeError({detail:{code:"generation_in_progress"}},403).code).toBe("ACCESS_DENIED");
  });
});
