import Link from "next/link";
import type { ReactNode } from "react";
import {
  Plus,
  UserRound,
  PanelLeft,
  CheckCircle2,
  FileText,
  History,
  LayoutGrid,
  Radio,
  type LucideIcon,
} from "lucide-react";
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
        <div className="desk-brand-row">
          <Brand />
          <label className="collapse-nav" title="Collapse sidebar">
            <input type="checkbox" className="sr-only" aria-label="Collapse sidebar" />
            <PanelLeft size={17} aria-hidden="true" />
          </label>
        </div>
        {demo && (
          <Button asChild className="mb-3 sm:ml-3 lg:ml-0 lg:w-full" size="small">
            <Link href="/scenarios/new" title="New scenario">
              <Plus size={17} aria-hidden="true" />
              <span>New scenario</span>
            </Link>
          </Button>
        )}
        <p className="desk-group">Workspace</p>
        <nav aria-label="Workspace" className="desk-nav">
          {navigation.map(({ view: target, label, icon: Icon }) => (
            <Link
              key={target}
              title={label}
              href={target === "scenarios" ? "/scenarios" : workspaceHref(target)}
              prefetch={false}
              aria-current={view === target ? "page" : undefined}
            >
              <Icon aria-hidden="true" size={18} /> <span>{label}</span>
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
              <summary className="desk-account">
                <UserRound aria-hidden="true" size={16} />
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
