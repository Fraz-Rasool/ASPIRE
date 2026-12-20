"use client";

import { useId, useState } from "react";
import { Check, ClipboardList, Gauge, SearchCheck } from "lucide-react";

const views = [
  {
    id: "recommendation",
    label: "Recommendation",
    icon: ClipboardList,
    title: "Pilot before taking on a lease.",
    body: "Use a short pop-up to estimate repeat demand and operating costs before choosing a permanent second location.",
    detail: "Review weekly repeat visits, operating costs and margin before committing.",
  },
  {
    id: "evidence",
    label: "Evidence",
    icon: SearchCheck,
    title: "Current sales support testing demand.",
    body: "The example assumes steady weekend sales at the existing café. Repeat customers and foot traffic near the candidate location are still unmeasured.",
    detail: "Gather site visits and local customer interviews to fill the gap.",
  },
  {
    id: "confidence",
    label: "Confidence",
    icon: Gauge,
    title: "Moderate confidence in the pilot.",
    body: "The example supports a small test. It offers limited evidence about whether a permanent location would work.",
    detail: "Confidence would change with consistent demand and stable costs during the pilot.",
  },
] as const;

export function DecisionPreview() {
  const [active, setActive] = useState<(typeof views)[number]["id"]>("recommendation");
  const panelId = useId();
  const selected = views.find(({ id }) => id === active) ?? views[0];
  return (
    <div className="decision-preview">
      <div className="preview-header">
        <span className="preview-pip" aria-hidden="true" /> Sample decision brief
      </div>
      <div className="preview-tabs" role="group" aria-label="Explore the sample brief">
        {views.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            aria-pressed={active === id}
            aria-controls={panelId}
            onClick={() => setActive(id)}
          >
            <Icon size={16} aria-hidden="true" />
            <span>{label}</span>
          </button>
        ))}
      </div>
      <div className="preview-body" id={panelId} aria-live="polite">
        <h3>{selected.title}</h3>
        <p>{selected.body}</p>
        <p className="preview-next">
          <Check aria-hidden="true" size={17} />
          {selected.detail}
        </p>
      </div>
    </div>
  );
}
