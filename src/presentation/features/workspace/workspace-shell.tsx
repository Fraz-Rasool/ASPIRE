import Link from "next/link";
import type { ReactNode } from "react";
import { CheckCircle2, FileText, History, LayoutGrid, Radio, type LucideIcon } from "lucide-react";
import type { WorkspaceView } from "@/domain/contracts/workspace";
import { Button } from "@/presentation/components/ui/button";
import { Brand } from "@/presentation/components/shared/brand";
import { ThemeSwitcher } from "@/presentation/components/ui/theme-switcher";
import { WorkspaceSession } from "@/presentation/features/auth/workspace-session";
import { workspaceHref } from "./workspace-links";
import "./workspace.css";

export const navigation: {
  view: WorkspaceView;
  label: string;
  icon: LucideIcon;
  description: string;
}[] = [
  { view: "overview", label: "Overview", icon: LayoutGrid, description: "Workspace overview" },
  {
    view: "scenarios",
    label: "Scenarios",
    icon: FileText,
    description: "Find the business decisions you’re evaluating.",
  },
  {
    view: "live-runs",
    label: "Live Runs",
    icon: Radio,
    description: "Find analyses currently in progress.",
  },
  {
    view: "results",
    label: "Results",
    icon: CheckCircle2,
    description: "Open completed analyses and review their recommendations.",
  },
  {
    view: "memory",
    label: "Memory",
    icon: History,
    description: "Return to decisions from earlier analyses.",
  },
];

export function WorkspaceShell({
  view,
  email,
  expiresAt,
  accountName,
  demo,
  children,
}: {
  view: WorkspaceView | "settings";
  email: string;
  accountName?: string;
  expiresAt: number;
  demo: boolean;
  children: ReactNode;
}) {
  const section = navigation.find((item) => item.view === view) ?? navigation[0]!;
  return (
    <div className="desk">
      <div className="desk-sidebar">
        <Brand />
        {demo && (
          <Button asChild className="mb-3 sm:ml-3 lg:ml-0 lg:w-full" size="small">
            <Link href="/scenarios/new">New scenario</Link>
          </Button>
        )}
        <nav aria-label="Workspace" className="desk-nav">
          {navigation.map(({ view: target, label, icon: Icon }) => (
            <Link
              key={target}
              href={target === "scenarios" ? "/scenarios" : workspaceHref(target)}
              prefetch={false}
              aria-current={view === target ? "page" : undefined}
            >
              <Icon aria-hidden="true" size={18} /> {label}
            </Link>
          ))}
        </nav>
      </div>
      <div className="desk-body">
        <header className="desk-header">
          <span className="desk-location">
            <section.icon aria-hidden="true" size={17} />
            {view === "settings" ? "Settings" : section.label}
          </span>
          <div className="flex flex-wrap items-center justify-end gap-2">
            <Link
              href="/"
              className="desk-website px-2 py-2 text-sm font-medium text-primary hover:underline"
            >
              View website
            </Link>
            <details className="relative">
              <summary className="cursor-pointer rounded-lg px-2 py-2 text-sm font-medium">
                Account
              </summary>
              <div className="absolute right-0 z-20 mt-1 w-56 rounded-xl border border-border bg-card p-3 text-sm shadow-menu">
                {accountName && <p className="break-words font-semibold">{accountName}</p>}
                <p className="break-all">{email}</p>
                <Link
                  className="mt-2 inline-block text-primary underline"
                  href="/settings"
                  prefetch={false}
                >
                  Account settings
                </Link>
              </div>
            </details>
            <ThemeSwitcher />
            <WorkspaceSession expiresAt={expiresAt} />
          </div>
        </header>
        <main id="main-content" tabIndex={-1} className="desk-main">
          <div className="desk-context">
            <p>Signed in as {email}.</p>
            {demo && <span>Local demo · Sample data</span>}
          </div>
          {children}
        </main>
      </div>
    </div>
  );
}
