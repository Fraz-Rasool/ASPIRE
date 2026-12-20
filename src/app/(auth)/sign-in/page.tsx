import { redirect } from "next/navigation";
import { getAuthNotice } from "@/application/use-cases/auth-notice";
import { readSession } from "@/application/use-cases/session";
import { safeDestination } from "@/domain/rules/session";
import { getConfig } from "@/lib/config/env";
import { AuthFrame, AuthLink } from "@/presentation/features/auth/frame";
import { SignInForm } from "@/presentation/features/auth/sign-in-form";

export const metadata = { title: "Sign in" };

export default async function SignIn({
  searchParams,
}: {
  searchParams: Promise<{ next?: string | string[] }>;
}) {
  const next = safeDestination((await searchParams).next);
  if (await readSession("active")) redirect(next);
  return (
    <AuthFrame
      kind="signIn"
      title="Welcome back."
      description="Sign in to your ASPIRE workspace."
      foot={
        <>
          New to ASPIRE? <AuthLink href="/register">Create an account</AuthLink>
        </>
      }
    >
      <SignInForm next={next} mode={getConfig().mode} message={await getAuthNotice()} />
    </AuthFrame>
  );
}
