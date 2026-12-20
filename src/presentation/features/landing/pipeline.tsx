"use client";
import { useState } from "react";
import { stages } from "@/domain/contracts/analysis";
import {
  FileText,
  Search,
  Users,
  MessagesSquare,
  TrendingUp,
  ChartColumn,
  ShieldCheck,
  ListChecks,
} from "lucide-react";
const steps = [
  {
    id: "scenario",
    label: "Business scenario",
    detail: "Define the decision, assumptions and limits that matter to your business.",
  },
  ...stages,
];
const icons = [
  FileText,
  Search,
  Users,
  MessagesSquare,
  TrendingUp,
  ChartColumn,
  ShieldCheck,
  ListChecks,
] as const;
export function Pipeline() {
  const [active, setActive] = useState(0);
  return (
    <div className="pipeline">
      <div role="group" aria-label="Explore analysis stages">
        {steps.map(({ id, label }, i) => {
          const Icon = icons[i]!;
          return (
            <button key={id} aria-pressed={active === i} onClick={() => setActive(i)}>
              <Icon size={21} aria-hidden="true" />
              {label}
            </button>
          );
        })}
      </div>
      <p aria-live="polite">
        <span>0{active + 1} / 08</span>
        {steps[active]!.detail}
      </p>
    </div>
  );
}
