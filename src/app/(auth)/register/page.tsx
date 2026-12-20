import { redirect } from "next/navigation";
import { readSession } from "@/application/use-cases/session";
import { getConfig } from "@/lib/config/env";
import { AuthFrame, AuthLink } from "@/presentation/features/auth/frame";
import { RegisterForm } from "@/presentation/features/auth/register-form";

export const metadata = { title: "Create an account" };
export const dynamic = "force-dynamic";

export default async function Register() {
  if (await readSession("active")) redirect("/dashboard");
  const { mode, localInbox } = getConfig();
  return (
    <AuthFrame
      kind="register"
      title="Create your account."
      description="Set up your personal ASPIRE workspace."
      foot={
        <>
          Already have an account? <AuthLink href="/sign-in">Sign in</AuthLink>
        </>
      }
    >
      <RegisterForm
        mock={mode === "mock"}
        disabled={mode === "disabled"}
        fastapi={mode === "fastapi"}
        localInbox={localInbox}
      />
    </AuthFrame>
  );
}
