import { Compass, Layers3, SearchCheck } from "lucide-react";
import { SoftReveal } from "@/presentation/components/shared/soft-reveal";

export function AgentArt() {
  return (
    <aside className="agent-panel" aria-label="About ASPIRE">
      <div className="quiet-orbit" aria-hidden="true">
        <span />
        <span />
        <span />
        <Compass strokeWidth={1} />
      </div>
      <div className="panel-copy">
        <p className="panel-heading">
          <Layers3 aria-hidden="true" size={17} /> ASPIRE workspace
        </p>
        <h2>
          <SoftReveal text="Clarity for your next decision." />
        </h2>
        <p>
          <SearchCheck aria-hidden="true" size={17} /> Review evidence and trade-offs in one place.
        </p>
      </div>
    </aside>
  );
}
