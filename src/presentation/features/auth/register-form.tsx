"use client";

import { useWatch } from "react-hook-form";
import { useHydrated } from "@/application/hooks/use-hydrated";
import { useAuthForm } from "@/application/hooks/use-auth-form";
import { fastapiRegisterSchema, registerSchema } from "@/domain/schemas/auth";
import { Notice } from "@/presentation/components/feedback/notice";
import { AuthError, LocalInboxNotice, MailConfirmation } from "./feedback";
import { AuthField, Submit } from "./fields";
import { AuthLink } from "./frame";
import { PasswordGuide } from "./password-guide";

export function RegisterForm({
  mock,
  disabled,
  fastapi,
  localInbox,
}: {
  mock: boolean;
  disabled: boolean;
  fastapi: boolean;
  localInbox: boolean;
}) {
  const hydrated = useHydrated();
  const { form, submit, error, busy, waiting, receipt } = useAuthForm(
    fastapi ? fastapiRegisterSchema : registerSchema,
    {
      fullName: "",
      email: "",
      password: "",
      confirmPassword: "",
    },
    "register",
  );
  const errors = form.formState.errors;
  const password = useWatch({ control: form.control, name: "password" });

  if (receipt)
    return (
      <>
        <MailConfirmation receipt={receipt} purpose="email" localInbox={localInbox} />
        <div className="mt-4 text-sm text-muted-foreground">
          Need a new link? <AuthLink href="/verify-email">Resend verification</AuthLink>
        </div>
      </>
    );

  return (
    <form className="auth-form" onSubmit={submit} noValidate>
      {mock && <Notice>Local demo. Use a test address and a disposable password.</Notice>}
      {localInbox && <LocalInboxNotice />}
      {fastapi && !localInbox && <Notice>Use a @gmail.com address you can access.</Notice>}
      {disabled && (
        <Notice>
          Account creation requires an identity provider. See the project setup instructions.
        </Notice>
      )}
      <AuthError error={error} />
      <fieldset disabled={!hydrated || busy || disabled} aria-label="Registration details">
        <AuthField
          label="Full name"
          type="text"
          autoComplete="name"
          placeholder="Your full name"
          registration={form.register("fullName")}
          error={errors.fullName?.message}
        />
        <AuthField
          label="Email address"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          registration={form.register("email")}
          error={errors.email?.message}
        />
        <AuthField
          label="Password"
          type="password"
          autoComplete="new-password"
          placeholder="Create a password"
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
      <Submit busy={busy} disabled={!hydrated || waiting || disabled}>
        {busy ? "Creating account…" : "Create account"}
      </Submit>
    </form>
  );
}
