import { AuthFrame, AuthLink } from "@/presentation/features/auth/frame";
import { ConfirmLink } from "@/presentation/features/auth/confirm-link";
import { Notice } from "@/presentation/components/feedback/notice";
import { emailLinkSchema, fastapiEmailLinkSchema } from "@/domain/schemas/auth";
import { getConfig } from "@/lib/config/env";

export const metadata = { title: "Confirm your email link" };
export const dynamic = "force-dynamic";

export default async function Callback({
  searchParams,
}: {
  searchParams: Promise<{
    token?: string | string[];
    token_hash?: string | string[];
    type?: string | string[];
    code?: string | string[];
  }>;
}) {
  const { token, token_hash: tokenHash, type, code } = await searchParams;
  const proof =
    getConfig().mode === "fastapi"
      ? fastapiEmailLinkSchema.safeParse(
          code === undefined && tokenHash === undefined
            ? { kind: "fastapi", token, purpose: type }
            : null,
        )
      : emailLinkSchema.safeParse(
          code === undefined ? { kind: "otp", token: tokenHash, purpose: type } : null,
        );
  const recovery = type === "recovery";
  return (
    <AuthFrame
      kind={recovery ? "password" : "email"}
      title={recovery ? "Continue your reset." : "Confirm your email."}
      description={
        recovery
          ? "Open your secure recovery session to choose a new password."
          : "Verify this email link to finish setting up your account."
      }
      foot={<AuthLink href="/sign-in">Back to sign in</AuthLink>}
    >
      {proof.success ? (
        <ConfirmLink link={proof.data} />
      ) : (
        <div className="auth-form">
          <Notice tone="error">This link is invalid or has expired.</Notice>
          <div className="flex flex-wrap gap-x-5 gap-y-2">
            <AuthLink href="/verify-email">Resend verification</AuthLink>
            <AuthLink href="/forgot-password">Request a password reset</AuthLink>
          </div>
        </div>
      )}
    </AuthFrame>
  );
}
