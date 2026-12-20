import { describe, expect, it } from "vitest";
import { draftScenarioSchema, readyScenarioSchema } from "@/domain/schemas/scenario";
import { safeDestination } from "@/domain/rules/session";
import { scenarioCatalogue, valueIssue } from "@/domain/schemas/scenario-catalogue";

const base = { title: "Market trial", description: "", assumptions: [], constraints: [] };

describe("scenario readiness (UT-04 and BR-03)", () => {
  it("preserves incomplete drafts and the 50-character boundary", () => {
    expect(draftScenarioSchema.safeParse({ ...base, title: "" }).success).toBe(true);
    expect(readyScenarioSchema.safeParse({ ...base, description: "a".repeat(49) }).success).toBe(
      false,
    );
    expect(readyScenarioSchema.safeParse({ ...base, description: "a".repeat(50) }).success).toBe(
      true,
    );
    expect(
      readyScenarioSchema.safeParse({ ...base, title: " ", description: "a".repeat(50) }).success,
    ).toBe(false);
  });

  it("rejects empty contextual entries at the server boundary", () => {
    expect(
      draftScenarioSchema.safeParse({ ...base, assumptions: [{ kind: "Budget", value: " " }] })
        .success,
    ).toBe(false);
  });

  it("validates both catalogues and preserves legacy or retired rows", () => {
    for (const groups of Object.values(scenarioCatalogue)) {
      const ids = Object.values(groups)
        .flat()
        .map(({ id }) => id);
      expect(new Set(ids).size).toBe(18);
    }
    const entries = {
      ...base,
      assumptions: [
        { kind: "market-growth", value: "-8" },
        { kind: "Market", value: "Older range notes" },
        { kind: "retired-input", value: "Keep this" },
      ],
      constraints: [
        { kind: "maximum-team-size", value: "5" },
        { kind: "maximum-risk", value: "Low" },
      ],
    };
    expect(draftScenarioSchema.parse(entries)).toEqual(entries);
    expect(valueIssue("integer", "5.5")).toBeDefined();
    expect(valueIssue("percentage", "120")).toBeDefined();
    expect(valueIssue("money", "500 PKR")).toBeUndefined();
    expect(valueIssue("date", "2027-02-29")).toBeDefined();
    expect(valueIssue("duration", "0 days")).toBeDefined();
  });

  it("restores scenario paths while rejecting alternate destinations", () => {
    const edit = "/scenarios/08f71333-523a-4053-b36c-db93351c569b/edit";
    expect(safeDestination(edit)).toBe(edit);
    expect(safeDestination("/scenarios/new")).toBe("/scenarios/new");
    expect(safeDestination("/scenarios/new?next=//example.test")).toBe("/dashboard");
  });
});
