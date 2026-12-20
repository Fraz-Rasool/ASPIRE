import "server-only";
import PDFDocument from "pdfkit";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import type { AnalysisResult } from "@/domain/contracts/result";
import { riskTypes } from "@/domain/contracts/result";
import { roles } from "@/domain/contracts/analysis";
import { contextLabel, displayContextValue } from "@/domain/schemas/scenario-catalogue";

const primary = "#4224a9";
const ink = "#201638";
const muted = "#564d69";
const fraction = new Intl.NumberFormat("en", { style: "percent", maximumFractionDigits: 2 });
const number = new Intl.NumberFormat("en", { maximumFractionDigits: 8 });
const format = (value: number) => number.format(value);
const pct = (value: number) => fraction.format(value);

type TrendDetail = NonNullable<NonNullable<AnalysisResult["analytics"]>["trend"]>;

function drawTrend(pdf: PDFKit.PDFDocument, observations: TrendDetail["observations"]) {
  if (observations.every(({ observed }) => observed === null)) return;
  const values = observations.flatMap(({ observed, forecast }) =>
    [observed, forecast].filter((value): value is number => value != null),
  );
  const low = Math.min(...values);
  const high = Math.max(...values);
  if (pdf.y + 127 > pdf.page.height - pdf.page.margins.bottom) pdf.addPage();

  const top = pdf.y + 13;
  const left = pdf.page.margins.left + 61;
  const right = pdf.page.width - pdf.page.margins.right - 3;
  const bottom = top + 61;
  const start = Date.parse(observations[0].date);
  const end = Date.parse(observations[observations.length - 1].date);
  const scale = Math.max(Math.abs(low), Math.abs(high)) || 1;
  const position = (value: number) =>
    high === low
      ? (top + bottom) / 2
      : bottom - ((value / scale - low / scale) / (high / scale - low / scale)) * (bottom - top);

  pdf.save().lineWidth(0.7).strokeColor("#d8cfe8");
  pdf.moveTo(left, top).lineTo(left, bottom).lineTo(right, bottom).stroke();
  const series = [
    { key: "observed", color: primary },
    { key: "forecast", color: "#a24625" },
  ] as const;
  for (const { key, color } of series) {
    pdf.strokeColor(color).fillColor(color).lineWidth(1.3);
    let previous: { x: number; y: number } | undefined;
    for (const item of observations) {
      const value = item[key];
      if (value == null) {
        previous = undefined;
        continue;
      }
      const x =
        start === end
          ? (left + right) / 2
          : left + ((Date.parse(item.date) - start) / (end - start)) * (right - left);
      const y = position(value);
      if (previous) {
        if (key === "forecast") pdf.dash(3, { space: 2 });
        pdf.moveTo(previous.x, previous.y).lineTo(x, y).stroke().undash();
      }
      pdf.circle(x, y, 2).fill();
      previous = { x, y };
    }
  }
  pdf.restore().fontSize(8).fillColor(muted);
  for (const value of new Set([low, high])) {
    pdf.text(format(value), left - 58, position(value) - 4, {
      width: 51,
      align: "right",
      lineBreak: false,
      ellipsis: true,
    });
  }
  pdf.text(observations[0].date, left, bottom + 6, { lineBreak: false });
  if (start !== end) {
    const endLabel = observations[observations.length - 1].date;
    pdf.text(endLabel, right - pdf.widthOfString(endLabel), bottom + 6, { lineBreak: false });
  }
  pdf.fillColor(primary).text("Observed", left, bottom + 21, { lineBreak: false });
  if (observations.some(({ forecast }) => forecast != null))
    pdf
      .fillColor("#a24625")
      .text("Forecast (dashed)", left + 55, bottom + 21, { lineBreak: false });
  pdf.x = pdf.page.margins.left;
  pdf.y = bottom + 37;
}

export async function renderDemoReport(result: AnalysisResult) {
  if (result.source !== "demo" || !result.scenario) throw new Error("Example result required");
  const font = await readFile(
    join(process.cwd(), "node_modules/@fontsource/inter/files/inter-latin-400-normal.woff"),
  );
  const pdf = new PDFDocument({
    size: "A4",
    margins: { top: 52, bottom: 56, left: 48, right: 48 },
    bufferPages: true,
    info: {
      Title: "ASPIRE analysis report",
      Author: "ASPIRE",
      Subject: "Synthetic development example",
    },
  });
  const document = new Promise<Buffer>((resolve, reject) => {
    const chunks: Buffer[] = [];
    pdf.on("data", (chunk: Buffer) => chunks.push(chunk));
    pdf.once("error", reject);
    pdf.once("end", () => resolve(Buffer.concat(chunks)));
  });
  pdf.registerFont("Inter", font);
  const body = (text: string, options?: PDFKit.Mixins.TextOptions) => {
    pdf
      .font("Inter")
      .fontSize(10)
      .fillColor(ink)
      .text(text, { lineGap: 3, ...options })
      .moveDown(0.5);
  };
  const section = (title: string) => {
    if (pdf.y > pdf.page.height - pdf.page.margins.bottom - 55) pdf.addPage();
    pdf.moveDown(0.6).font("Inter").fontSize(16).fillColor(primary).text(title).moveDown(0.4);
  };
  const bulleted = (items?: string[]) => items?.forEach((item) => body(`• ${item}`));
  const cite = (refs?: string[]) => {
    if (!refs?.length) return;
    const titles = result.evidence.sources
      .filter(({ id }) => refs.includes(id))
      .map(({ title }) => title);
    if (titles.length) body(`Evidence: ${titles.join("; ")}`);
  };
  const bar = (label: string, value: number, display: string) => {
    if (pdf.y > pdf.page.height - pdf.page.margins.bottom - 35) pdf.addPage();
    body(`${label}  •  ${display}`);
    const x = pdf.page.margins.left;
    const y = pdf.y;
    const width = pdf.page.width - x - pdf.page.margins.right;
    pdf.rect(x, y, width, 4).fill("#e8e2f4");
    if (value > 0) pdf.rect(x, y, width * value, 4).fill(primary);
    pdf.y = y + 14;
  };

  pdf
    .font("Inter")
    .fontSize(12)
    .fillColor(primary)
    .text("ASPIRE  /  DECISION INTELLIGENCE")
    .moveDown(0.8);
  pdf.fontSize(30).fillColor(ink).text("Analysis report").moveDown(0.25);
  pdf.fontSize(15).text(result.scenario.title).moveDown(0.6);
  body(`Example report · Synthetic development analysis`);
  body(
    `Run ${result.runId} · Completed ${result.completedAt.replace("T", " ").replace(/\.\d+Z$|Z$/, " UTC")}`,
  );
  section("Executive summary");
  body(result.recommendation.decision);
  body(
    `Decision confidence ${pct(result.confidence.score)} · Market trend ${result.trend.label} · Overall risk ${result.risk.level} (${format(result.risk.score)}/100)`,
  );
  if (result.evidence.limited)
    body("Limited evidence · Fewer than three relevant chunks. Confidence is capped at 60%.");
  body(result.reasoning.summary);
  if (result.recommendation.summary !== result.reasoning.summary)
    body(result.recommendation.summary);
  cite(result.recommendation.sources);
  bulleted(result.recommendation.conditions);
  bulleted(result.recommendation.nextSteps);

  section("Business scenario");
  body(result.scenario.description);
  for (const group of ["assumptions", "constraints"] as const) {
    body(
      group === "assumptions"
        ? "Assumptions at the time of analysis"
        : "Constraints at the time of analysis",
    );
    if (!result.scenario[group].length) body("None recorded.");
    result.scenario[group].forEach(({ kind, value }) =>
      body(`${contextLabel(group, kind)} · ${displayContextValue(group, kind, value)}`),
    );
  }

  section("Multi-agent intelligence");
  for (const role of roles) {
    const agent = result.agents.find(({ role: id }) => id === role.id);
    if (!agent) continue;
    body(`${role.name} · ${agent.summary}`);
    if (agent.concern) body(`Concern · ${agent.concern}`);
    cite(agent.sources);
  }
  body(`Consensus · ${result.consensus.rounds} debate rounds · ${result.consensus.summary}`);
  if (result.consensus.agreement !== undefined)
    body(`Agent agreement ${pct(result.consensus.agreement)}`);
  bulleted(result.consensus.disagreements);

  section("Market trend");
  body(`${result.trend.label} · Prediction score ${format(result.trend.score)} / 1`);
  body(result.trend.summary);
  cite(result.trend.sources);
  const trend = result.analytics?.trend;
  if (trend) {
    body(`${trend.metric} · ${trend.unit} · Dated observations`);
    drawTrend(pdf, trend.observations);
    for (const item of trend.observations) {
      body(
        `${item.date} · ${item.observed === null ? "Observation unavailable" : `${format(item.observed)} ${trend.unit}`}${item.forecast == null ? "" : ` · Forecast ${format(item.forecast)} ${trend.unit}`}`,
      );
    }
  } else body("Dated trend observations were unavailable.");

  section("Business risk assessment");
  body(`Overall risk · ${result.risk.level} · ${format(result.risk.score)} / 100`);
  body(result.risk.summary);
  bulleted(result.risk.drivers);
  bulleted(result.risk.mitigations);
  for (const type of riskTypes) {
    const risk = result.risk.breakdown[type];
    bar(`${type} risk`, risk.score / 100, `${risk.level} · ${format(risk.score)} / 100`);
    body(risk.summary);
    bulleted(risk.mitigations);
    cite(risk.sources);
  }

  section("Outcome simulation");
  const { simulation } = result;
  const unit =
    simulation.currency && simulation.currency !== simulation.unit
      ? `${simulation.currency} · ${simulation.unit}`
      : simulation.unit;
  body(`${simulation.metric} · ${simulation.horizon}`);
  for (const outcome of simulation.cases) {
    bar(outcome.name, outcome.probability, pct(outcome.probability));
    body(`${format(outcome.value)} ${unit} · ${outcome.summary}`);
    cite(outcome.sources);
  }
  const distribution = result.analytics?.simulation?.distribution;
  if (distribution?.kind === "bins" && distribution.bins.length <= 24) {
    body("Recorded outcome distribution · Frequency by KPI interval");
    const highest = Math.max(...distribution.bins.map((item) => item.count));
    for (const item of distribution.bins) {
      bar(
        `${format(item.lower)} to ${format(item.upper)} ${unit}`,
        item.count / highest,
        `${item.count} samples`,
      );
    }
  } else if (distribution) {
    body("Open Results Detail for the interactive outcome distribution.");
  } else {
    body("Detailed distribution data was unavailable. The recorded outcome cases are shown above.");
  }

  section("Confidence and explainability");
  bar("Decision confidence", result.confidence.score, pct(result.confidence.score));
  body(result.confidence.summary);
  const labels = {
    agreement: "Agent agreement",
    evidence: "Evidence quality",
    recommendation: "Recommendation quality",
  } as const;
  for (const key of ["agreement", "evidence", "recommendation"] as const) {
    const component = result.confidence.components?.[key];
    if (!component) continue;
    body(
      `${labels[key]} · ${pct(component.score)}${component.weight === undefined ? "" : ` · Weight ${pct(component.weight)}`}${component.contribution === undefined ? "" : ` · Contribution ${pct(component.contribution)}`}`,
    );
  }
  for (const step of result.reasoning.steps) {
    body(`${step.topic} · ${step.summary}`);
    cite(step.sources);
  }

  section("Evidence and limitations");
  body(
    `Relevant chunks: ${result.evidence.chunks ?? "Unavailable"} · Unique sources: ${result.evidence.uniqueSources ?? "Unavailable"}`,
  );
  if (!result.evidence.sources.length) body("No source previews were available.");
  for (const source of result.evidence.sources) {
    body(source.title, source.url ? { link: source.url, underline: true } : undefined);
    body(
      `Published ${source.publicationDate ?? "date unavailable"} · Collected ${source.collectedDate ?? "date unavailable"}${source.relevance === undefined ? "" : ` · Relevance ${format(source.relevance)} / 1`}`,
    );
    if (source.excerpt) body(source.excerpt);
  }
  body(
    "ASPIRE is an academic decision-support prototype. This example uses synthetic analysis outputs.",
  );
  const pages = pdf.bufferedPageRange().count;
  for (let i = 0; i < pages; i++) {
    pdf.switchToPage(i);
    pdf
      .fontSize(8)
      .fillColor(muted)
      .text(
        `ASPIRE  /  Example report                                                 ${i + 1} / ${pages}`,
        48,
        pdf.page.height - 33,
        { lineBreak: false },
      );
  }
  pdf.end();
  return document;
}
