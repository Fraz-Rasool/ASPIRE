"use client";

import { ArrowUpRight, FileText, Search, X } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";
import { useHydrated } from "@/application/hooks/use-hydrated";
import type { WorkspaceRun, WorkspaceScenario } from "@/domain/contracts/workspace";
import { Button } from "@/presentation/components/ui/button";
import { Input } from "@/presentation/components/ui/input";
import { runHref } from "./workspace-links";

export function ScenarioSearch({
  scenarios,
  runs,
  available,
}: {
  scenarios: readonly WorkspaceScenario[];
  runs: readonly WorkspaceRun[];
  available: boolean;
}) {
  const [query, setQuery] = useState("");
  const hydrated = useHydrated();
  const searchInput = useRef<HTMLInputElement>(null);
  const terms = query.trim().toLowerCase().split(/\s+/);
  const matches = scenarios.filter(({ title, category, question, status }) => {
    const text = `${title} ${category} ${question} ${status}`.toLowerCase();
    return terms.every((term) => text.includes(term));
  });

  return (
    <section className="desk-card" aria-labelledby="scenario-title">
      <div className="desk-card-header">
        <div>
          <h2 id="scenario-title">Scenarios</h2>
          <p>Find decisions by name, topic or status.</p>
        </div>
        <span className="desk-icon">
          <FileText aria-hidden="true" size={19} />
        </span>
      </div>
      <div role="search" aria-label="Scenarios" className="relative mb-3">
        <Search
          className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
          aria-hidden="true"
        />
        <Input
          ref={searchInput}
          type="text"
          aria-label="Search scenarios"
          placeholder="Search scenarios"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          disabled={!available || !hydrated}
          autoComplete="off"
          className="min-h-10 pl-9 pr-12 text-sm"
        />
        {query && (
          <Button
            size="icon"
            variant="ghost"
            aria-label="Clear search"
            className="absolute right-0 top-0"
            onClick={() => {
              searchInput.current?.focus();
              setQuery("");
            }}
          >
            <X aria-hidden="true" className="size-4" />
          </Button>
        )}
      </div>
      {!available ? (
        <p className="desk-empty">
          Scenario data is unavailable while the business service is disconnected.
        </p>
      ) : (
        <>
          <p role="status" className={matches.length ? "sr-only" : "desk-empty"}>
            {matches.length ? `${matches.length} scenarios found.` : "No matching scenarios."}
          </p>
          <ul className="desk-list">
            {matches.map((scenario) => {
              const run = runs.find(({ scenarioId }) => scenarioId === scenario.id);
              return (
                <li key={scenario.id} className="desk-row">
                  <div className="min-w-0 flex-1 basis-56">
                    <h3>{scenario.title}</h3>
                    <p>{scenario.category}</p>
                    <p className="mt-1">{scenario.question}</p>
                  </div>
                  <div className="flex shrink-0 flex-wrap items-center gap-2">
                    <span className="desk-status" data-status={scenario.status}>
                      {scenario.status}
                    </span>
                    {run && (
                      <Link
                        className="desk-icon-link"
                        href={runHref(run)}
                        aria-label={`Open run for ${scenario.title}`}
                      >
                        <ArrowUpRight aria-hidden="true" size={17} />
                      </Link>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        </>
      )}
    </section>
  );
}
