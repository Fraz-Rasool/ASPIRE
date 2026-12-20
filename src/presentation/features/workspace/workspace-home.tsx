import Image from "next/image";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  CheckCircle2,
  Clock3,
  Compass,
  FileText,
} from "lucide-react";
import { isActiveRun, type RunLink } from "@/domain/contracts/analysis";
import { ManagedRuns } from "@/presentation/features/live-analysis/managed-runs";
import type { Scenario } from "@/domain/schemas/scenario";
import type { WorkspaceRun, WorkspaceSnapshot, WorkspaceView } from "@/domain/contracts/workspace";
import { Notice } from "@/presentation/components/feedback/notice";
import SpotlightCard from "@/presentation/components/react-bits/spotlight-card";
import { Button } from "@/presentation/components/ui/button";
import evidenceHero from "../../../../public/images/aspire-evidence-hero.webp";
import { WorkspaceShell, navigation } from "./workspace-shell";
import { WorkspaceGuide } from "./workspace-guide";
import { ScenarioSearch } from "./scenario-search";
import { runHref, workspaceHref } from "./workspace-links";

const dateFormat = new Intl.DateTimeFormat("en", {
  dateStyle: "medium",
  timeZone: "UTC",
});

function RunList({
  title,
  runs,
  snapshot,
  empty,
}: {
  title: string;
  runs: readonly WorkspaceRun[];
  snapshot: WorkspaceSnapshot;
  empty: string;
}) {
  return (
    <section className="desk-card">
      <div className="desk-card-header">
        <div>
          <h2>{title}</h2>
          <p>Analysis updates by date</p>
        </div>
        <span className="desk-icon">
          <Clock3 aria-hidden="true" size={19} />
        </span>
      </div>
      {runs.length ? (
        <ul className="desk-list">
          {runs.map((run) => (
            <li key={run.id}>
              <Link className="desk-row desk-run-link" href={runHref(run)}>
                <div className="min-w-0">
                  <h3>
                    {snapshot.scenarios.find(({ id }) => id === run.scenarioId)?.title ??
                      "Scenario"}
                  </h3>
                  <p>
                    <time dateTime={run.updatedAt}>
                      {dateFormat.format(new Date(run.updatedAt))}
                    </time>
                  </p>
                </div>
                <span className="desk-status" data-status={run.status}>
                  {run.status}
                </span>
                <ArrowUpRight
                  className="shrink-0 text-muted-foreground"
                  aria-hidden="true"
                  size={17}
                />
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p className="desk-empty">
          {snapshot.source === "unavailable"
            ? "Run data is unavailable while the business service is disconnected."
            : empty}
        </p>
      )}
    </section>
  );
}

function WorkspaceOverview({
  firstName,
  snapshot,
  active,
  completed,
  savedScenarios,
}: {
  firstName?: string;
  snapshot: WorkspaceSnapshot;
  active: readonly WorkspaceRun[];
  completed: readonly WorkspaceRun[];
  savedScenarios: readonly Scenario[];
}) {
  const metrics = [
    {
      label: "Scenarios",
      value: snapshot.source === "backend" ? savedScenarios.length : snapshot.scenarios.length,
      href: workspaceHref("scenarios"),
      icon: FileText,
    },
    {
      label: "Active runs",
      value: active.length,
      href: workspaceHref("live-runs"),
      icon: Activity,
    },
    {
      label: "Completed runs",
      value: completed.length,
      href: workspaceHref("results"),
      icon: CheckCircle2,
    },
  ];

  return (
    <>
      <SpotlightCard
        className="desk-hero"
        spotlightColor="hsl(var(--primary))"
        intensity={0.09}
        borderGlow={0.1}
        proximity={0}
        flare={false}
        smoothing={0}
        theme="light"
      >
        <div className="desk-hero-copy">
          <p className="desk-hero-kicker">
            <Compass aria-hidden="true" size={17} /> Decision workspace
          </p>
          <h1>{firstName ? `Welcome, ${firstName}.` : "Welcome to ASPIRE."}</h1>
          <p>
            Find your business scenarios, follow ongoing analyses, and return to the decisions
            you’ve made.
          </p>
          <div className="flex flex-wrap items-center gap-3">
            {" "}
            <Button asChild>
              <Link href={workspaceHref("scenarios")}>
                Browse scenarios <ArrowRight aria-hidden="true" size={17} />
              </Link>
            </Button>
            {snapshot.source === "unavailable" && (
              <Button asChild variant="outline">
                <Link href="/#example">View sample decision</Link>
              </Button>
            )}
          </div>
        </div>
        <div className="desk-hero-art" aria-hidden="true">
          <Image
            src={evidenceHero}
            alt=""
            fill
            sizes="(max-width: 639px) 1px, (max-width: 1023px) 38vw, 420px"
            priority
          />
        </div>
      </SpotlightCard>

      <WorkspaceGuide canCreate={snapshot.source !== "unavailable"} />
      {snapshot.source !== "unavailable" && (
        <section className="desk-card my-4">
          <div className="desk-card-header">
            <div>
              <h2>Your saved scenarios</h2>
              <p>Drafts and decisions saved by this demo account.</p>
            </div>
            <Link
              href="/scenarios"
              className="shrink-0 text-sm font-semibold text-primary hover:underline"
            >
              Manage scenarios
            </Link>
          </div>
          {savedScenarios.length ? (
            <ul className="desk-list">
              {savedScenarios.slice(0, 3).map(({ id, title, status }) => (
                <li key={id} className="desk-row">
                  <Link
                    href={`/scenarios/${id}`}
                    className="break-all text-sm font-semibold text-primary hover:underline"
                  >
                    {title || "Untitled draft"}
                  </Link>
                  <span className="desk-status">{status}</span>
                </li>
              ))}
            </ul>
          ) : (
            <Link
              href="/scenarios/new"
              className="text-sm font-semibold text-primary hover:underline"
            >
              Create your first scenario
            </Link>
          )}
        </section>
      )}
      {snapshot.source === "demo" && (
        <p className="text-sm font-semibold text-muted-foreground">Sample workspace activity</p>
      )}

      <ul className="desk-metrics" aria-label="Workspace summary">
        {metrics.map(({ label, value, href, icon: Icon }) => (
          <li key={label} className="desk-metric">
            <span className="desk-icon">
              <Icon aria-hidden="true" size={19} />
            </span>
            <div>
              <span className="desk-metric-label">{label}</span>
              <span className="desk-metric-value">
                {snapshot.source !== "unavailable" ? (
                  value
                ) : (
                  <span className="desk-unavailable">Unavailable</span>
                )}
              </span>
            </div>
            <Link className="desk-icon-link" href={href} aria-label={`View ${label.toLowerCase()}`}>
              <ArrowUpRight aria-hidden="true" size={17} />
            </Link>
          </li>
        ))}
      </ul>

      <div className="desk-columns">
        <ScenarioSearch
          scenarios={snapshot.scenarios}
          runs={snapshot.runs}
          available={snapshot.source !== "unavailable"}
        />
        <RunList
          title="Recent activity"
          runs={snapshot.runs.slice(0, 5)}
          snapshot={snapshot}
          empty="No recent activity."
        />
      </div>
    </>
  );
}

export function WorkspaceHome({
  message,
  email,
  accountName,
  firstName,
  expiresAt,
  snapshot,
  view,
  runId,
  savedScenarios,
  managedRuns,
}: {
  message?: string;
  email: string;
  accountName?: string;
  firstName?: string;
  expiresAt: number;
  snapshot: WorkspaceSnapshot;
  view: WorkspaceView;
  runId?: string;
  managedRuns: readonly RunLink[];
  savedScenarios: readonly Scenario[];
}) {
  const section = navigation.find((item) => item.view === view) ?? navigation[0]!;
  const realRuns: WorkspaceRun[] = managedRuns
    .filter((run) => isActiveRun(run) || run.status === "completed")
    .map((run) => ({
      id: run.runId,
      scenarioId: run.scenarioId,
      status: isActiveRun(run) ? "Active" : "Completed",
      updatedAt: run.finishedAt ?? run.createdAt,
      summary: run.fixture ? `${run.title} · Development fixture` : run.title,
    }));
  const runs = [...(snapshot.source === "backend" ? realRuns : snapshot.runs)].sort((a, b) =>
    b.updatedAt.localeCompare(a.updatedAt),
  );
  const active = runs.filter(({ status }) => status === "Active");
  const completed = runs.filter(({ status }) => status === "Completed");
  const visibleScenarios =
    snapshot.source === "backend"
      ? savedScenarios.map((item) => ({
          id: item.id,
          title: item.title || "Untitled draft",
          category: item.status,
          question: "",
          status:
            item.status === "Draft"
              ? ("Draft" as const)
              : active.some((run) => run.scenarioId === item.id)
                ? ("In analysis" as const)
                : completed.some((run) => run.scenarioId === item.id)
                  ? ("Analyzed" as const)
                  : ("Saved" as const),
        }))
      : snapshot.scenarios;
  const visibleRuns = view === "live-runs" ? active : completed;
  const showsRunSummary = view === "live-runs" || view === "results";
  const selectedRun = showsRunSummary ? visibleRuns.find(({ id }) => id === runId) : undefined;
  const selectedScenario = snapshot.scenarios.find(({ id }) => id === selectedRun?.scenarioId);

  return (
    <WorkspaceShell
      view={view}
      email={email}
      accountName={accountName}
      expiresAt={expiresAt}
      demo={snapshot.source === "demo"}
    >
      {message && (
        <div className="mb-3">
          <Notice tone="success">{message}</Notice>
        </div>
      )}
      {snapshot.source !== "unavailable" &&
        (view === "overview" || view === "live-runs" || view === "results") && (
          <ManagedRuns
            title={snapshot.source === "demo" ? "Your demo runs" : "Your analysis runs"}
            runs={
              view === "live-runs"
                ? managedRuns.filter(isActiveRun)
                : view === "results"
                  ? managedRuns.filter((item) => Boolean(item.result))
                  : managedRuns.slice(0, 5)
            }
          />
        )}
      {view === "overview" ? (
        <WorkspaceOverview
          firstName={firstName}
          snapshot={{ ...snapshot, runs, scenarios: visibleScenarios }}
          active={active}
          completed={completed}
          savedScenarios={savedScenarios}
        />
      ) : (
        <>
          <div className="desk-title">
            <h1>{section.label}</h1>
            <p>{section.description}</p>
          </div>
          {view === "scenarios" ? (
            <ScenarioSearch
              scenarios={snapshot.scenarios}
              runs={runs}
              available={snapshot.source !== "unavailable"}
            />
          ) : (
            <>
              {showsRunSummary && runId !== undefined && snapshot.source === "demo" && (
                <section id="run-summary" tabIndex={-1} className="desk-card desk-run-summary">
                  <h2>{selectedScenario?.title ?? "Run unavailable"}</h2>
                  {selectedRun && (
                    <span className="desk-status" data-status={selectedRun.status}>
                      {selectedRun.status}
                    </span>
                  )}
                  <p>{selectedRun?.summary ?? "Choose a run from the list below."}</p>
                </section>
              )}
              <RunList
                title={view === "live-runs" ? "Active analyses" : "Completed analyses"}
                runs={visibleRuns}
                snapshot={snapshot}
                empty={
                  view === "live-runs"
                    ? "There are no active analyses."
                    : "There are no completed analyses."
                }
              />
            </>
          )}
        </>
      )}
    </WorkspaceShell>
  );
}
