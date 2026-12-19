from .consensus import score
from .constraints import checks


def fuse(job, state):
    positions = state["positions"]
    inputs = job["inputs"]
    metrics = score(positions, job["policy"]["weights"])
    statuses = checks(positions, inputs["scenario"])
    partial = len(positions) < 4
    limited = any(p["limited"] for p in positions.values())
    conflicts = state["check"]["conflicts"]
    carried = [role for role, p in positions.items() if p["source"] == "carried"]
    if "violated" in statuses.values():
        action = "Block the proposed action until the reported violation is resolved."
    elif "unverified" in statuses.values():
        action = "Verify the outstanding constraints before any full commitment."
    elif state["check"]["detection_error"] or partial or carried:
        action = "Review incomplete participation or verification before committing."
    elif conflicts:
        action = "Resolve remaining disagreements before committing."
    elif limited:
        action = "Validate the missing evidence before full commitment."
    else:
        action = "Shared position: " + next(iter(positions.values()))["stance"] + "."
    strength = {
        r: metrics["scores"][r] * metrics["effective_weights"][r] for r in positions
    }
    leader = max(strength, key=strength.get)
    skeptic = min(strength, key=strength.get)
    return {
        **metrics,
        "proposal": inputs["proposal"],
        "positions": positions,
        "rounds": state["number"],
        "stop_reason": state["stop"],
        **state["check"],
        "partial": partial,
        "excluded": inputs["excluded"],
        "carried": carried,
        "constraints": statuses,
        "limited_evidence": limited,
        "confidence_cap": min(p["cap"] for p in positions.values()),
        "limitations": inputs["limitations"],
        "gaps": sorted({gap for p in positions.values() for gap in p["gaps"]}),
        "summary": f"{action} Weighted stance {metrics['stance']:+.2f}.",
        "support": {
            "role": leader,
            "reason": positions[leader]["reason"],
            "refs": positions[leader]["refs"],
        }
        if strength[leader] > 0
        else None,
        "objection": {
            "role": skeptic,
            "reason": positions[skeptic]["objection"],
            "refs": positions[skeptic]["refs"],
        },
    }
