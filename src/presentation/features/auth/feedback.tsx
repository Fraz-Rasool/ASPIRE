import type { AuthReceipt, Failure } from "@/domain/contracts/auth";
import { failureMessage } from "@/infrastructure/api/auth-client";
import { Notice } from "@/presentation/components/feedback/notice";
import { AuthLink } from "./frame";

const localMailInstructions = {
  recovery: "If the account can be recovered, its reset link will appear in the local inbox.",
  email: "If this address can be verified, its verification link will appear in the local inbox.",
};

export function AuthError({ error }: { error?: Failure }) {
  return error ? <Notice tone="error">{failureMessage(error)}</Notice> : null;
}

export function LocalInboxNotice() {
  return (
    <Notice>
      Local testing accepts @example.com addresses. Gmail signup requires a configured SMTP sender.
      Test emails stay on this computer.{" "}
      <a className="underline underline-offset-4" href="http://127.0.0.1:55992/">
        Open local development inbox
      </a>
    </Notice>
  );
}

export function MailConfirmation({
  receipt,
  purpose,
  localInbox = false,
}: {
  receipt: AuthReceipt;
  purpose: "email" | "recovery";
  localInbox?: boolean;
}) {
  return (
    <div className="mt-6 grid gap-3">
      <Notice tone="success">
        {localInbox
          ? localMailInstructions[purpose]
          : purpose === "recovery"
            ? "If an account uses this email address, password reset instructions will arrive shortly."
            : "If this address can be verified, we’ll send a verification link."}
        {!localInbox && purpose === "email" && " Check your inbox and spam folder."}
        {!receipt.preview && <p className="mt-1">Open the link in this browser to continue.</p>}
      </Notice>
      {localInbox && <LocalInboxNotice />}
      {receipt.preview && (
        <Notice>
          Local preview. No email was sent.{" "}
          <AuthLink href={receipt.preview}>Open demo email link</AuthLink>
        </Notice>
      )}
    </div>
  );
}
