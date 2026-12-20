"use client";

import { useConfirmLink } from "@/application/hooks/use-confirm-link";
import type { EmailLink } from "@/domain/contracts/auth";
import { AuthError } from "./feedback";
import { Submit } from "./fields";
import { AuthLink } from "./frame";

export function ConfirmLink({ link }: { link: EmailLink }) {
  const { busy, error, confirm } = useConfirmLink(link);
  const recovery = link.purpose === "recovery";

  return (
    <form
      className="auth-form"
      onSubmit={(event) => {
        event.preventDefault();
        void confirm();
      }}
    >
      <AuthError error={error} />
      {error?.code === "expired" ? (
        <div className="flex flex-wrap gap-x-5 gap-y-2">
          {!recovery && <AuthLink href="/verify-email">Resend verification</AuthLink>}
          {recovery && <AuthLink href="/forgot-password">Request a password reset</AuthLink>}
        </div>
      ) : (
        <Submit busy={busy}>
          {busy ? "Checking link…" : recovery ? "Continue to reset" : "Verify email"}
        </Submit>
      )}
    </form>
  );
}
