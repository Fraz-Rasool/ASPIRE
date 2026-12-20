"use client";

import { useHydrated } from "@/application/hooks/use-hydrated";
import { useAuthForm } from "@/application/hooks/use-auth-form";
import { emailSchema } from "@/domain/schemas/auth";
import { Notice } from "@/presentation/components/feedback/notice";
import { AuthError, MailConfirmation } from "./feedback";
import { AuthField, Submit } from "./fields";

export function EmailForm({
  purpose,
  disabled,
  localInbox = false,
}: {
  purpose: "email" | "recovery";
  disabled: boolean;
  localInbox?: boolean;
}) {
  const isRecovery = purpose === "recovery";
  const hydrated = useHydrated();
  const { form, submit, error, busy, waiting, receipt } = useAuthForm(
    emailSchema,
    { email: "" },
    isRecovery ? "forgot-password" : "resend",
  );
  return (
    <>
      {receipt && <MailConfirmation receipt={receipt} purpose={purpose} localInbox={localInbox} />}
      <form className="auth-form" onSubmit={submit} noValidate>
        {disabled && (
          <Notice>
            Sending email requires an identity provider. See the project setup instructions.
          </Notice>
        )}
        <AuthError error={error} />
        <fieldset disabled={!hydrated || busy || disabled} aria-label="Email details">
          <AuthField
            label="Email address"
            type="email"
            autoComplete="email"
            placeholder="you@example.com"
            registration={form.register("email")}
            error={form.formState.errors.email?.message}
          />
        </fieldset>
        <Submit busy={busy} disabled={!hydrated || waiting || disabled}>
          {busy
            ? "Sending…"
            : waiting
              ? "Try again shortly"
              : isRecovery
                ? "Send reset link"
                : "Resend verification link"}
        </Submit>
      </form>
    </>
  );
}
