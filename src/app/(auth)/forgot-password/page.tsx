import { getConfig } from "@/lib/config/env";
import { AuthFrame, AuthLink } from "@/presentation/features/auth/frame";
import { EmailForm } from "@/presentation/features/auth/email-form";

export const metadata = { title: "Forgot password" };
export const dynamic = "force-dynamic";

export default function ForgotPassword() {
  const { mode, localInbox } = getConfig();
  return (
    <AuthFrame
      kind="password"
      title="Reset your password."
      description="Enter your email address to request a password reset link."
      foot={<AuthLink href="/sign-in">Back to sign in</AuthLink>}
    >
      <EmailForm purpose="recovery" disabled={mode === "disabled"} localInbox={localInbox} />
    </AuthFrame>
  );
}
