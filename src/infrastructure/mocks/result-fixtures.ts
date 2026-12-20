import { roles, type AnalysisSnapshot } from "@/domain/contracts/analysis";
import { reasoningTopics, type AnalysisResult, type ResultRead } from "@/domain/contracts/result";
import { demoSnapshot, type DemoRun } from "./analysis-fixtures";
import { attachDemoAnalytics } from "./analytics-fixtures";

const sources: AnalysisResult["evidence"]["sources"] = [
  {
    id: "sample-demand",
    title: "Sample local demand notes",
    relevance: 0.82,
    excerpt: "Synthetic observations place most trial interest in a narrow customer segment.",
  },
  {
    id: "sample-costs",
    title: "Sample operating-cost worksheet",
    relevance: 0.75,
    excerpt: "Synthetic estimates suggest fixed costs rise quickly once capacity expands.",
  },
  {
    id: "sample-competition",
    title: "Sample competitor comparison",
    relevance: 0.71,
    excerpt: "This synthetic sample shows a range of offer prices and service levels.",
  },
];

const agentSummaries = {
  ceo: {
    summary: "Use a small pilot to test whether the decision can be scaled.",
    concern: "Expansion should remain reversible until the pilot meets its target.",
  },
  finance: {
    summary: "Set a spending ceiling and track cash exposure during the pilot.",
    concern: "Fixed commitments reduce flexibility if demand falls short.",
  },
  marketing: {
    summary: "Test paid demand in the intended segment before increasing reach.",
    concern: "Interest alone gives a weak signal about conversion.",
  },
  product: {
    summary: "Keep the initial offer small enough to test delivery capacity.",
    concern: "Delivery delays would make pilot results harder to interpret.",
  },
};

function makeResult(
  record: DemoRun,
  run: AnalysisSnapshot,
  completedAt: string,
  reference: string,
): AnalysisResult {
  const kind = record.fixture;
  const limited = Boolean(run.result?.limitedEvidence);
  const high = kind === "result-high-risk";
  const low = kind === "result-stable";
  const unresolved = kind === "three-rounds" || high;
  const trend = high
    ? "Uncertain"
    : low
      ? "Stable"
      : kind === "result-declining"
        ? "Declining"
        : "Growing";
  const explanation = high
    ? "The sample market signals disagree and fixed costs are exposed. A small experiment can narrow the uncertainty while limiting commitments."
    : limited
      ? "A short pilot can test demand. Fewer than three relevant evidence chunks were available, so confidence is limited."
      : "The supplied demand and specialist summaries support testing a small launch. A pilot limits fixed costs while measuring paid conversion.";
  const mainSource = kind === "analytics-zero" ? [] : ["sample-demand"];
  const financeSources = limited ? mainSource : ["sample-costs"];
  const score = limited ? 0.58 : high ? 0.64 : 0.78;
  const mitigations = [
    "Set a hard spend ceiling before running the pilot.",
    "Review paid demand and costs before committing to expansion.",
  ];
  const explanations = [
    "The snapshot records the business decision and its limits at the start of the run.",
    limited
      ? kind === "analytics-zero"
        ? "No relevant sample chunks were available."
        : "Two relevant sample chunks were available from one source."
      : "The supplied sample notes cover demand, costs and competing offers.",
    "The specialists assessed strategy, affordability, demand and delivery capacity.",
    unresolved
      ? "The specialists retained a disagreement about the size of the spending limit."
      : "The specialist summaries converged on a focused pilot.",
    `The sample trend was assessed as ${trend.toLowerCase()}.`,
    "The largest potential exposures were reviewed before selecting the investment commitment.",
    "Three modeled outcomes estimate paid orders over the pilot period.",
    limited
      ? "Limited evidence reduced confidence."
      : "Evidence quality, agreement and recommendation quality informed the stored confidence.",
    explanation,
  ];
  return {
    runId: run.runId,
    scenarioId: run.scenarioId,
    source: "demo",
    status: "completed",
    reference,
    completedAt,
    scenario: record.scenario,
    durationSeconds: run.startedAt
      ? (Date.parse(completedAt) - Date.parse(run.startedAt)) / 1000
      : undefined,
    recommendation: {
      decision:
        kind === "result-long"
          ? "Run a measured pilot. ".repeat(35).trim()
          : high
            ? "Verify demand before investing"
            : "Start with a focused pilot",
      summary: explanation,
      conditions: ["Keep the first launch reversible and within the spending limit."],
      nextSteps: [
        "Define the pilot’s success measure.",
        "Review paid demand and delivery costs before expanding.",
      ],
      sources: mainSource,
    },
    confidence: {
      score,
      summary: limited
        ? "Confidence reflects limited evidence."
        : "The assessment combines specialist agreement, evidence quality and recommendation quality.",
      components: {
        agreement: { score: unresolved ? 0.62 : 0.86 },
        evidence: { score: limited ? 0.4 : 0.78 },
        recommendation: { score: 0.76 },
      },
    },
    trend: {
      label: trend,
      score: high ? 0.42 : low ? 0.6 : 0.74,
      summary: high
        ? "The sample demand signals point in different directions."
        : `Sample demand indicators support the stored ${trend.toLowerCase()} outlook.`,
      sources: mainSource,
    },
    risk: {
      score: high ? 76 : low ? 22 : 46,
      level: high ? "High" : low ? "Low" : "Medium",
      summary: high
        ? "Fixed-cost exposure and uncertain demand put this scenario at High risk."
        : "The largest exposure is committing to fixed costs before measuring demand.",
      drivers: ["Fixed overhead before repeat demand is known."],
      mitigations,
      sources: financeSources,
      breakdown: {
        Financial: {
          score: high ? 84 : low ? 26 : 62,
          level: high ? "High" : low ? "Low" : "Medium",
          summary: "The main exposure is ongoing fixed costs.",
          drivers: ["Recurring commitments"],
          mitigations,
          sources: financeSources,
        },
        Market: {
          score: high ? 78 : 30,
          level: high ? "High" : "Low",
          summary: "The demand estimate depends on paid conversion.",
          mitigations: ["Test conversion with a small paid pilot."],
          sources: mainSource,
        },
        Product: {
          score: 24,
          level: "Low",
          summary: "A limited offer requires modest delivery capacity.",
        },
        Competitive: {
          score: low ? 21 : 41,
          level: low ? "Low" : "Medium",
          summary: "Existing providers can respond on price.",
        },
      },
    },
    simulation: {
      metric: "Paid orders",
      unit: "orders",
      horizon: "First 90 days",
      cases: [
        {
          kind: "Pessimistic",
          name: "Pessimistic",
          probability: 0.25,
          value: 80,
          summary: "Paid conversion develops slowly.",
        },
        {
          kind: "Expected",
          name: "Expected",
          probability: 0.5,
          value: 140,
          summary: "The trial attracts steady demand.",
        },
        {
          kind: "Optimistic",
          name: "Optimistic",
          probability: 0.25,
          value: 225,
          summary: "Repeat demand grows within the trial.",
        },
      ],
    },
    agents: roles.map(({ id }) => ({
      role: id,
      ...agentSummaries[id],
      sources: id === "finance" ? financeSources : mainSource,
    })),
    consensus: {
      summary: "The combined position supports a small, reversible test.",
      agreement: unresolved ? 0.62 : 0.86,
      participants: roles.map(({ id }) => id),
      rounds: run.debate.round,
      disagreements: unresolved
        ? ["The specialists differed on how much initial spending to allow."]
        : undefined,
    },
    evidence: {
      limited,
      chunks: run.evidence.chunks,
      uniqueSources: run.evidence.uniqueSources,
      sources:
        kind === "analytics-zero"
          ? []
          : limited
            ? sources.slice(0, 1)
            : kind === "result-long"
              ? [
                  {
                    ...sources[0],
                    title: "Sample market evidence and context for the initial pilot. "
                      .repeat(6)
                      .trim(),
                  },
                  ...sources.slice(1),
                ]
              : sources,
    },
    reasoning: {
      summary: explanation,
      steps: reasoningTopics.map((topic, index) => ({
        topic,
        summary: explanations[index],
        sources: index === 1 || index === 8 ? mainSource : undefined,
      })),
    },
  };
}

export function demoResult(record: DemoRun, now: number): ResultRead {
  const run = demoSnapshot(record, now);
  if (run.status !== "completed" || !run.finishedAt || !run.result) return { status: "pending" };
  if (record.fixture === "result-missing") return { status: "missing" };
  if (record.fixture === "result-unavailable") return { status: "unavailable" };
  if (record.fixture === "result-delayed" && now < Date.parse(run.finishedAt) + 12000)
    return { status: "pending" };
  const data = makeResult(record, run, run.finishedAt, run.result.reference);
  attachDemoAnalytics(data, record.fixture);
  switch (record.fixture) {
    case "result-confidence":
      return { status: "ready", data: { ...data, confidence: undefined } };
    case "result-explanation":
      return { status: "ready", data: { ...data, reasoning: undefined } };
    case "result-cap":
      data.confidence.score = 0.74;
      break;
    case "result-probabilities":
      data.simulation.cases[0].probability = 0.35;
      break;
    case "result-agent":
      data.agents.pop();
      break;
  }
  return { status: "ready", data };
}
