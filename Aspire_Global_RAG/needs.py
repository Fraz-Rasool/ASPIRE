"""Business questions, query decomposition and strictly scoped support."""

import re
from .focus import FACETS, RULES, has, body_of, missing

REGION = {
    "rawalpindi": "punjab",
    "lahore": "punjab",
    "faisalabad": "punjab",
    "multan": "punjab",
    "sialkot": "punjab",
    "gujranwala": "punjab",
    "karachi": "sindh",
    "peshawar": "khyber pakhtunkhwa",
    "quetta": "balochistan",
}
PLACES = set(REGION) | set(REGION.values()) | {"islamabad"}
# Numeric limits and private names never enter the public term list.
PUBLIC = set(
    "beauty cosmetics skincare perfume fragrance bakery restaurant food hygiene bread rice wheat flour milk beverages coffee tea dairy eggs sugar chicken meat fruit electronics laptop software smartphone fintech startup cybersecurity invoicing textile apparel retail payments ecommerce solar energy packaging refrigeration logistics delivery".split()
)
TERMS = {
    "threats": ("product", "cyber threats phishing ransomware data breaches"),
    "price": ("finance", "retail prices PKR per unit"),
    "cost": ("finance", "operating costs expenses"),
    "premium": ("marketing", "premium luxury brands willingness to pay"),
    "growth": ("ceo", "market growth sales expansion"),
    "demand": ("marketing", "consumer demand purchase intention"),
    "competition": ("marketing", "competitors rivals market share"),
    "entry": ("marketing", "international brand launches distribution"),
    "funding": ("finance", "investment grants venture capital"),
    "adoption": ("product", "adoption usage customers"),
    "launch": ("product", "new launches retail availability"),
    "regulation": ("product", "regulations inspection requirements safety standards"),
    "small business": ("marketing", "small shops SMEs retailers"),
    "invoicing": ("product", "billing POS digital invoicing"),
    "rent": ("finance", "commercial shop rents"),
    "labour": ("finance", "salaries wages staff"),
    "supplies": ("product", "ingredient input costs"),
}
OPTIONAL = {
    "rent": r"commercial rent|shop rent|rental|rent",
    "labour": r"labour|labor|staffing|wages|salaries",
    "supplies": r"supplies|ingredients?|raw materials?|input costs?",
}


def configure(scope, scenario):
    geo = scope["geography"].lower()
    if geo in PLACES:
        scope["locations"] = sorted(set(scope["locations"]) | {geo})
        scope["geography"] = "Pakistan"
    text = scenario["title"] + " " + scenario["description"]
    topic = scope.get("topic", "")
    words = set(re.findall(r"[a-z]{3,}", text.lower()))
    safe = sorted(PUBLIC & (words | {w.removesuffix("s") for w in words} | {topic}))
    scope["public_terms"] = safe[:12]
    required = scope.setdefault("required", [])
    for k, p in (
        ("cost", "costs?|expenses"),
        ("demand", "demand"),
        ("competition", "competition"),
        ("price", "prices?|pricing"),
    ):
        if k not in required and has(p, text):
            required.append(k)
    requested = [k for k, p in OPTIONAL.items() if has(p, text)]
    extra = []
    if topic in {"bakery", "restaurant"} and "cost" in required:
        extra = ["rent", "labour", "supplies"]
    if topic == "fragrance" and "premium" in required:
        extra = ["competition", "demand"]
    if topic == "ai" and "invoicing" in required:
        extra = ["regulation", "adoption"]
    focus = scope.get("focus") or scenario["subdomain"] or scenario["title"][:90]
    if topic in {"bakery", "restaurant"} and "cost" in required:
        focus = topic
    location = " ".join(
        [*(p.title() for p in scope["locations"]), scope["geography"]]
    ).strip()
    plan = []
    for k in dict.fromkeys(required + requested + extra):
        role, prompt = TERMS.get(k, ("product", k))
        if k == "supplies" and topic == "bakery":
            prompt = "wheat flour butter sugar prices"
        plan.append(
            dict(
                key=k,
                role=role,
                required=k in required + requested,
                query=" ".join((focus, prompt, location)).strip(),
            )
        )
    scope["needs"] = plan
    return scope


def support(scope, hits, numbers=()):
    rows = []
    for need in scope.get("needs", []):
        k = need["key"]
        refs = []
        indirect = []
        for h in hits:
            body = body_of(h["text"], h.get("title", ""))
            if k in FACETS:
                ok = not missing({"required": [k]}, [dict(h, questions=[0])])
            else:
                ok = has(OPTIONAL[k], body)
                if k == "supplies" and scope.get("topic") == "bakery":
                    ok = ok or has("flour|wheat|butter|sugar", body)
            if ok:
                (indirect if h["background"] or h.get("context_only") else refs).append(
                    h["id"]
                )
        rows.append(
            {
                **need,
                "status": "supported"
                if refs
                else "context_only"
                if indirect
                else "missing",
                "evidence_refs": refs,
                "context_refs": indirect,
            }
        )
    return rows


def tier(scope, m, body):
    country = scope["geography"]
    if country and m.get("geography", "").casefold() != country.casefold():
        return "outside_or_unknown"
    places = scope.get("locations", [])
    if not places:
        return "country" if country else "global"
    if any(has(re.escape(p), body) for p in places):
        return "requested_area"
    if any(p in REGION and has(REGION[p], body) for p in places):
        return "province"
    return "country"


def related(scope, body):
    # These references can inform a subquestion but never satisfy the overall gate.
    topic = scope.get("topic")
    if topic == "bakery" and "cost" in scope.get("required", []):
        return has(r"flour|wheat", body) and has(
            r"prices?|rs\.?\s*\d[\d,]*|rupees", body
        )
    if "invoicing" in scope.get("required", []):
        return has(
            r"e.invoicing|digital invoicing|electronic invoicing|point of sale", body
        ) and has(r"business\w*|retail\w*|shops?|smes?|shopkeepers?", body)
    if topic == "hygiene":
        return has(r"food safety|food authority", body) and has(
            r"regulations?|standards?|compliance", body
        )
    return False


def detailed_queries(scope, hits):
    return [
        row["query"] for row in support(scope, hits) if row["status"] != "supported"
    ][:8]


def safe_queries(scope):
    topic = scope.get("topic")
    terms = sorted(PUBLIC.intersection(scope.get("public_terms", [])))
    subject = RULES[topic][2] if topic in RULES else " ".join(terms[:3])
    if not subject or scope["geography"] not in ("Pakistan", ""):
        return []
    places = [x.title() for x in scope.get("locations", []) if x in PLACES]
    region = " ".join([*places, scope["geography"]]).strip()
    keys = scope.get("unresolved", scope.get("required", []))
    phrases = [TERMS[k][1] for k in keys if k in TERMS]
    phrases += ["market research statistics", "industry reports"]
    return [f"{subject} {region} {phrase}".strip() for phrase in phrases[:2]]
