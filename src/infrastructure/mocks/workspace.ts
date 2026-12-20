import "server-only";
import type { WorkspaceSnapshot } from "@/domain/contracts/workspace";

export const demoWorkspace: WorkspaceSnapshot = {
  source: "demo",
  scenarios: [
    {
      id: "lahore-pilot",
      title: "Lahore market pilot",
      category: "Market expansion",
      question:
        "Should a specialty coffee retailer test a Lahore pickup location before signing a lease?",
      status: "In analysis",
    },
    {
      id: "pricing-packages",
      title: "Subscription pricing",
      category: "Pricing strategy",
      question: "Would two subscription tiers improve conversion while preserving margin?",
      status: "Analyzed",
    },
    {
      id: "retail-channel",
      title: "Retail partnership",
      category: "Channel strategy",
      question: "Should a direct-to-consumer brand test a wholesale partnership?",
      status: "Draft",
    },
  ],
  runs: [
    {
      id: "lahore-demo-review",
      scenarioId: "lahore-pilot",
      status: "Active",
      updatedAt: "2026-12-05",
      summary: "Market research is the current stage in this example run.",
    },
    {
      id: "pricing-demo-review",
      scenarioId: "pricing-packages",
      status: "Completed",
      updatedAt: "2026-12-03",
      summary:
        "Test a two-tier offer with a small group before changing prices for everyone. This example assumes existing fulfillment costs and leaves retention impact unverified.",
    },
  ],
};
