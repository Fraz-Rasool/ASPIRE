import { getConfig } from "@/lib/config/env";
import { fastapiAuth } from "@/infrastructure/repositories/fastapi-auth";
import { readSession } from "@/application/use-cases/session";
import { AuthFrame, AuthLink } from "@/presentation/features/auth/frame";
import { Notice } from "@/presentation/components/feedback/notice";
import { ResetForm } from "@/presentation/features/auth/reset-form";

export const metadata = { title: "Choose a new password" };
export const dynamic = "force-dynamic";

export default async function ResetPassword() {
  const fastapi = getConfig().mode === "fastapi";
  const session = fastapi ? await fastapiAuth.recoverable() : await readSession("recovery");
  return (
    <AuthFrame
      kind="password"
      title="Choose a new password."
      description="Use a password with at least eight characters, including a letter and a number."
      foot={<AuthLink href="/sign-in">Back to sign in</AuthLink>}
    >
      {session ? (
        <ResetForm fastapi={fastapi} />
      ) : (
        <div className="auth-form">
          <Notice tone="error">
            Open a valid link from your password reset email to continue.
          </Notice>
          <AuthLink href="/forgot-password">Request a new reset link</AuthLink>
        </div>
      )}
    </AuthFrame>
  );
}
