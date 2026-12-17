"""Bounded public queries. No user or model strings are sent to providers."""

from concurrent.futures import ThreadPoolExecutor
from . import discovery as d
import httpx
from xml.etree import ElementTree

PFA = "pfa.gop.pk"
EXTRA = {
    "hygiene": [(PFA, "restaurant"), (d.PP, "bakery"), (d.APP, "bakeries")],
    "bakery": [(d.PP, "bakery"), (PFA, "bakery"), (d.APP, "flour prices")],
    "restaurant": [(d.PP, "restaurant"), (PFA, "restaurant")],
    "fragrance": [
        (d.APP, "perfume"),
        (d.OA, '("perfume" OR "fragrance") AND ("luxury" OR "premium")'),
    ],
    "skincare": [(d.APP, "skincare"), (d.PP, "sunscreen")],
    "cosmetics": [(d.APP, "beauty brands"), (d.PP, "skincare")],
    "invoicing": [
        (d.TJ, "POS retailers"),
        (d.PP, "invoice"),
        (d.APP, "digital invoicing"),
    ],
    "software": [(d.APP, "software"), (d.PP, "software exports")],
    "startup": [(d.APP, "startup funding")],
    "smartphone": [(d.APP, "smartphone")],
    "beverage": [(d.APP, "beverages"), (d.PP, "soft drinks")],
    "processing": [(d.APP, "food exports")],
    "milk": [(d.PP, "milk prices")],
    "wheat": [(d.APP, "flour prices")],
}
CITIES = set(
    "islamabad rawalpindi karachi lahore faisalabad peshawar quetta multan sialkot gujranwala punjab sindh balochistan".split()
)
NEEDS = {
    "price": "prices",
    "cost": "operating costs",
    "competition": "competition",
    "demand": "consumer demand",
    "regulation": "regulations",
    "entry": "brand launch",
    "premium": "luxury",
    "growth": "industry growth",
    "adoption": "adoption",
    "funding": "funding",
    "launch": "launch",
    "supplies": "flour prices",
    "labour": "wages",
    "rent": "commercial rent",
    "small business": "small business",
}
PUBLIC = set(
    "beauty cosmetics skincare perfume fragrance bakery restaurant food hygiene bread rice wheat flour milk beverages coffee tea dairy eggs sugar chicken meat fruit electronics laptop software smartphone fintech startup cybersecurity invoicing textile apparel retail payments ecommerce solar energy packaging refrigeration logistics delivery".split()
)


def allowed(source, host, domain):
    if host == PFA:
        return (
            domain == d.FOOD
            and d.st.Q.norm_domain(source.get("domain")) == domain
            and source.get("enabled") is True
            and source.get("license_status") == "academic_pilot"
            and source.get("evidence_category") == "proxy"
            and source.get("source_kind") == "REMOTE_FILE"
            and source.get("source_url") == "https://pfa.gop.pk/"
        )
    return d.permitted(source, host, domain)


def channels(topic, geo, terms, needs, places):
    domain, base = d.CHANNELS[topic]
    result = list(base)
    if geo == "Pakistan":
        result += EXTRA.get(topic, [])
    subjects = sorted(PUBLIC.intersection(terms))[:2]
    places = sorted(CITIES.intersection(places)) if geo == "Pakistan" else []
    if places and domain == d.FOOD and topic in ("restaurant", "bakery", "hygiene"):
        result.append((PFA, places[0].title()))
    if subjects:
        if geo == "Pakistan" and places:
            result.append((d.APP, subjects[0] + " " + places[0].title()))
        for k in needs:
            if k in NEEDS:
                result.append((d.OA, '"' + subjects[0] + '" AND "' + NEEDS[k] + '"'))
                break
    return list(dict.fromkeys(result))[:8]


def regional_lookup(topic, geo, sources, terms, needs, places):
    domain = d.CHANNELS[topic][0]
    pairs = channels(topic, geo, terms, needs, places)

    def group(host):
        src = next((s for s in sources if allowed(s, host, domain)), None)
        if not src:
            return [], [host + " unavailable in registry"]
        if host == PFA and not d.st.X.allowed_by_robots(
            "https://pfa.gop.pk/wp-json/wp/v2/posts", strict=True
        ):
            return [], [host + " robots restriction or unavailable"]
        result, log = [], []
        for h, term in pairs:
            if h != host:
                continue
            try:
                rows, events = d.lookup(
                    topic, geo, [src], timeout=7, selected=[(h, term)], check=allowed
                )
                result.extend(rows)
                log.extend(events)
                if any("unavailable" in event for event in events):
                    break
            except (
                ValueError,
                TypeError,
                KeyError,
                AttributeError,
                IndexError,
                OverflowError,
                httpx.HTTPError,
                ElementTree.ParseError,
            ):
                log.append(host + " invalid response")
                break
        return result, log

    collected, log = {}, []
    with ThreadPoolExecutor(max_workers=5) as workers:
        for batch, events in workers.map(group, dict.fromkeys(h for h, _ in pairs)):
            log += events
            for row in batch:
                collected[row["url"]] = row
    return list(collected.values()), log
