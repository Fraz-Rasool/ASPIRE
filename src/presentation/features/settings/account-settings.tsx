"use client";

import { useTheme } from "@/application/providers/theme";
import { useHydrated } from "@/application/hooks/use-hydrated";
import { useProfileSettings } from "@/application/hooks/use-profile-settings";
import { Button } from "@/presentation/components/ui/button";
import { Input } from "@/presentation/components/ui/input";
import { Notice } from "@/presentation/components/feedback/notice";

export function ProfileSettings({ name }: { name: string }) {
  const hydrated = useHydrated();
  const { form, submit, feedback, clearFeedback } = useProfileSettings(name);
  const {
    register,
    formState: { errors, isDirty, isSubmitting },
  } = form;
  return (
    <form className="grid gap-3" noValidate onSubmit={submit}>
      <label htmlFor="settings-name" className="text-sm font-semibold">
        Full name
      </label>
      <Input
        id="settings-name"
        autoComplete="name"
        maxLength={120}
        aria-invalid={Boolean(errors.fullName)}
        aria-describedby={errors.fullName ? "settings-name-error" : undefined}
        disabled={!hydrated || isSubmitting}
        {...register("fullName", { onChange: clearFeedback })}
      />
      {errors.fullName && (
        <p id="settings-name-error" role="alert" className="text-sm text-destructive">
          {errors.fullName.message}
        </p>
      )}
      {feedback && <Notice tone={feedback.tone}>{feedback.message}</Notice>}
      <Button
        type="submit"
        className="justify-self-start"
        disabled={!hydrated || !isDirty || isSubmitting}
      >
        {isSubmitting ? "Saving…" : "Save profile"}
      </Button>
    </form>
  );
}

export function Appearance() {
  const hydrated = useHydrated();
  const { theme, setTheme } = useTheme();
  return (
    <fieldset className="appearance-grid grid gap-3 sm:grid-cols-3" disabled={!hydrated}>
      <legend className="sr-only">Color theme</legend>
      {["Light", "Dark", "System"].map((label) => (
        <label
          key={label}
          className="flex items-center gap-2 rounded-lg border border-border px-3 py-2.5 text-sm"
        >
          <input
            type="radio"
            name="appearance"
            value={label.toLowerCase()}
            checked={hydrated && theme === label.toLowerCase()}
            onChange={(event) => setTheme(event.target.value)}
          />
          {label}
        </label>
      ))}
      <p className="text-sm text-muted-foreground sm:col-span-3">
        Your theme preference is saved on this device.
      </p>
    </fieldset>
  );
}
