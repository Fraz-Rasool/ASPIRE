"""Bounded quantitative search within existing retrieval and publication policies."""

import re
from datetime import date

from Aspire_Common.quantities import FIELDS, Quantity

from .focus import body_of
from .needs import PLACES, PUBLIC


def targets(scope, scenario):
    # Use business nouns from the allowlist only. Never send private values.
    text = " ".join(
        scenario.get(k, "") for k in ("title", "subdomain", "description")
    ).lower()
    words = re.findall("[a-z]+", text)
    terms = list(
        dict.fromkeys(
            w if w in PUBLIC else w.removesuffix("s")
            for w in words
            if w in PUBLIC or w.removesuffix("s") in PUBLIC
        )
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


def series_queries(scope, n):
    """Only search subject-qualified series. Unqualified sales may belong to any sector."""
    original = list(scope["metrics"])
    queries = scope.get("numeric_queries", [])
    if not queries:
        return original
    subject = queries[0].split()[0]
    if subject not in PUBLIC:
        return original
    keys = ["price", "volume", "unit_cost", "demand"]
    if "subscription fee" in queries[0]:
        keys = ["monthly_cost", "hours_saved", "hourly_value", "tasks"]
    if "incident" in queries[0]:
        keys = ["likelihood", "event_loss", "residual", "prevention_cost"]
    if "acquisition" in queries[0]:
        keys = ["conversion", "ad_spend", "orders", "leads"]
    offset = (n * 2) % 4
    return list(
        dict.fromkeys(
            original
            + [subject + " " + FIELDS[k][0] for k in keys[offset:] + keys[:offset]]
        )
    )[:4]


# Prices in prose are candidates only. A verified observation needs an exact
# metric, period, geography, document and compatible unit before downstream use.
MONEY = re.compile(
    r"(?i)\b(?:Rs\.?|PKR)\s*([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.(\d{1,2}))?(?![\d,]|\.\d)"
)
PRICE = re.compile(
    r"(?i)(?:price tag of|retail price (?:of|is)|priced at|available (?:in Pakistan )?for|selling for|sold at|price of [^.!?]{1,60} is)\s*$"
)


def signals(hits, observations, cutoff, geo):
    result = []
    try:
        end = date.fromisoformat(cutoff[:10])
    except (TypeError, ValueError):
        return []

    def valid(period, place):
        if place in ("", "Unknown", None) or (geo and geo != place):
            return False
        try:
            day = date.fromisoformat(
                period[:10] if len(period) != 7 else period + "-01"
            )
        except (TypeError, ValueError):
            return False
        return 0 <= (end - day).days <= 365

    def add(**kwargs):
        try:
            result.append(Quantity(**kwargs).model_dump())
        except ValueError:
            pass

    for o in observations:
        p = o.get("provenance") or {}
        when = str(o.get("period", ""))
        if (
            o.get("background", True)
            or p.get("mapping_status") != "validated"
            or not p.get("source_id")
            or not o.get("document_id")
            or not valid(when, o.get("geography"))
        ):
            continue
        label = o.get("metric") or ""
        subject, _, measure = label.partition(" ")
        if subject.casefold() in PUBLIC:
            label = measure
        else:
            subject = ""
        key = next(
            (
                k
                for k, (name, *_) in FIELDS.items()
                if name.casefold() == label.casefold()
            ),
            None,
        )
        if not key:
            continue
        match = re.fullmatch(r"([A-Z]{3})(?: per (unit|hour))?", o.get("unit") or "")
        currency = match[1] if match else None
        unit = (
            ("money" + ("/" + match[2] if match[2] else "")) if match else o.get("unit")
        )
        if unit != FIELDS[key][1]:
            continue
        add(
            id="obs:" + o["id"],
            metric=key,
            value=o.get("value"),
            unit=unit,
            currency=currency,
            period="month" if len(when) == 7 else "day",
            geography=o["geography"],
            date=when,
            source=p["source_id"],
            refs=[o["id"], o["document_id"]],
            kind="observation",
            subject=o.get("subject") or subject or label,
        )
    for h in hits:
        when = h.get("published_at") or ""
        if (
            h.get("background", True)
            or h.get("context_only")
            or h.get("body_words", 0) < 30
            or not h.get("document_id")
            or not h.get("source_id")
            or not valid(when, h.get("geography"))
        ):
            continue
        body = body_of(h["text"], h.get("title", ""))
        for match in MONEY.finditer(body):
            if h["geography"] != "Pakistan" and not match[0].upper().startswith("PKR"):
                continue
            left = body[max(0, match.start() - 110) : match.start()]
            right = body[match.end() : match.end() + 50]
            if not PRICE.search(left) or re.match(
                r"(?i)\s*(?:million|billion|lakh|crore|thousand|or more|or less|to\b|[-–])",
                right,
            ):
                continue
            add(
                id=f"quote:{h['id']}:{match.start()}",
                metric="price",
                value=float(match[1].replace(",", "") + "." + (match[2] or "0")),
                unit="quoted amount",
                currency="PKR",
                period="publication",
                date=when[:10],
                geography=h["geography"],
                source=h.get("source_url") or h["source_id"],
                refs=[h["id"], h["document_id"]],
                kind="quote",
                subject=h.get("title", ""),
                note=left + match[0] + right,
            )
    return list({r["id"]: r for r in result}.values())[:64]
