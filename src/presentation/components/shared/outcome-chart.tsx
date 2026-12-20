type Outcome = { name: string; kind: string; value: number };

export function OutcomeBar({ item, cases }: { item: Outcome; cases: readonly Outcome[] }) {
  const low = Math.min(0, ...cases.map((c) => c.value));
  const high = Math.max(0, ...cases.map((c) => c.value));
  const range = high - low || 1;
  return (
    <span className="outcome-bar" aria-hidden="true" data-case={item.kind}>
      <i
        style={{
          left: (100 * (Math.min(0, item.value) - low)) / range + "%",
          width: (100 * Math.abs(item.value)) / range + "%",
        }}
      />
      {low < 0 && high > 0 && <b style={{ left: (100 * -low) / range + "%" }} />}
    </span>
  );
}
export function OutcomeChart({ cases, unit }: { cases: readonly Outcome[]; unit: string }) {
  return (
    <ul className="outcome-chart">
      {cases.map((c) => (
        <li key={c.name}>
          <span>{c.name}</span>
          <OutcomeBar item={c} cases={cases} />
          <strong>
            {c.value} {unit}
          </strong>
        </li>
      ))}
    </ul>
  );
}
