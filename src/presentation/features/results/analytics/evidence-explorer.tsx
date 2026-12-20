"use client";

import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import { roles } from "@/domain/contracts/analysis";
import type { Analytics } from "@/domain/contracts/analytics";
import type { AnalysisResult } from "@/domain/contracts/result";
import { Input } from "@/presentation/components/ui/input";
import { Button } from "@/presentation/components/ui/button";
import { ComparisonChart } from "./charts";

const defaultFilters = {
  query: "",
  source: "",
  agent: "",
  kind: "",
  domain: "",
  date: "",
  collection: "",
  relevance: "",
  order: "supplied",
};
const dateOptions = {
  publicationDate: "Publication date",
  collectedDate: "Collection date",
  relevance: "Relevance",
  supplied: "Supplied order",
};
type Source = AnalysisResult["evidence"]["sources"][number];
const unique = (values: (string | undefined)[]) =>
  [...new Set(values.filter((value): value is string => Boolean(value)))].sort();
const domain = (item: Source) => (item.url ? new URL(item.url).hostname : undefined);

export function EvidenceExplorer({
  sources,
  chunks,
}: {
  sources: Source[];
  chunks?: Analytics["evidence"];
}) {
  const [filters, setFilters] = useState(defaultFilters);
  const [target, setTarget] = useState("");
  const query = filters.query.trim().toLowerCase();
  useEffect(() => {
    function gotoCitation() {
      const id = location.hash.slice(1);
      if (!/^evidence-[a-z0-9_-]+$/i.test(id)) return;
      setFilters(defaultFilters);
      setTarget(id);
    }
    gotoCitation();
    window.addEventListener("hashchange", gotoCitation);
    return () => window.removeEventListener("hashchange", gotoCitation);
  }, []);
  useEffect(() => {
    if (!target) return;
    const element = document.getElementById(target);
    element?.scrollIntoView({ block: "start" });
    element?.focus({ preventScroll: true });
  }, [target]);
  const kindOptions = unique((chunks ?? []).map((item) => item.kind));
  const domains = unique(sources.map(domain));
  const typedChunks = (chunks ?? []).filter((item) => item.kind).length > 0;
  const hasAgent = chunks?.some((item) => item.agents?.length);
  const filtersActive = filters.agent || filters.kind;
  const visible = sources
    .flatMap((source) => {
      if (
        (filters.source && filters.source !== source.id) ||
        (filters.domain && filters.domain !== domain(source)) ||
        (filters.date && (!source.publicationDate || source.publicationDate < filters.date)) ||
        (filters.collection && (!source.collectedDate || source.collectedDate < filters.collection))
      )
        return [];
      const sourceMatch = `${source.title} ${source.excerpt ?? ""}`.toLowerCase().includes(query);
      const available = (chunks ?? []).filter((item) => item.sourceId === source.id);
      const matches = available.filter(
        (item) =>
          (!query || sourceMatch || item.excerpt.toLowerCase().includes(query)) &&
          (!filters.agent || item.agents?.some((role) => role === filters.agent)) &&
          (!filters.kind || item.kind === filters.kind) &&
          (!filters.relevance ||
            (item.relevance !== undefined && item.relevance >= Number(filters.relevance))),
      );
      if (
        matches.length ||
        (sourceMatch &&
          !filtersActive &&
          (!filters.relevance ||
            (source.relevance !== undefined && source.relevance >= Number(filters.relevance))) &&
          (!available.length || !filters.relevance))
      )
        return [{ source, matches }];
      return [];
    })
    .sort((a, b) => {
      if (filters.order === "relevance")
        return (b.source.relevance ?? -1) - (a.source.relevance ?? -1);
      if (filters.order === "publicationDate" || filters.order === "collectedDate")
        return (b.source[filters.order] ?? "").localeCompare(a.source[filters.order] ?? "");
      return 0;
    });
  const set = (key: keyof typeof filters, value: string) => {
    setTarget("");
    setFilters((current) => ({ ...current, [key]: value }));
  };
  const toggle = (
    key: keyof typeof filters,
    title: string,
    options: { id: string; label: string }[],
    all: string,
  ) => (
    <label>
      {title}
      <select value={filters[key]} onChange={(event) => set(key, event.target.value)}>
        {all && <option value="">{all}</option>}
        {options.map(({ id, label }) => (
          <option key={id} value={id}>
            {label}
          </option>
        ))}
      </select>
    </label>
  );
  return (
    <section className="result-panel">
      <h2>Evidence explorer</h2>
      {sources.length === 0 ? (
        <p>No source records are available for this run.</p>
      ) : (
        <>
          {sources.some((source) => source.relevance !== undefined) && (
            <details className="result-disclosure">
              <summary>Compare source relevance</summary>
              <ComparisonChart
                title="Relevance of the displayed sources"
                scale={[0, 1]}
                rows={visible
                  .slice(0, 12)
                  .map(({ source }) => ({ name: source.title, value: source.relevance ?? null }))}
              />
              {visible.length > 12 && (
                <p className="result-footnote">
                  First 12 displayed sources. Use the explorer to review the remaining values.
                </p>
              )}
            </details>
          )}
          <div className="analytic-filters">
            <label className="analytic-search">
              Search evidence
              <span>
                <Search size={16} aria-hidden="true" />
                <Input
                  value={filters.query}
                  onChange={(event) => set("query", event.target.value)}
                  placeholder="Source title or excerpt"
                />
              </span>
            </label>
            {toggle(
              "source",
              "Source",
              sources.map(({ id, title }) => ({ id, label: title })),
              "All sources",
            )}
            {hasAgent &&
              toggle(
                "agent",
                "Associated agent",
                roles.map(({ id, name }) => ({ id, label: name })),
                "All agents",
              )}
            {typedChunks &&
              toggle(
                "kind",
                "Source type",
                kindOptions.map((name) => ({ id: name, label: name })),
                "All types",
              )}
            {domains.length > 0 &&
              toggle(
                "domain",
                "Domain",
                domains.map((name) => ({ id: name, label: name })),
                "All domains",
              )}
            {(sources.some((item) => item.relevance !== undefined) ||
              chunks?.some((item) => item.relevance !== undefined)) &&
              toggle(
                "relevance",
                "Minimum displayed relevance",
                ["0.5", "0.7", "0.9"].map((id) => ({ id, label: id })),
                "Any relevance",
              )}
            {sources.some((item) => item.publicationDate) && (
              <label>
                Published on or after
                <input
                  type="date"
                  value={filters.date}
                  onChange={(event) => set("date", event.target.value)}
                />
              </label>
            )}
            {sources.some((item) => item.collectedDate) && (
              <label>
                Collected on or after
                <input
                  type="date"
                  value={filters.collection}
                  onChange={(event) => set("collection", event.target.value)}
                />
              </label>
            )}
            {toggle(
              "order",
              "Sort evidence",
              Object.entries(dateOptions)
                .filter(
                  ([key]) =>
                    key === "supplied" ||
                    sources.some((item) => item[key as keyof Source] !== undefined),
                )
                .map(([id, label]) => ({ id, label })),
              "",
            )}
            <Button
              variant="outline"
              size="small"
              onClick={() => {
                setFilters(defaultFilters);
                setTarget("");
              }}
            >
              Clear filters
            </Button>
          </div>
          <p role="status">
            {visible.length} of {sources.length} sources shown. Display filters leave the stored
            analysis unchanged.
          </p>
          {visible.length ? (
            <ul className="analytic-source-list">
              {visible.map(({ source, matches }) => (
                <li
                  key={source.id}
                  id={`evidence-${source.id}`}
                  tabIndex={-1}
                  className="analytic-source"
                >
                  <h3>{source.title}</h3>
                  <p className="result-footnote">
                    Published {source.publicationDate ?? "date unavailable"} · Collected{" "}
                    {source.collectedDate ?? "date unavailable"}
                    {domain(source) && ` · ${domain(source)}`}
                  </p>
                  {source.relevance !== undefined && (
                    <p>
                      Source relevance <strong>{source.relevance} / 1</strong>
                    </p>
                  )}
                  {source.url && (
                    <a className="result-inline" href={source.url}>
                      Open original source
                    </a>
                  )}
                  {matches.length ? (
                    <details open={target === `evidence-${source.id}` ? true : undefined}>
                      <summary>
                        {matches.length} {matches.length === 1 ? "excerpt" : "excerpts"}
                      </summary>
                      <ul className="analytic-list">
                        {matches.map((chunk) => (
                          <li key={chunk.id}>
                            <blockquote>{chunk.excerpt}</blockquote>
                            {chunk.relevance !== undefined && (
                              <p className="result-footnote">
                                Chunk relevance {chunk.relevance} / 1
                              </p>
                            )}
                            {chunk.agents?.length ? (
                              <p className="result-footnote">
                                Used by{" "}
                                {chunk.agents
                                  .map((id) => roles.find((role) => role.id === id)?.name)
                                  .join(", ")}
                              </p>
                            ) : null}
                            {chunk.claims?.length ? (
                              <ul className="list-disc pl-4">
                                {chunk.claims.map((claim, index) => (
                                  <li key={index}>{claim}</li>
                                ))}
                              </ul>
                            ) : null}
                          </li>
                        ))}
                      </ul>
                    </details>
                  ) : source.excerpt ? (
                    <blockquote>{source.excerpt}</blockquote>
                  ) : (
                    <p>No excerpt was supplied.</p>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <p>No evidence matches these filters.</p>
          )}
        </>
      )}
    </section>
  );
}
