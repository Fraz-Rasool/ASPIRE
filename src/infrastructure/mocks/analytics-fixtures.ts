import type { AnalysisResult } from "@/domain/contracts/result";
import { roles, type FixtureId } from "@/domain/contracts/analysis";

const months = ["2026-04-01", "2026-05-01", "2026-06-01", "2026-07-01", "2026-08-01", "2026-09-01"];
const counts = [12, 25, 51, 79, 63, 40, 25, 14, 9, 4];

export function attachDemoAnalytics(result: AnalysisResult, fixture: FixtureId) {
  if (fixture === "result-stable") return;
  const source = result.evidence.sources.length ? ["sample-demand"] : [];
  const limited = result.evidence.limited;
  const rounds = Array.from({ length: result.consensus.rounds }, (_, index) => index + 1);
  const unresolved = Boolean(result.consensus.disagreements?.length);
  result.consensus.weights = { ceo: 0.35, finance: 0.3, marketing: 0.2, product: 0.15 };
  result.risk.weighting = { rules: 0.7, model: 0.3 };
  const components = result.confidence.components;
  if (components?.agreement && components.evidence && components.recommendation) {
    components.agreement.weight = 0.35;
    components.evidence.weight = 0.3;
    components.recommendation.weight = 0.35;
    const target = fixture === "analytics-capped" ? 0.64 : result.confidence.score;
    components.recommendation.score =
      (target - components.agreement.score * 0.35 - components.evidence.score * 0.3) / 0.35;
    for (const item of [components.agreement, components.evidence, components.recommendation])
      item.contribution = item.score * item.weight!;
    if (fixture === "analytics-capped") result.confidence.score = 0.6;
  }
  const observations =
    fixture === "result-declining"
      ? [103, 98, 89, null, 82, 77]
      : fixture === "result-high-risk"
        ? [82, 94, 78, null, 96, 84]
        : [62, 69, 73, null, 87, 94];
  const sources = (result.evidence.sources = result.evidence.sources.map((item, index) => ({
    ...item,
    publicationDate: index === 1 ? undefined : `2026-09-0${index + 1}`,
    collectedDate: "2026-09-10",
  })));
  result.analytics = {
    agents: {
      history: result.agents.map((agent, index) => {
        const initial = (rounds.length ? [0.55, -0.55, 0.62, -0.15] : [0.55, 0.4, 0.62, 0.45])[
          index
        ];
        const final = [0.7, unresolved ? -0.35 : 0.25, 0.64, 0.4][index];
        agent.initial = [
          "Start with a small test and keep investment reversible.",
          "Delay significant spending until the cash exposure is understood.",
          "Test paid conversion in the intended customer segment.",
          "Check whether the team can deliver a limited offer reliably.",
        ][index];
        return {
          role: agent.role,
          initialStance: initial,
          finalStance: rounds.length ? final : initial,
          revisions: rounds.map((round) => ({
            round,
            stance: round === rounds.length ? final : initial,
            summary:
              round === rounds.length
                ? agent.summary
                : "The specialist reviewed the pilot exposure and retained their prior position.",
            sources: agent.sources,
          })),
        };
      }),
      rounds: rounds.map((round) => ({
        round,
        agents: roles.map(({ id }) => id),
        sources: source,
        summary:
          round === rounds.length && !unresolved
            ? "The agents agreed on a staged pilot with a spending ceiling."
            : "The specialists compared the spending limit and the evidence required to expand.",
      })),
      contradictions: rounds.length
        ? [
            {
              id: "spend-ceiling",
              topic: "Pilot spending ceiling",
              round: 1,
              resolved: !unresolved,
              summary: "Finance favored a lower spending ceiling than Marketing.",
              resolution: unresolved ? undefined : "The group agreed to fund the pilot in stages.",
              sources: source,
              positions: [
                {
                  role: "finance",
                  summary: "Limit initial commitments until cash exposure is confirmed.",
                  sources: result.agents[1].sources,
                },
                {
                  role: "marketing",
                  summary: "Keep enough funding to measure paid conversion.",
                  sources: source,
                },
              ],
            },
          ]
        : [],
      fusedStance: unresolved ? 0.34 : 0.52,
    },
    evidence: sources.flatMap((item, index) => [
      {
        id: `chunk-${index + 1}a`,
        sourceId: item.id,
        excerpt: item.excerpt ?? item.title,
        relevance: item.relevance,
        kind: "Sample worksheet",
        agents: index === 1 ? ["finance" as const] : ["ceo" as const, "marketing" as const],
        claims: ["A staged pilot can help test the assumptions in this scenario."],
      },
      ...(index < 2
        ? [
            {
              id: `chunk-${index + 1}b`,
              sourceId: item.id,
              excerpt:
                index === 0
                  ? "The sample notes place a second cluster of interest near the primary service area."
                  : "The sample worksheet groups recurring costs by commitment date.",
              relevance: index === 0 ? 0.7 : 0.63,
              kind: "Sample worksheet",
              agents: index === 0 ? ["product" as const] : ["finance" as const],
            },
          ]
        : []),
    ]),
    trend: limited
      ? undefined
      : {
          metric: "Sample demand index",
          unit: "index points",
          observations: months.map((date, index) => ({
            date,
            observed: observations[index],
            sources: source,
          })),
          indicators: [
            {
              name: "Latest recorded demand indicator",
              value: observations[5]!,
              unit: "index points",
            },
          ],
          limitation:
            "July has no observation. The stored trend classification also considers the evidence summary.",
        },
    risk: {
      method:
        "The supplied rule and model weights describe how the risk assessment combines its two inputs.",
      constraints: result.scenario?.constraints.map(({ kind, value }) => ({
        name: value,
        summary: `Recorded scenario constraint (${kind}). This fixture supplies no quantified effect for it.`,
      })),
    },
    simulation: {
      distribution: limited
        ? undefined
        : {
            kind: "bins",
            bins: counts.map((count, index) => ({
              lower: 20 + index * 30,
              upper: 50 + index * 30,
              count,
            })),
          },
      method:
        "The synthetic histogram contains a recorded set of illustrative bin frequencies. Outcome summaries are supplied independently.",
      assumptions: result.scenario?.assumptions.map(({ kind, value }) => ({
        name: kind,
        value,
        origin: "Scenario",
      })),
    },
    confidence: {
      uncapped: fixture === "analytics-capped" ? 0.64 : result.confidence.score,
      method: limited
        ? "Fewer than three relevant chunks were retrieved, so the 60% maximum applies."
        : "The fixture supplies the applied weights and weighted contributions for all three signals.",
    },
  };
  if (fixture === "analytics-samples" && result.analytics.simulation) {
    result.simulation.metric = "Operating result";
    result.simulation.unit = "PKR";
    result.simulation.currency = "PKR";
    result.simulation.cases.forEach((item, index) => {
      item.value = [-18000, 52000, 143000][index];
    });
    result.analytics.simulation.distribution = {
      kind: "samples",
      samples: [
        -40000, -26000, -18000, -9000, 1500, 4200, 16000, 26000, 31000, 39000, 45000, 52000, 56000,
        60000, 72000, 85000, 110000, 143000, 185000, 220000,
      ],
    };
    result.analytics.simulation.method =
      "The histogram groups the supplied synthetic samples of operating result. Negative values represent an operating loss.";
  }
  if (fixture === "analytics-component" && components) delete components.recommendation;
  if (fixture === "analytics-invalid" && result.analytics.evidence?.length)
    result.analytics.evidence[0].sourceId = "unknown-source";
}
