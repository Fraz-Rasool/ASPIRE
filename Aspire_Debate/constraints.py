import re


def assessment(text):
    text = text.lower()
    if re.search(
        r"\b(not violated|no violations?|not exceeded|no breach|does not exceed|not over budget|no evidence|not enough|not confirmed|no proof)\b",
        text,
    ):
        return "unverified"
    if re.search(
        r"\b(unverified|unknown|unclear|cannot|insufficient|pending|requires|missing|if|unconfirmed|not verified|not yet|unable to verify|subject to|may|might|could|potential|not clear|not assessed)\b",
        text,
    ):
        return "unverified"
    if re.search(
        r"\b(violat\w*|exceeds?|breach\w*|infeasible|fails?|not (?:met|satisfied|compliant|within|feasible)|does not meet|outside (?:the )?(?:budget|limit)|unsatisfied|noncompliant|over budget)\b",
        text,
    ):
        return "violated"
    if re.search(r"\b(met|compliant|satisfied|passes|within|meets)\b", text):
        return "satisfied"
    return "unverified"


def checks(positions, scenario):
    result = {}
    for row in scenario["constraints"]:
        key = row["id"]
        values = [assessment(p["constraints"].get(key, "")) for p in positions.values()]
        if "violated" in values:
            result[key] = "violated"
        elif "unverified" in values or row["label"] in {
            "Maximum Investment Budget",
            "Marketing Budget Limit",
            "Maximum Operating Expenses",
            "Maximum Acceptable Loss",
            "Budget",
        }:
            result[key] = "unverified"
        else:
            result[key] = "satisfied"
    return result
