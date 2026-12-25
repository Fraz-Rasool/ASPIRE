"""Pin the original pilot independently of any later model or debate rerun."""

import hashlib
import json
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1] / "_dev" / "simulation"
CASES = frozenset(
    [f"{prefix}{i}" for prefix in "CFT" for i in range(1, 6)] + ["N1", "F5-H"]
)


def select(records):
    selected = [
        {key: r[key] for key in ("case", "agent", "rag", "debate")}
        for r in records
        if r["group"] == "pilot"
    ]
    if len(selected) != 17 or {r["case"] for r in selected} != CASES:
        raise ValueError("Expected all 17 original pilot labels exactly once")
    for key in ("agent", "rag", "debate"):
        if len({UUID(r[key]) for r in selected}) != 17:
            raise ValueError("Repeated " + key + " ID")
    return sorted(selected, key=lambda r: r["case"])


def freeze(source, directory=ROOT):
    rows = select(json.loads(source.read_text(encoding="utf-8-sig")))
    data = json.dumps(rows, sort_keys=True, indent=2)
    directory.mkdir(parents=True, exist_ok=True)
    dest = directory / "manifest.json"
    if dest.exists():
        if dest.read_text(encoding="utf-8") != data:
            raise ValueError("Pilot links changed. Preserve the original manifest.")
    else:
        with dest.open("x", encoding="utf-8", newline="\n") as f:
            f.write(data)
    return rows, hashlib.sha256(data.encode()).hexdigest()


def verify_links(row, context):
    if (
        str(context.agent_run_id) != row["agent"]
        or str(context.rag_run_id) != row["rag"]
    ):
        raise ValueError("M7 parent mismatch for " + row["case"])


if __name__ == "__main__":
    print(freeze(ROOT.parent / "debate" / "evaluation" / "manifest.json")[1])
