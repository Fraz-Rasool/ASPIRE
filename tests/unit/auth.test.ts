import { describe, expect, it } from "vitest";
import { passwordChecks, registerSchema, resetSchema, signInSchema } from "@/domain/schemas/auth";
import { safeDestination, IDLE_MS } from "@/domain/rules/session";

describe("password and account rules", () => {
  it("requires a letter, number and eight characters without requiring symbols or uppercase", () => {
    expect(passwordChecks("orchard8").every((rule) => rule.complete)).toBe(true);
    for (const password of ["orchard", "123456789", "abcdefghi"]) {
      expect(resetSchema.safeParse({ password, confirmPassword: password }).success).toBe(false);
    }
  });
  it("checks password confirmation without trimming passwords", () => {
    expect(
      resetSchema.safeParse({ password: "orchard8 ", confirmPassword: "orchard8" }).success,
    ).toBe(false);
    expect(
      resetSchema.parse({ password: "orchard8 ", confirmPassword: "orchard8 " }).password,
    ).toBe("orchard8 ");
  });
  it("normalizes account names and addresses", () => {
    expect(
      registerSchema.parse({
        fullName: "  Demo User  ",
        email: " DemO@example.test ",
        password: "orchard8",
        confirmPassword: "orchard8",
      }),
    ).toMatchObject({ fullName: "Demo User", email: "demo@example.test" });
  });
  it("rejects invalid or empty credentials", () => {
    expect(signInSchema.safeParse({ email: "invalid", password: "abc" }).success).toBe(false);
    expect(signInSchema.safeParse({ email: "", password: "" }).success).toBe(false);
  });
});

describe("route and inactivity policy", () => {
  it("falls back to the only approved workspace route", () => {
    for (const path of [
      undefined,
      ["/dashboard"],
      "/dashboard",
      "//external.test",
      "https://external.test",
      "/\\external.test",
      "/%2Fexternal.test",
      "/dashboard/../sign-in",
      "/dashboard?next=https://external.test",
      "/dashboard?view=results&run=pricing-demo-review&next=https://external.test#run-summary",
    ]) {
      expect(safeDestination(path)).toBe("/dashboard");
    }
  });
  it("keeps valid workspace views and run links when signing in", () => {
    for (const path of [
      "/dashboard?view=scenarios",
      "/dashboard?view=live-runs&run=lahore-demo-review#run-summary",
      "/dashboard?view=results&run=pricing-demo-review#run-summary",
    ]) {
      expect(safeDestination(path)).toBe(path);
    }
  });
  it("applies the SRS 60-minute timeout", () => {
    expect(IDLE_MS).toBe(3_600_000);
  });
});
