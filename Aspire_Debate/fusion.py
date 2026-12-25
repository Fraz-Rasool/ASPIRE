from .consensus import score
from .constraints import checks
from .limits import evaluate_limits
from .consensus_values import reconcile


def fuse(job, state):
    positions = state["positions"]
    inputs = job["inputs"]
    metrics = score(positions, job["policy"]["weights"])
    numeric = reconcile(inputs.get("quantities", {}), positions)
    statuses = checks(positions, inputs["scenario"])
    comparisons = evaluate_limits(inputs["scenario"])
    for key, detail in comparisons.items():
        if statuses[key] != "violated":
            statuses[key] = detail["status"]
    questionable = any(
        c["status"] != "supported"
        for c in state["check"].get("claim_checks", {}).values()
    )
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
    elif state["stop"] == "evidence_required":
        action = "Collect the missing evidence before reopening this decision."
    elif conflicts:
        action = "Resolve remaining disagreements before committing."
    elif questionable:
        action = "Verify disputed or unconfirmed claims before committing."
    elif numeric["review_required"]:
        action = "Resolve conflicting estimates or capacity shortfalls before committing."
    elif limited:
        action = "Validate the missing evidence before full commitment."
    else:
        action = "Shared position: " + next(iter(positions.values()))["stance"] + "."
    strength = {
        r: metrics["scores"][r] * metrics["effective_weights"][r] for r in positions
    }
    # Resolve ties consistently across fresh positions and JSONB round trips.
    leader = max(sorted(strength), key=strength.get)
    skeptic = min(sorted(strength), key=strength.get)
    clauses = [action, f"Weighted stance {metrics['stance']:+.2f}."]
    if strength[leader] > 0:
        clauses.append(
            f"{leader.upper()} supports {positions[leader]['stance']} — {positions[leader]['reason']}"
        )
    objection = positions[skeptic]["objection"]
    if objection:
        clauses.append(f"{skeptic.upper()} raises this concern — {objection}")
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
        "comparisons": comparisons,
        "numeric_consensus": numeric,
        "limited_evidence": limited,
        "confidence_cap": min(p["cap"] for p in positions.values()),
        "limitations": inputs["limitations"],
        "gaps": sorted({gap for p in positions.values() for gap in p["gaps"]}),
        "summary": " ".join(clauses),
        "review_required": bool(
            partial
            or numeric["review_required"]
            or questionable
            or carried
            or conflicts
            or limited
            or any(p["gaps"] for p in positions.values())
            or state["check"]["detection_error"]
            or any(p["source"] == "legacy" for p in positions.values())
            or any(v != "satisfied" for v in statuses.values())
        ),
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
