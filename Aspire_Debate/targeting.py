"""Route material issues to participants and stop when only missing data can resolve them."""

from .limits import evaluate_limits


def group_issues(positions, report, scenario):
    groups = {}
    comparisons = evaluate_limits(scenario)
    for cid, conflict in report["conflicts"].items():
        left, right = conflict["left"], conflict["right"]
        kind = conflict["kind"]
        if kind == "stance":
            choices = sorted({positions[r]["stance"] for r in (left, right)})
            key = "stance-" + "-".join(choices)
        elif kind == "constraint":
            key = "constraint-" + cid.removeprefix(f"{left}-{right}-constraint-")
        else:
            key = cid
        group = groups.setdefault(
            key, {"roles": [], "conflicts": [], "issue": conflict["issue"], "needs": []}
        )
        group["roles"] = sorted(set(group["roles"]) | {left, right})
        group["conflicts"].append(cid)
        if kind == "constraint":
            detail = comparisons.get(key.removeprefix("constraint-"))
            if detail and detail["status"] == "unverified":
                group["needs"] = [detail["required"]]
    for group in groups.values():
        members = [positions[r] for r in group["roles"]]
        if all(p["limited"] and not p["refs"] and p["gaps"] for p in members):
            group["needs"] = sorted({gap for p in members for gap in p["gaps"]})
    return groups


def targets(report, positions):
    # Retain full participation when resuming an older comparison.
    if "groups" not in report or report["detection_error"]:
        return set(positions)
    participants = {
        r
        for group in report["groups"].values()
        if not group["needs"]
        for r in group["roles"]
    }
    return participants | {r for r, p in positions.items() if p["source"] == "carried"}
