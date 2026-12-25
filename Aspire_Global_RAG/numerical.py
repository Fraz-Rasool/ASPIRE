"""Bounded quantitative search within existing retrieval and publication policies."""

import re

from .needs import PLACES, PUBLIC


def targets(scope, scenario):
    # Use business nouns from the allowlist only. Never send private values.
    text = " ".join(
        scenario.get(k, "") for k in ("title", "subdomain", "description")
    ).lower()
    words = re.findall("[a-z]+", text)
    terms = list(
        dict.fromkeys(w.rstrip("s") for w in words if w.rstrip("s") in PUBLIC)
    )[:3]
    if not terms:
        terms = sorted(set(scope.get("public_terms", ())) & PUBLIC)[:3]
    if not terms:
        return []
    location = [p for p in scope.get("locations", []) if p in PLACES]
    if scope.get("geography") == "Pakistan":
        location.append("Pakistan")
    prefix = " ".join(terms + location)
    phrases = [
        "retail selling price per unit",
        "monthly sales volume demand",
        "unit production cost wholesale cost",
        "operating expenses rent monthly",
    ]
    if re.search(r"\b(software|ai|automation|invoicing|adoption)\b", text):
        phrases = [
            "monthly subscription fee",
            "time saved hours per month",
            "hourly labour cost",
            "implementation cost",
        ]
    elif re.search(r"\b(compliance|hygiene|cybersecurity|regulations?)\b", text):
        phrases = [
            "incident likelihood annual frequency",
            "loss per incident",
            "monthly prevention costs",
            "inspection remediation fees",
        ]
    elif re.search(r"\b(marketing|campaign|acquisition)\b", text):
        phrases = [
            "customer acquisition cost",
            "conversion rate",
            "order value",
            "advertising spend",
        ]
    return [prefix + " " + phrase for phrase in phrases]


def searches(scope, round_number, questions):
    extra = scope.get("numeric_queries", [])
    start = 2 if round_number == 1 else 0
    return list(
        dict.fromkeys(questions[:6] + extra[start : start + 2] + questions[6:])
    )[:8]
