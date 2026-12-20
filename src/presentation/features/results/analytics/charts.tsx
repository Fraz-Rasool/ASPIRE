"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { Analytics } from "@/domain/contracts/analytics";
import { DataTable } from "./table";

type Row = { name: string; value: number | null; initial?: number | null };
const color = "hsl(var(--chart-1))";
const second = "hsl(var(--agent-finance))";
const axis = "hsl(var(--muted-foreground))";
const grid = "hsl(var(--border))";
const tooltip = {
  background: "hsl(var(--surface))",
  borderColor: grid,
  color: "hsl(var(--foreground))",
};
const format = (value: number | null | undefined, unit: string) =>
  value == null
    ? "Unavailable"
    : `${new Intl.NumberFormat("en", { maximumFractionDigits: 6 }).format(value)}${unit === "%" ? "%" : unit ? ` ${unit}` : ""}`;

export function ComparisonChart({
  title,
  rows,
  unit = "",
  scale,
  compare = false,
}: {
  title: string;
  rows: Row[];
  unit?: string;
  scale: [number, number];
  compare?: boolean;
}) {
  return (
    <figure className="analytic-figure">
      <figcaption>{title}</figcaption>
      <div className="analytic-chart">
        <ResponsiveContainer width="100%" height={Math.max(180, rows.length * 50 + 40)}>
          <BarChart
            data={rows}
            layout="vertical"
            margin={{ left: 0, right: 18 }}
            aria-label={title}
          >
            <CartesianGrid strokeDasharray="3 4" stroke={grid} horizontal={false} />
            <XAxis
              type="number"
              domain={scale}
              tick={{ fill: axis, fontSize: 12 }}
              unit={unit === "%" ? "%" : undefined}
            />
            <YAxis type="category" dataKey="name" width={100} tick={{ fill: axis, fontSize: 11 }} />
            <Tooltip
              contentStyle={tooltip}
              itemStyle={{ color: "hsl(var(--foreground))" }}
              cursor={false}
            />
            {scale[0] < 0 && <ReferenceLine x={0} stroke={axis} />}
            {compare && (
              <Bar name="Initial" dataKey="initial" fill={second} isAnimationActive={false} />
            )}
            <Bar
              name={compare ? "Final" : "Value"}
              dataKey="value"
              fill={color}
              isAnimationActive={false}
              radius={3}
            />
            {compare && <Legend />}
          </BarChart>
        </ResponsiveContainer>
      </div>
      <details>
        <summary>View values as a table</summary>
        <DataTable
          headers={compare ? ["Item", "Initial", "Final"] : ["Item", "Value"]}
          rows={rows.map(({ name, value, initial }) =>
            compare
              ? [name, format(initial, unit), format(value, unit)]
              : [name, format(value, unit)],
          )}
        />
      </details>
    </figure>
  );
}

export function TrendChart({ trend }: { trend: NonNullable<Analytics["trend"]> }) {
  const hasForecast = trend.observations.some(({ forecast }) => forecast != null);
  return (
    <figure className="analytic-figure">
      <figcaption>
        {trend.metric} · {trend.unit}
      </figcaption>
      <div className="analytic-chart">
        <ResponsiveContainer width="100%" height={265}>
          <LineChart data={trend.observations} margin={{ right: 17 }} aria-label={trend.metric}>
            <CartesianGrid strokeDasharray="3 4" stroke={grid} />
            <XAxis
              dataKey="date"
              padding={{ left: 20, right: 22 }}
              tickFormatter={(date: string) => date.slice(0, 7)}
              minTickGap={20}
              tick={{ fill: axis, fontSize: 12 }}
            />
            <YAxis tick={{ fill: axis, fontSize: 12 }} width={48} />
            <Tooltip contentStyle={tooltip} itemStyle={{ color: "hsl(var(--foreground))" }} />
            <Line
              name="Observed"
              dataKey="observed"
              stroke={color}
              strokeWidth={2}
              connectNulls={false}
              isAnimationActive={false}
            />
            {hasForecast && (
              <Line
                name="Forecast"
                dataKey="forecast"
                stroke={second}
                strokeDasharray="6 4"
                isAnimationActive={false}
              />
            )}
            {hasForecast && <Legend />}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <details>
        <summary>View observations as a table</summary>
        <DataTable
          headers={hasForecast ? ["Date", "Observed", "Forecast"] : ["Date", "Observed"]}
          rows={trend.observations.map(({ date, observed, forecast }) =>
            hasForecast
              ? [date, format(observed, trend.unit), format(forecast, trend.unit)]
              : [date, format(observed, trend.unit)],
          )}
        />
      </details>
    </figure>
  );
}
