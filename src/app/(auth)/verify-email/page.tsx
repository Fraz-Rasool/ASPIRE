import { getConfig } from "@/lib/config/env";
import { AuthFrame, AuthLink } from "@/presentation/features/auth/frame";
import { EmailForm } from "@/presentation/features/auth/email-form";

export const metadata = { title: "Verify your email" };
export const dynamic = "force-dynamic";

export default function VerifyEmail() {
  const { mode, localInbox } = getConfig();
  return (
    <AuthFrame
      kind="email"
      title="Verify your email."
      description="Confirm your email address before signing in. You can request a fresh verification link here."
      foot={<AuthLink href="/sign-in">Back to sign in</AuthLink>}
    >
      <EmailForm purpose="email" disabled={mode === "disabled"} localInbox={localInbox} />
    </AuthFrame>
  );
}
