import re


def assessment(text):
    text = text.lower()
    if re.search(
        r"\b(unverified|unknown|unclear|cannot|insufficient|pending|requires|missing|if|unconfirmed|not verified)\b",
        text,
    ):
        return "unverified"
    if re.search(
        r"\b(violat\w*|exceeds?|breach\w*|infeasible|fails?|not met|noncompliant|not compliant|over budget)\b",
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
        }:
            result[key] = "unverified"
        else:
            result[key] = "satisfied"
    return result
