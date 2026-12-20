import { z } from "zod";
import { contextField, valueIssue, type ContextSection } from "./scenario-catalogue";
export { contextTypes } from "./scenario-catalogue";

export const minimumDescription = 50;
export const maximumDescription = 2000;
const context = z.object({
  kind: z.string().min(1).max(100),
  value: z.string().trim().min(1, "Enter a value or remove this row.").max(500),
});

function contextRows(section: ContextSection) {
  return z
    .array(
      context.superRefine(({ kind, value }, ctx) => {
        const message = contextField(
          section === "assumptions" ? "constraints" : "assumptions",
          kind,
        )
          ? "Choose a type from this section."
          : value && valueIssue(contextField(section, kind)?.type, value);
        if (message) ctx.addIssue({ code: "custom", path: ["value"], message });
      }),
    )
    .max(20);
}

export const draftScenarioSchema = z.object({
  title: z.string().trim().max(140),
  description: z.string().trim().max(maximumDescription),
  assumptions: contextRows("assumptions"),
  constraints: contextRows("constraints"),
});

export const readyScenarioSchema = draftScenarioSchema.extend({
  title: draftScenarioSchema.shape.title.min(1, "Enter a scenario title."),
  description: draftScenarioSchema.shape.description.min(
    minimumDescription,
    "Enter at least 50 characters.",
  ),
});

export const scenarioStatus = z.enum(["Draft", "Saved"]);
export const scenarioId = z.uuid();

export type ScenarioInput = z.infer<typeof draftScenarioSchema>;
export type ScenarioStatus = z.infer<typeof scenarioStatus>;

export type Scenario = ScenarioInput & {
  id: string;
  version?: number;
  status: ScenarioStatus;
  createdAt: string;
  updatedAt: string;
};
