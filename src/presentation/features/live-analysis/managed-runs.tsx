import Link from "next/link";
import { RefreshActiveRuns } from "./refresh-active-runs";
import { isActiveRun, type RunLink } from "@/domain/contracts/analysis";

const statuses = {
  queued: "Queued",
  running: "In progress",
  completed: "Completed",
  failed: "Failed",
  cancelled: "Cancelled",
};

export function ManagedRuns({ runs, title }: { runs: readonly RunLink[]; title: string }) {
  const active = runs.filter(isActiveRun).length;
  const complete = runs.filter((item) => Boolean(item.result)).length;
  return (
    <section className="desk-card my-4">
      {active > 0 && <RefreshActiveRuns />}
      <div className="desk-card-header">
        <div>
          <h2>{title}</h2>
          {runs.length > 0 && (
            <p>
              {active} active · {complete} complete
            </p>
          )}
        </div>
      </div>
      {runs.length ? (
        <ul className="desk-list">
          {runs.map((run) => (
            <li className="desk-row" key={run.runId}>
              <div>
                <h3>{run.title}</h3>
                <p>
                  {statuses[run.status]} · {run.createdAt.slice(0, 10)}
                  {run.fixture && " · Development fixture"}
                </p>
              </div>
              <Link
                className="text-sm font-semibold text-primary underline"
                href={`/runs/${run.runId}/${run.result ? "results" : "live"}`}
              >
                {run.result ? "View results" : isActiveRun(run) ? "Resume analysis" : "View run"}
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p>No analysis runs to show.</p>
      )}
    </section>
  );
}
