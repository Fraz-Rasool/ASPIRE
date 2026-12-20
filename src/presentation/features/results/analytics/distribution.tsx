"use client";

import { useEffect, useRef, useState } from "react";
import { useTheme } from "@/application/providers/theme";
import type { Analytics } from "@/domain/contracts/analytics";
import { DataTable } from "./table";

type Distribution = NonNullable<NonNullable<Analytics["simulation"]>["distribution"]>;
type Bin = { lower: number; upper: number; count: number };

function histogram(distribution: Distribution): Bin[] {
  if (distribution.kind === "bins") return distribution.bins;
  const min = Math.min(...distribution.samples);
  const max = Math.max(...distribution.samples);
  const width = (max - min) / 12 || 1;
  const size = max === min ? 1 : 12;
  const bins = Array.from({ length: size }, (_, index) => ({
    lower: min + index * width,
    upper: index === size - 1 && max !== min ? max : min + (index + 1) * width,
    count: 0,
  }));
  for (const value of distribution.samples)
    bins[Math.min(size - 1, Math.floor((value - min) / width))].count++;
  return bins;
}

export function DistributionExplorer({
  data,
  metric,
  unit,
  horizon,
}: {
  data: Distribution;
  metric: string;
  unit: string;
  horizon: string;
}) {
  const [open, setOpen] = useState(false);
  const [status, setStatus] = useState<"loading" | "ready" | "failed">("loading");
  const { resolvedTheme } = useTheme();
  const container = useRef<HTMLDivElement>(null);
  const bins = histogram(data);
  const summary = new Intl.NumberFormat("en", { maximumFractionDigits: 2 });
  const samples = bins.reduce((total, bin) => total + bin.count, 0);
  useEffect(() => {
    const node = container.current;
    if (!open || !node) return;
    let cancelled = false;
    let cleanup: (() => void) | undefined;
    setStatus("loading");
    void import("plotly.js-cartesian-dist-min")
      .then(async ({ default: plotly }) => {
        if (cancelled) return;
        const bins = histogram(data);
        const style = getComputedStyle(node);
        const token = (name: string) => `hsl(${style.getPropertyValue(name).trim()})`;
        const labels = bins.map(
          (item) =>
            `${item.lower.toLocaleString("en", { maximumFractionDigits: 2 })} to ${item.upper.toLocaleString("en", { maximumFractionDigits: 2 })} ${unit}`,
        );
        cleanup = () => plotly.purge(node);
        await plotly.newPlot(
          node,
          [
            {
              type: "bar",
              x: bins.map(({ lower, upper }) => (lower + upper) / 2),
              width: bins.map(({ lower, upper }) => upper - lower),
              y: bins.map(({ count }) => count),
              customdata: labels,
              hovertemplate: "%{customdata}<br>%{y} samples<extra></extra>",
              marker: { color: token("--chart-1"), line: { color: token("--surface"), width: 1 } },
            },
          ],
          {
            height: 310,
            margin: { t: 15, b: 65, l: 55, r: 15 },
            paper_bgcolor: "transparent",
            plot_bgcolor: "transparent",
            font: { color: token("--foreground"), family: getComputedStyle(node).fontFamily },
            xaxis: {
              title: { text: `${metric} (${unit})` },
              gridcolor: token("--border"),
              automargin: true,
            },
            yaxis: { title: { text: "Frequency" }, gridcolor: token("--border"), automargin: true },
            bargap: 0.03,
            dragmode: "zoom",
          },
          {
            responsive: true,
            displaylogo: false,
            modeBarButtonsToRemove: ["toImage", "lasso2d", "select2d"],
          },
        );
        if (!cancelled) setStatus("ready");
      })
      .catch(() => {
        if (!cancelled) setStatus("failed");
      });
    return () => {
      cancelled = true;
      cleanup?.();
    };
  }, [open, resolvedTheme, data, metric, unit]);
  return (
    <figure className="analytic-figure">
      <figcaption>Outcome distribution</figcaption>
      <p>
        {samples.toLocaleString("en")} samples · {horizon} · {unit}
      </p>
      <details onToggle={(event) => setOpen(event.currentTarget.open)}>
        <summary>Open interactive distribution</summary>
        {open && (
          <>
            {status === "loading" && <p role="status">Loading distribution chart…</p>}
            {status === "failed" && (
              <p role="status">
                The interactive chart is unavailable. The frequency table is still available.
              </p>
            )}
            <div
              ref={container}
              className="analytic-plot"
              aria-label={`${metric} frequency distribution`}
            />
          </>
        )}
      </details>
      <details>
        <summary>View frequencies as a table</summary>
        <DataTable
          headers={[`KPI interval (${unit})`, "Frequency"]}
          rows={bins.map(({ lower, upper, count }) => [
            `${summary.format(lower)} to ${summary.format(upper)}`,
            count,
          ])}
        />
      </details>
    </figure>
  );
}
