"use client";

import { useWatch } from "react-hook-form";
import { useHydrated } from "@/application/hooks/use-hydrated";
import { useAuthForm } from "@/application/hooks/use-auth-form";
import { fastapiResetSchema, resetSchema } from "@/domain/schemas/auth";
import { AuthError } from "./feedback";
import { AuthField, Submit } from "./fields";
import { AuthLink } from "./frame";
import { PasswordGuide } from "./password-guide";

export function ResetForm({ fastapi }: { fastapi: boolean }) {
  const hydrated = useHydrated();
  const { form, submit, error, busy, waiting } = useAuthForm(
    fastapi ? fastapiResetSchema : resetSchema,
    { password: "", confirmPassword: "" },
    "reset-password",
  );
  const errors = form.formState.errors;
  const password = useWatch({ control: form.control, name: "password" });

  return (
    <form className="auth-form" onSubmit={submit} noValidate>
      <AuthError error={error} />
      {error?.code === "expired" && (
        <AuthLink href="/forgot-password">Request a new reset link</AuthLink>
      )}
      <fieldset
        disabled={!hydrated || busy || error?.code === "expired"}
        aria-label="New password details"
      >
        <AuthField
          label="New password"
          type="password"
          autoComplete="new-password"
          placeholder="Create a new password"
          registration={form.register("password")}
          error={errors.password?.message}
        />
        <PasswordGuide password={password} />
        <AuthField
          label="Confirm password"
          type="password"
          autoComplete="new-password"
          placeholder="Re-enter your password"
          registration={form.register("confirmPassword")}
          error={errors.confirmPassword?.message}
        />
      </fieldset>
      <Submit busy={busy} disabled={!hydrated || waiting || error?.code === "expired"}>
        {busy ? "Updating password…" : "Update password"}
      </Submit>
    </form>
  );
}
