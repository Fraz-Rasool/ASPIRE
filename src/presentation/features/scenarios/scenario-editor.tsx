"use client";

import { Plus, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  useFieldArray,
  useForm,
  useWatch,
  type Control,
  type UseFormRegister,
  type UseFormSetValue,
} from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { saveScenario } from "@/app/(workspace)/scenarios/actions";
import { useHydrated } from "@/application/hooks/use-hydrated";
import {
  draftScenarioSchema,
  maximumDescription,
  minimumDescription,
  readyScenarioSchema,
  type Scenario,
  type ScenarioInput,
  type ScenarioStatus,
} from "@/domain/schemas/scenario";
import {
  contextField,
  contextLabel,
  contextTypes,
  levels,
  scenarioCatalogue,
  type ContextSection,
} from "@/domain/schemas/scenario-catalogue";
import { Notice } from "@/presentation/components/feedback/notice";
import { Button } from "@/presentation/components/ui/button";
import { Input } from "@/presentation/components/ui/input";

const blank: ScenarioInput = { title: "", description: "", assumptions: [], constraints: [] };
const inputClass =
  "min-h-10 w-full rounded-lg border border-input bg-surface px-3 py-2 text-sm aria-[invalid=true]:border-destructive";
const examples = [
  {
    title: "Test a second café location",
    description:
      "We operate one café and want to test demand near a university before signing a lease. Should we compare a weekend pop-up with opening a full second location?",
  },
  {
    title: "Compare subscription prices",
    description:
      "We sell one monthly subscription. Would a simpler two-tier offer improve conversion while maintaining gross margin and keeping support workloads manageable?",
  },
];

function ContextRow({
  name,
  index,
  singular,
  control,
  register,
  setValue,
  remove,
  issue,
}: {
  name: ContextSection;
  index: number;
  singular: string;
  control: Control<ScenarioInput>;
  register: UseFormRegister<ScenarioInput>;
  setValue: UseFormSetValue<ScenarioInput>;
  remove: () => void;
  issue?: string;
}) {
  const kindPath = `${name}.${index}.kind` as const;
  const valuePath = `${name}.${index}.value` as const;
  const kind = useWatch({ control, name: kindPath });
  const field = contextField(name, kind);
  const row = `${singular} ${index + 1}`;
  const key = `${name}-${index}`;
  const kindField = register(kindPath);
  const valueProps = {
    ...register(valuePath),
    "aria-label": `${row} value`,
    "aria-invalid": Boolean(issue),
    "aria-describedby":
      [field && `${key}-hint`, issue && `${key}-error`].filter(Boolean).join(" ") || undefined,
  };
  const numeric = field && ["quantity", "integer", "percentage", "rate"].includes(field.type);
  return (
    <div className="grid gap-1">
      <div className="grid grid-cols-[minmax(0,1fr)_auto] gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto]">
        <select
          aria-label={`${row} type`}
          className={`${inputClass} col-span-2 sm:col-span-1`}
          {...kindField}
          onChange={(event) => {
            void kindField.onChange(event);
            if (contextField(name, event.target.value)?.type !== field?.type)
              setValue(valuePath, "", { shouldDirty: true });
          }}
        >
          <option value="Other">{contextLabel(name, "Other")}</option>
          {Object.entries(scenarioCatalogue[name]).map(([group, options]) => (
            <optgroup key={group} label={group}>
              {options.map((option) => (
                <option key={option.id} value={option.id}>
                  {option.label}
                </option>
              ))}
            </optgroup>
          ))}
          <optgroup label="General">
            {contextTypes
              .filter((id) => id !== "Other")
              .map((id) => (
                <option key={id}>{id}</option>
              ))}
            {kind && !field && !contextTypes.some((id) => id === kind) && (
              <option value={kind}>{kind}</option>
            )}
          </optgroup>
        </select>
        {field?.type === "level" ? (
          <select className={inputClass} {...valueProps}>
            <option value="">Choose a level</option>
            {levels.map((level) => (
              <option key={level}>{level}</option>
            ))}
          </select>
        ) : (
          <Input
            className="min-h-10 min-w-0 px-2 text-sm"
            type={field?.type === "date" ? "date" : "text"}
            inputMode={numeric ? (field.type === "integer" ? "numeric" : "decimal") : undefined}
            placeholder={
              field?.type === "money"
                ? "500 PKR"
                : field?.type === "duration"
                  ? "6 months"
                  : field?.type === "rate" || field?.type === "percentage"
                    ? "Percentage"
                    : undefined
            }
            maxLength={500}
            {...valueProps}
          />
        )}
        <Button size="icon" variant="ghost" aria-label={`Remove ${row}`} onClick={remove}>
          <X size={16} aria-hidden="true" />
        </Button>
      </div>
      {field && <p id={`${key}-hint`}>{field.hint}</p>}
      {issue && (
        <p id={`${key}-error`} role="alert">
          {issue}
        </p>
      )}
    </div>
  );
}

export function ScenarioEditor({ scenario }: { scenario?: Scenario }) {
  const router = useRouter();
  const hydrated = useHydrated();
  const [error, setError] = useState("");
  const {
    register,
    control,
    setError: fieldError,
    clearErrors,
    setValue,
    handleSubmit,
    formState: { errors, isDirty, isSubmitting },
  } = useForm<ScenarioInput>({
    resolver: zodResolver(draftScenarioSchema),
    defaultValues: scenario ?? blank,
  });
  const assumptions = useFieldArray({ control, name: "assumptions" });
  const constraints = useFieldArray({ control, name: "constraints" });
  const description = useWatch({ control, name: "description" }) ?? "";
  const title = useWatch({ control, name: "title" }) ?? "";

  useEffect(() => {
    if (!isDirty || isSubmitting) return;
    const unload = (event: BeforeUnloadEvent) => event.preventDefault();
    function guard(event: MouseEvent) {
      const link = (event.target as Element | null)?.closest?.("a[href]");
      if (
        link &&
        !event.defaultPrevented &&
        !event.ctrlKey &&
        !event.metaKey &&
        !link.getAttribute("href")?.startsWith("#") &&
        !window.confirm("Leave this page and discard unsaved changes?")
      ) {
        event.preventDefault();
        event.stopPropagation();
      }
    }
    window.addEventListener("beforeunload", unload);
    document.addEventListener("click", guard, true);
    return () => {
      window.removeEventListener("beforeunload", unload);
      document.removeEventListener("click", guard, true);
    };
  }, [isDirty, isSubmitting]);

  async function submit(input: ScenarioInput, status: ScenarioStatus) {
    setError("");
    if (status === "Saved") {
      const validated = readyScenarioSchema.safeParse(input);
      if (!validated.success) {
        for (const issue of validated.error.issues) {
          if (issue.path[0] === "title" || issue.path[0] === "description")
            fieldError(issue.path[0], { message: issue.message }, { shouldFocus: true });
        }
        return;
      }
    }
    try {
      const result = await saveScenario(input, status, scenario?.id, scenario?.version);
      if (!result.ok || !result.id) {
        setError(result.ok ? "The save could not be confirmed." : result.message);
        return;
      }
      router.push(`/scenarios/${result.id}`);
    } catch {
      setError("Could not reach scenario storage. Your entries are still here. Try again.");
    }
  }

  return (
    <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(15rem,1fr)]">
      <form
        noValidate
        className="desk-card scenario-editor grid gap-5"
        onSubmit={(event) => {
          const trigger = (event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null;
          clearErrors();
          setError("");
          void handleSubmit((values) =>
            submit(values, trigger?.value === "Draft" ? "Draft" : "Saved"),
          )(event);
        }}
      >
        {error && <Notice tone="error">{error}</Notice>}
        <fieldset disabled={!hydrated || isSubmitting} className="grid gap-5 disabled:opacity-80">
          <legend className="scenario-step">Scenario details</legend>
          <div className="field">
            <label htmlFor="scenario-title" className="field-heading">
              Scenario title
            </label>
            <Input
              id="scenario-title"
              maxLength={140}
              placeholder="Test a second café location"
              aria-invalid={Boolean(errors.title)}
              aria-describedby={errors.title ? "title-error" : undefined}
              {...register("title")}
            />
            {errors.title && (
              <p id="title-error" role="alert">
                {errors.title.message}
              </p>
            )}
          </div>
          <div className="field">
            <label htmlFor="scenario-description" className="field-heading">
              Business scenario description
            </label>
            <textarea
              id="scenario-description"
              rows={6}
              maxLength={maximumDescription}
              className={inputClass}
              placeholder="Describe the decision, the options you are considering, and what a good outcome would look like."
              aria-invalid={Boolean(errors.description)}
              aria-describedby={
                errors.description ? "description-hint description-error" : "description-hint"
              }
              {...register("description")}
            />
            <p id="description-hint">
              At least {minimumDescription} characters to save for analysis.{" "}
              {description.trim().length} / {maximumDescription}
            </p>
            {errors.description && (
              <p id="description-error" role="alert">
                {errors.description.message}
              </p>
            )}
          </div>
          {(
            [
              {
                name: "assumptions",
                label: "Assumptions",
                singular: "assumption",
                hint: "What do you expect to be true?",
                fields: assumptions,
              },
              {
                name: "constraints",
                label: "Constraints",
                singular: "constraint",
                hint: "What limits must the decision work within?",
                fields: constraints,
              },
            ] as const
          ).map(({ name, label, singular, hint, fields }) => (
            <section
              data-context={name}
              key={name}
              className="grid gap-2 border-t border-border pt-4"
            >
              <h2>
                {label}{" "}
                <span className="text-xs font-normal text-muted-foreground">(optional)</span>
              </h2>
              <p>{hint}</p>
              {fields.fields.map((item, index) => (
                <ContextRow
                  key={item.id}
                  name={name}
                  index={index}
                  singular={singular}
                  control={control}
                  register={register}
                  setValue={setValue}
                  remove={() => fields.remove(index)}
                  issue={errors[name]?.[index]?.value?.message}
                />
              ))}
              <div>
                <Button
                  size="small"
                  variant="outline"
                  disabled={fields.fields.length >= 20}
                  onClick={() => fields.append({ kind: "Other", value: "" })}
                >
                  <Plus size={16} aria-hidden="true" />
                  Add {singular}
                </Button>
              </div>
            </section>
          ))}
          <div className="flex flex-wrap gap-2 border-t border-border pt-4">
            <Button type="submit" value="Saved">
              {isSubmitting ? "Saving…" : "Save scenario"}
            </Button>
            <Button type="submit" value="Draft" variant="outline">
              Save draft
            </Button>
          </div>
        </fieldset>
      </form>
      <aside className="grid gap-4">
        <section className="desk-card grid gap-2">
          <h2>Ready to save?</h2>
          <ul className="grid gap-2 text-sm text-muted-foreground">
            <li>{title.trim() ? "✓ Title added" : "Add a title"}</li>
            <li>
              {description.trim().length >= minimumDescription
                ? "✓ Description meets the minimum"
                : "Write at least 50 characters"}
            </li>
          </ul>
          <p>Save a draft to return later while you define the decision.</p>
        </section>
        {!scenario && (
          <details className="desk-card">
            <summary className="cursor-pointer font-semibold">Start from an example</summary>
            <p className="my-3">Load editable example text into a blank form.</p>
            <div className="grid justify-items-start gap-2">
              {examples.map((example) => (
                <Button
                  key={example.title}
                  size="small"
                  variant="outline"
                  disabled={!hydrated || Boolean(title || description)}
                  onClick={() => {
                    setValue("title", example.title, { shouldDirty: true });
                    setValue("description", example.description, { shouldDirty: true });
                  }}
                >
                  {example.title}
                </Button>
              ))}
            </div>
          </details>
        )}
      </aside>
    </div>
  );
}
