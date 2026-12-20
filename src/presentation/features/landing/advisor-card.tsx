"use client";

import type { CSSProperties, ReactNode } from "react";
import SpotlightCard from "@/presentation/components/react-bits/spotlight-card";

const surface = {
  "--spotlight-card-surface": "hsl(var(--surface))",
  "--spotlight-card-border": "hsl(var(--border))",
  "--spotlight-card-shadow": "0 12px 25px hsl(var(--primary) / 0.04)",
} as CSSProperties;

const lights = {
  strategy: "rgba(147, 96, 249, 0.17)",
  finance: "rgba(73, 138, 250, 0.17)",
  marketing: "rgba(230, 87, 170, 0.14)",
  product: "rgba(23, 174, 141, 0.15)",
};

export function AdvisorCard({
  children,
  tone,
}: {
  children: ReactNode;
  tone: keyof typeof lights;
}) {
  return (
    <SpotlightCard
      className="advisor-card"
      data-tone={tone}
      style={surface}
      spotlightColor={lights[tone]}
      intensity={0.68}
      spotlightSize={230}
      proximity={0}
      flare={false}
      ambient={false}
      grain={0}
    >
      {children}
    </SpotlightCard>
  );
}
