import Link from "next/link";
import type { ReactNode } from "react";
import type { scenarioContext } from "@/application/use-cases/scenarios";
import { Notice } from "@/presentation/components/feedback/notice";
import { Button } from "@/presentation/components/ui/button";
import { WorkspaceShell } from "@/presentation/features/workspace/workspace-shell";

export function ScenarioPage({
  context,
  title,
  description,
  children,
  list = false,
}: {
  context: Awaited<ReturnType<typeof scenarioContext>>;
  title: string;
  description: string;
  children: ReactNode;
  list?: boolean;
}) {
  if (!context.session) return null;
  return (
    <WorkspaceShell
      view="scenarios"
      email={context.session.user.email}
      expiresAt={context.session.expiresAt}
      demo={context.demo}
    >
      <div className="desk-title flex flex-wrap items-end justify-between gap-3">
        <div className="min-w-0">
          {!list && (
            <Link
              href="/scenarios"
              className="mb-2 inline-block text-sm font-medium text-primary hover:underline"
            >
              Back to scenarios
            </Link>
          )}
          <h1>{title}</h1>
          <p>{description}</p>
        </div>
        {list && context.repository && (
          <Button asChild>
            <Link href="/scenarios/new">New scenario</Link>
          </Button>
        )}
      </div>
      {context.repository ? (
        <>
          {context.demo && (
            <p className="mb-4 text-sm text-muted-foreground">
              Demo scenarios stay on this local server until it restarts. Use sample business
              information.
            </p>
          )}
          {children}
        </>
      ) : (
        <Notice>
          Scenario storage is pending FastAPI integration.{" "}
          <Link href="/#example" className="font-semibold underline">
            View a sample decision
          </Link>
          .
        </Notice>
      )}
    </WorkspaceShell>
  );
}
