import { Brand } from "@/presentation/components/shared/brand";
import { Core } from "@/presentation/components/shared/core";

export function AgentArt() {
  return (
    <aside className="agent-panel" aria-label="About ASPIRE">
      <Brand />
      <Core compact />
      <div className="panel-copy">
        <h2>
          Simulate before <br />
          you decide.
        </h2>
        <p>
          Compare four perspectives, trace the evidence and understand the risks behind your next
          move.
        </p>
      </div>
    </aside>
  );
}
