"use client";

import Link from "next/link";
import { useState } from "react";
import { useHydrated } from "@/application/hooks/use-hydrated";
import type { RunLink } from "@/domain/contracts/analysis";
import { stateLabel } from "@/presentation/features/live-analysis/run-panels";
import type { Scenario } from "@/domain/schemas/scenario";
import { Input } from "@/presentation/components/ui/input";
import { ScenarioActions } from "./scenario-actions";

export function ScenarioList({
  scenarios,
  runs,
  permanentDelete,
}: {
  scenarios: readonly Scenario[];
  runs: readonly RunLink[];
  permanentDelete: boolean;
}) {
  const hydrated = useHydrated();
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("All");
  const [sort, setSort] = useState("Updated");
  const matches = scenarios
    .filter(
      (scenario) =>
        (filter === "All" || filter === scenario.status) &&
        (scenario.title || "Untitled draft").toLowerCase().includes(query.trim().toLowerCase()),
    )
    .sort((a, b) =>
      sort === "Title"
        ? a.title.localeCompare(b.title)
        : sort === "Created"
          ? b.createdAt.localeCompare(a.createdAt)
          : b.updatedAt.localeCompare(a.updatedAt),
    );

  return (
    <section className="desk-card">
      <div className="mb-4 flex flex-wrap items-end gap-2">
        <label className="grid min-w-0 flex-1 gap-1 text-sm font-medium">
          Search scenario titles
          <Input
            disabled={!hydrated}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            className="min-h-10 text-sm"
          />
        </label>
        <div className="grid gap-1 text-sm">
          <label htmlFor="scenario-status-filter">Status</label>
          <select
            id="scenario-status-filter"
            disabled={!hydrated}
            className="min-h-10 rounded-lg border border-input bg-surface px-2"
            value={filter}
            onChange={(event) => setFilter(event.target.value)}
          >
            <option>All</option>
            <option>Draft</option>
            <option>Saved</option>
          </select>
        </div>
        <div className="grid gap-1 text-sm">
          <label htmlFor="scenario-sort-order">Sort by</label>
          <select
            id="scenario-sort-order"
            disabled={!hydrated}
            className="min-h-10 rounded-lg border border-input bg-surface px-2"
            value={sort}
            onChange={(event) => setSort(event.target.value)}
          >
            <option>Updated</option>
            <option>Created</option>
            <option>Title</option>
          </select>
        </div>
      </div>
      {matches.length ? (
        <ul className="desk-list scenario-records">
          {matches.map((scenario) => {
            const latest = runs.find((run) => run.scenarioId === scenario.id);
            return (
              <li key={scenario.id} className="grid gap-3 py-3 lg:grid-cols-[minmax(0,1fr)_auto]">
                <div className="min-w-0">
                  <Link
                    href={`/scenarios/${scenario.id}`}
                    className="break-words font-semibold text-primary hover:underline"
                  >
                    {scenario.title || "Untitled draft"}
                  </Link>
                  <span data-status={scenario.status} className="desk-status ml-2">
                    {scenario.status}
                  </span>
                  <p className="my-1 line-clamp-2 break-words">
                    {scenario.description || "No description yet."}
                  </p>
                  <p>
                    Updated{" "}
                    <time dateTime={scenario.updatedAt}>{scenario.updatedAt.slice(0, 10)}</time>
                  </p>
                </div>
                {latest && <p>Latest run · {stateLabel[latest.status]}</p>}
                <ScenarioActions
                  scenario={scenario}
                  latestRun={latest}
                  permanentDelete={permanentDelete}
                />
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="desk-empty" role="status">
          No scenarios match your search.
        </p>
      )}
    </section>
  );
}
