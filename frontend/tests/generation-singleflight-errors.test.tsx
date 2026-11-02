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
  it("does not let a claimed busy code hide authorization failure",()=>{
    expect(safeError({detail:{code:"generation_in_progress"}},403).code).toBe("ACCESS_DENIED");
  });
});
