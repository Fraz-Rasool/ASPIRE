import Link from "next/link";
import { redirect } from "next/navigation";
import { readSession } from "@/application/use-cases/session";
import { getConfig } from "@/lib/config/env";
import { WorkspaceShell } from "@/presentation/features/workspace/workspace-shell";
import { Appearance, ProfileSettings } from "@/presentation/features/settings/account-settings";

export const metadata = { title: "Settings" };
export const dynamic = "force-dynamic";

export default async function Settings() {
  const session = await readSession("active");
  if (!session) redirect("/sign-in?next=%2Fsettings");
  const { user, expiresAt } = session;
  const { mode } = getConfig();
  const demo = mode === "mock";
  return (
    <WorkspaceShell
      view="settings"
      email={user.email}
      accountName={user.name}
      expiresAt={expiresAt}
      demo={demo}
    >
      <div className="desk-title">
        <h1>Settings</h1>
        <p>Manage your account and personalize your workspace.</p>
      </div>
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <section className="desk-card grid gap-3">
          <h2>Profile</h2>
          <ProfileSettings name={user.name ?? ""} />
        </section>
        <section className="desk-card grid gap-3">
          <h2>Appearance</h2>
          <Appearance />
        </section>
        <section className="desk-card grid gap-3">
          <h2>Account and security</h2>
          <dl className="grid gap-2 text-sm">
            <div>
              <dt className="font-semibold">Email address</dt>
              <dd className="flex flex-wrap gap-x-2">
                <span className="min-w-0 break-all">{user.email}</span>
                {user.emailVerified && <span className="text-success">Verified</span>}
              </dd>
            </div>
            <div>
              <dt className="font-semibold">Role</dt>
              <dd>Business User</dd>
            </div>
          </dl>
          <p>Email is read-only. Verified email changes are awaiting provider flow verification.</p>
          <p>
            Inactive sessions expire after 60 minutes. You can sign out from the workspace header.
          </p>
          <Link
            className="justify-self-start font-medium text-primary underline"
            href="/forgot-password"
          >
            Reset password by email
          </Link>
        </section>
        <section className="desk-card grid gap-3">
          <h2>Privacy and data</h2>
          <p>
            {demo
              ? "Use disposable scenario information. This demo keeps analysis records in server memory until it restarts."
              : "ASPIRE stores your scenarios and analysis history in PostgreSQL. Deleting a scenario removes its history and reports."}
          </p>
          <p>
            Downloaded reports are saved by your browser. Share them only with the people you intend
            to give access.
          </p>
          <Link className="justify-self-start font-medium text-primary underline" href="/memory">
            Open analysis history
          </Link>
        </section>
      </div>
    </WorkspaceShell>
  );
}
