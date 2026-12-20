"use client";

import { useHydrated } from "@/application/hooks/use-hydrated";
import { useAuthForm } from "@/application/hooks/use-auth-form";
import { signInSchema } from "@/domain/schemas/auth";
import { Notice } from "@/presentation/components/feedback/notice";
import { AuthError } from "./feedback";
import { AuthField, Submit } from "./fields";
import { AuthLink } from "./frame";

export function SignInForm({
  next,
  mode,
  message,
}: {
  next: string;
  mode: "disabled" | "mock" | "fastapi";
  message?: string;
}) {
  const hydrated = useHydrated();
  const { form, submit, error, busy, waiting } = useAuthForm(
    signInSchema,
    { email: "", password: "", next },
    "sign-in",
  );
  const errors = form.formState.errors;

  function fillDemo() {
    form.clearErrors();
    form.setValue("email", "demo@aspire.test");
    form.setValue("password", "AspireDemo24");
    form.setFocus("email");
  }

  return (
    <>
      <form className="auth-form" onSubmit={submit} noValidate>
        {message && <Notice tone="success">{message}</Notice>}
        {mode === "disabled" && (
          <Notice>
            Sign-in requires an identity provider. See the project setup instructions.
          </Notice>
        )}
        <AuthError error={error} />
        <fieldset disabled={!hydrated || busy || mode === "disabled"} aria-label="Sign-in details">
          <AuthField
            label="Email address"
            type="email"
            autoComplete="username"
            placeholder="you@example.com"
            registration={form.register("email")}
            error={errors.email?.message}
          />
          <AuthField
            label="Password"
            type="password"
            autoComplete="current-password"
            placeholder="Enter your password"
            registration={form.register("password")}
            error={errors.password?.message}
            beside={<AuthLink href="/forgot-password">Forgot password?</AuthLink>}
          />
        </fieldset>
        <Submit busy={busy} disabled={!hydrated || waiting || mode === "disabled"}>
          {busy ? "Signing in…" : "Sign in"}
        </Submit>
      </form>
      {mode === "mock" && (
        <div className="demo-bar">
          <span>
            <strong>Local demo</strong> · Use test details only
          </span>
          <button
            type="button"
            className="auth-link"
            onClick={fillDemo}
            disabled={!hydrated || busy}
          >
            Fill demo credentials
          </button>
        </div>
      )}
    </>
  );
}
