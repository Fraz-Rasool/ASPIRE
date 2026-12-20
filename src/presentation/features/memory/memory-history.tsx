"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowUpRight, History, Search } from "lucide-react";
import { failureMessage, isActiveRun } from "@/domain/contracts/analysis";
import {
  filterHistory,
  historyDefaults,
  historyLabels,
  historyStatuses,
  type HistoryFilters,
  type HistoryRun,
} from "@/domain/contracts/history";
import { Button } from "@/presentation/components/ui/button";
import { Input } from "@/presentation/components/ui/input";
import { Notice } from "@/presentation/components/feedback/notice";
import { ExportReport } from "@/presentation/features/results/export-report";
import { RefreshActiveRuns } from "@/presentation/features/live-analysis/refresh-active-runs";
import "./memory.css";

const date = new Intl.DateTimeFormat("en", {
  year: "numeric",
  month: "short",
  day: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  timeZone: "UTC",
});
const percent = new Intl.NumberFormat("en", { style: "percent", maximumFractionDigits: 2 });
const size = 10;

export function MemoryHistory({
  history,
  scenarios,
  demo = true,
}: {
  history: HistoryRun[] | null;
  scenarios: string[];
  demo?: boolean;
}) {
  const [filters, update] = useState(historyDefaults);
  const [page, setPage] = useState(1);
  const change = (key: keyof HistoryFilters, value: string) => {
    update((previous) => ({ ...previous, [key]: value }));
    setPage(1);
  };
  const matches = filterHistory(history ?? [], filters);
  const pages = Math.max(1, Math.ceil(matches.length / size));
  const selected = Math.min(page, pages);
  const active = history?.filter(isActiveRun).length ?? 0;
  const completed = history?.filter((row) => row.status === "completed").length ?? 0;
  const rangeError = Boolean(filters.from && filters.to && filters.from > filters.to);
  return (
    <div className="memory-view">
      <header className="memory-heading">
        <div className="memory-icon">
          <History aria-hidden="true" size={23} />
        </div>
        <div>
          <h1>Memory</h1>
          <p>Find your analysis runs and reopen the decisions they evaluated.</p>
        </div>
      </header>
      {!history ? (
        <Notice>
          Analysis history is unavailable until the hosted business service is connected.
        </Notice>
      ) : (
        <>
          {active > 0 && <RefreshActiveRuns />}
          <p className="text-sm text-muted-foreground">
            {demo ? "Demo history stays on this local server until it restarts. " : ""}Dates are
            shown in UTC.
          </p>
          <dl className="memory-stats">
            <div>
              <dt>Total runs</dt>
              <dd>{history.length}</dd>
            </div>
            <div>
              <dt>Completed</dt>
              <dd>{completed}</dd>
            </div>
            <div>
              <dt>In progress</dt>
              <dd>{active}</dd>
            </div>
            <div>
              <dt>Failed or cancelled</dt>
              <dd>{history.length - completed - active}</dd>
            </div>
          </dl>
          {history.length ? (
            <section className="desk-card grid gap-3" aria-labelledby="memory-list">
              <h2 id="memory-list">Analysis history</h2>
              <div className="memory-filters">
                <label className="memory-search">
                  Search history
                  <span>
                    <Search size={16} aria-hidden="true" />
                    <Input
                      value={filters.query}
                      onChange={(event) => change("query", event.target.value)}
                      placeholder="Scenario title or run reference"
                    />
                  </span>
                </label>
                <label>
                  Status
                  <select
                    value={filters.status}
                    onChange={(event) => change("status", event.target.value)}
                  >
                    <option value="">All statuses</option>
                    {historyStatuses.map((status) => (
                      <option key={status} value={status}>
                        {historyLabels[status]}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Sort by
                  <select
                    value={filters.order}
                    onChange={(event) => change("order", event.target.value)}
                  >
                    <option value="newest">Newest first</option>
                    <option value="oldest">Oldest first</option>
                    <option value="confidence">Highest confidence</option>
                  </select>
                </label>
                <label>
                  From date
                  <input
                    type="date"
                    value={filters.from}
                    aria-invalid={rangeError}
                    aria-describedby={rangeError ? "memory-date-error" : undefined}
                    onChange={(event) => change("from", event.target.value)}
                  />
                </label>
                <label>
                  Through date
                  <input
                    type="date"
                    value={filters.to}
                    aria-invalid={rangeError}
                    aria-describedby={rangeError ? "memory-date-error" : undefined}
                    onChange={(event) => change("to", event.target.value)}
                  />
                </label>
                <Button
                  size="small"
                  variant="outline"
                  className="justify-self-start"
                  onClick={() => {
                    update(historyDefaults);
                    setPage(1);
                  }}
                >
                  Clear filters
                </Button>
              </div>
              {rangeError && (
                <p id="memory-date-error" role="alert" className="text-sm text-destructive">
                  Choose an end date on or after the start date.
                </p>
              )}
              <p role="status" className="text-sm text-muted-foreground">
                {matches.length} {matches.length === 1 ? "run" : "runs"} found
              </p>
              {matches.length ? (
                <ul className="memory-list">
                  {matches.slice((selected - 1) * size, selected * size).map((row) => {
                    const target = `/runs/${row.runId}/${isActiveRun(row) ? "live" : "results"}`;
                    const linked = scenarios.includes(row.scenarioId);
                    return (
                      <li key={row.runId} className="memory-record">
                        <div className="memory-label">
                          <h3>{row.title}</h3>
                          <p>
                            Run {row.runId.slice(0, 8)} ·{" "}
                            <time dateTime={row.createdAt}>
                              {date.format(new Date(row.createdAt))}
                            </time>
                          </p>
                          {row.fixture && <p>Development fixture</p>}
                          {row.status === "failed" && <p>{failureMessage(row.failure)}</p>}
                        </div>
                        <dl className="memory-metrics">
                          <div>
                            <dt>Status</dt>
                            <dd>
                              <span className="memory-status" data-status={row.status}>
                                {historyLabels[row.status]}
                              </span>
                            </dd>
                          </div>
                          <div>
                            <dt>Confidence</dt>
                            <dd>
                              {row.result ? percent.format(row.result.confidence) : "Unavailable"}
                            </dd>
                          </div>
                          {row.result && (
                            <div>
                              <dt>Trend · risk</dt>
                              <dd>
                                {row.result.trend} · {row.result.risk}
                              </dd>
                            </div>
                          )}
                        </dl>
                        <div className="memory-actions">
                          <Button asChild size="small" variant="outline">
                            <Link href={target} prefetch={false}>
                              {row.status === "completed"
                                ? "View results"
                                : isActiveRun(row)
                                  ? "Resume analysis"
                                  : "View run"}{" "}
                              <ArrowUpRight size={14} aria-hidden="true" />
                            </Link>
                          </Button>
                          {row.result?.exportable && row.finishedAt && (
                            <ExportReport
                              runId={row.runId}
                              title={row.title}
                              completedAt={row.finishedAt}
                              limited={row.result.limitedEvidence}
                              available
                              demo={demo || row.fixture === true}
                            />
                          )}
                          {linked && (
                            <Link
                              className="text-sm text-primary underline"
                              href={`/scenarios/${row.scenarioId}`}
                              prefetch={false}
                            >
                              {row.fixture && <p>Development fixture</p>}
                              {row.status === "failed" ? "Open scenario to retry" : "View scenario"}
                            </Link>
                          )}
                        </div>
                      </li>
                    );
                  })}
                </ul>
              ) : (
                <p>No runs match these filters.</p>
              )}
              {pages > 1 && (
                <nav aria-label="History pages" className="flex flex-wrap items-center gap-2">
                  <Button
                    variant="outline"
                    size="small"
                    disabled={selected === 1}
                    onClick={() => setPage(selected - 1)}
                  >
                    Previous
                  </Button>
                  <span className="text-sm">
                    Page {selected} of {pages}
                  </span>
                  <Button
                    variant="outline"
                    size="small"
                    disabled={selected === pages}
                    onClick={() => setPage(selected + 1)}
                  >
                    Next
                  </Button>
                </nav>
              )}
            </section>
          ) : (
            <section className="desk-card grid justify-items-start gap-3">
              <h2>No analyses yet</h2>
              <p>Start from a saved scenario to build your history.</p>
              <Button asChild>
                <Link href="/scenarios">Open scenarios</Link>
              </Button>
            </section>
          )}
        </>
      )}
    </div>
  );
}
