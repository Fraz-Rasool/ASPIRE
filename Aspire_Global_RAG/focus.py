"""Public topic vocabulary and auditable checks for evidence about a decision."""

import re

# Expressions match whole words. Each rule has a public query and a body
# subject. A title, taxonomy prefix or publisher credit cannot prove relevance.
RULES = {
    "mercury": (
        "Cosmetics",
        r"mercury",
        "mercury skin whitening creams safety standards",
        r"mercury",
    ),
    "hygiene": (
        "Food and Beverages",
        r"hygiene|sanitation|food safety|food inspection\w*",
        "food safety inspections restaurant bakery hygiene",
        r"food safety|hygien\w*|sanitation|food authority|food handling|unsafe food|foodborne",
    ),
    "processing": (
        "Food and Beverages",
        r"packaged|processed food\w*|food processing",
        "packaged food processing industry expansion",
        r"(?:packaged|processed|packaging of) foods?|(?:food|fish|meat|fruit|poultry) processing|food manufacturing|packaged goods",
    ),
    "fragrance": (
        "Cosmetics",
        r"perfumes?|fragrances?|attar|oud|cologne",
        "perfume fragrance consumer preferences brands",
        r"perfumes?|fragrances?|attar|oud|cologne|eau de parfum",
    ),
    "smartphone": (
        "Technology",
        r"smartphones?|mobile phones?|iphones?|handsets?",
        "smartphone price launch handset",
        r"smartphones?|mobile phones?|iphones?|handsets?|galaxy|xiaomi|vivo|oppo|motorola",
    ),
    "beverage": (
        "Food and Beverages",
        r"beverages?|soft drinks?|soda",
        "beverage soft drink consumer demand",
        r"beverages?|soft drinks?|soda|pepsico|coca.cola",
    ),
    "wheat": ("Food and Beverages", r"wheat|flour", "wheat flour", r"wheat|flour"),
    "milk": ("Food and Beverages", r"milk", "milk", r"milk"),
    "startup": (
        "Technology",
        r"start[ -]?ups?",
        "startup funding venture capital",
        r"start[ -]?ups?|venture capital",
    ),
    "ai": (
        "Technology",
        r"generative (?:ai|artificial intelligence)|genai|artificial intelligence|ai",
        "artificial intelligence",
        r"ai|artificial intelligence|genai|chatgpt",
    ),
    "cybersecurity": (
        "Technology",
        r"cybersecurity|ransomware|cyber security",
        "cybersecurity",
        r"cybersecurity|cyber security|ransomware|malware|data breach\w*",
    ),
    "software": (
        "Technology",
        r"saas|software|invoicing",
        "software adoption",
        r"saas|software|invoicing",
    ),
    "skincare": (
        "Cosmetics",
        r"skincare|skin care|creams?|sunscreens?",
        "skincare",
        r"skin ?care|creams?|sunscreens?",
    ),
    "haircare": (
        "Cosmetics",
        r"hair ?care|shampoo",
        "hair care",
        r"hair ?care|shampoo|hair loss",
    ),
    "cosmetics": ("Cosmetics", r"cosmetics?|beauty", "cosmetics", r"cosmetics?|beauty"),
    "bakery": (
        "Food and Beverages",
        r"baker(?:ies|y)|bread",
        "bakery",
        r"baker(?:ies|y|s)|bread",
    ),
    "restaurant": (
        "Food and Beverages",
        r"restaurants?|eater(?:ies|y)",
        "restaurant",
        r"restaurants?|eater(?:ies|y)|food outlets?",
    ),
}
PRICE = (
    r"prices?|pricing|costs?|rates?|rs\.?\s*[\d,]+|pkr\s*[\d,]+|rupees?|affordability"
)
LAUNCH = r"launch\w*|introduc\w*|debut\w*|released?|unveil\w*|now available"
BUSINESS = r"compan\w*|business\w*|smes?|enterprises?|organi[sz]ation\w*|firms?|workplace|corporate|employees?|e-commerce"
VENUE = (
    r"restaurants?|bakeries|bakery|eateries|eatery|food outlets?|food service|catering"
)
MARKET = r"consumer\w*|sales|growth|brand\w*|demand|market\w*|buy\w*|purchase\w*|retail\w*|shopper\w*|preferences?|trends?|prices?|revenue|customers?|spending"
FACETS = {
    "threats": r"threats?|(?:cyber[ -]?)?attacks?|cyberthreats?|malware|ransomware|phishing|data breaches|data breach|cybercriminals?|security vulnerabilit\w*",
    "price": PRICE,
    "launch": LAUNCH,
    "premium": r"premium|luxury|high.end|prestige|upmarket",
    "bakery": r"bakery|bakeries|bakers?",
    "restaurant": r"restaurants?|eateries|eatery",
    "regulation": r"regulat\w*|ban\w*|standards?|enforcement|authorit\w*|inspections?|compliance",
    "funding": r"fund\w*|financ\w*|invest\w*|grants?|capital|raised",
    "adoption": r"adopt\w*|users|usage|implementation|uptake|deploy\w*|customers|subscribers|clients",
    "invoicing": r"invoic\w*|billing|e-billing",
    "small business": r"smes?|smbs?|small (?:business\w*|shops?|firms?|enterprises?)|msmes?",
    "entry": r"enter(?:s|ed|ing)?|expand\w*|expansion|launch\w*|debut\w*|open\w*|distribut\w*",
    "demand": r"demand|sales|consum\w*|customers?|purchase\w*|buy\w*",
    "competition": r"compet\w*|rivals?|market share|alternatives?",
    "cost": r"costs?|expenses?|overheads?|rent|wages?",
    "growth": r"growth|grew|risen|rising|expan\w*|increas\w*|growing|surge\w*|declin\w*",
    "software": r"software|saas|platform\w*|app|digital|ai|fintech|cloud",
}


def has(pattern, text):
    return bool(re.search(r"\b(?:" + pattern + r")\b", text, re.I))


def profile(s):
    title = s["title"] + " " + s.get("subdomain", "")
    text = title + " " + s["description"]
    topic = next(
        (
            k
            for t in (title, text)
            for k, (d, p, _, _) in RULES.items()
            if (not s["domain"] or d == s["domain"]) and has(p, t)
        ),
        "",
    )
    if not topic:
        return {}
    domain, _, query, _ = RULES[topic]
    if topic == "ai" and has("generative|genai", text):
        query = "generative AI"
    required = []
    if has(r"prices?|pricing", text):
        required.append("price")
    if topic == "smartphone" and has(LAUNCH, text):
        required.append("launch")
    if topic == "cybersecurity" and has(FACETS["threats"], text):
        required.append("threats")
    if topic == "fragrance" and has(FACETS["premium"], text):
        required.append("premium")
    if topic == "hygiene":
        required.extend(k for k in ("restaurant", "bakery") if has(FACETS[k], text))
    if has(r"regulation\w*|regulatory|rules|compliance", text):
        required.append("regulation")
    if topic == "startup":
        required.extend(k for k in ("software", "funding") if has(k, text))
    if has("adoption|adopting", text):
        required.append("adoption")
    if has("growth", title):
        required.append("growth")
    for key, pattern in [
        ("invoicing", r"invoic\w*|billing"),
        ("entry", r"entering|market entry"),
        ("small business", FACETS["small business"]),
        ("competition", "competition"),
        ("cost", r"costs?"),
        ("demand", "demand"),
    ]:
        if has(pattern, title):
            required.append(key)
    if topic == "ai" and "invoicing" in required:
        query = "AI invoicing software"
    return dict(
        topic=topic,
        topic_domain=domain,
        focus=query,
        required=required,
        commercial=has(MARKET, text.replace("market evidence", "")),
        business=has(BUSINESS, title),
        venue=has(VENUE, text),
        soft_drink=has("soft drinks?", title),
    )


def body_of(text, title):
    body = re.sub(r"^\[[^\]\n]+\][^\n]*\n", "", text)
    body = re.sub(r"^\[[^\]\n]+\]\s*", "", body)
    if title and body.casefold().startswith(title.casefold()):
        body = body[len(title) :].lstrip(" .:-")
    return body


def qualifies(body, scope):
    topic = scope["topic"]
    if not has(RULES[topic][3], body):
        return False
    required = set(scope["required"])
    if "invoicing" in required and not has(FACETS["invoicing"], body):
        return False
    if "entry" in required:
        # A launched investigation or an expanding social network says
        # nothing about a brand entering a market.
        if not any(
            has(FACETS["entry"], sentence)
            and has(
                r"brands?|retailers?|products?|stores?|joint.venture|franchis\w*|flagship",
                sentence,
            )
            and not has(
                r"inspections?|crackdown|investigation\w*|probe|ban\w*|surveillance",
                sentence,
            )
            for sentence in re.split(r"(?<=[.!?])\s+", body)
        ):
            return False
    if "small business" in required and not has(FACETS["small business"], body):
        return False
    if "threats" in required and not has(FACETS["threats"], body):
        return False
    if scope.get("soft_drink") and not has(
        "soft drinks?|soda|pepsico|coca.cola|carbonated|sugar.sweetened", body
    ):
        return False
    if topic == "hygiene" and scope["venue"] and not has(VENUE, body):
        return False
    if topic == "mercury" and not has(
        r"cosmetic\w*|creams?|skin.lighten\w*|skin.whiten\w*", body
    ):
        return False
    if topic == "ai":
        if scope["focus"] == "generative AI" and not has(
            "generative (?:ai|artificial intelligence)|genai|chatgpt", body
        ):
            return False
        if scope["business"] and not has(BUSINESS, body):
            return False
    if topic == "smartphone" and has(
        "feature phone|button phone|phone accessories|iphone apps", body
    ):
        return False
    if (
        topic in ("fragrance", "beverage")
        and scope["commercial"]
        and not has(MARKET, body)
    ):
        return False
    if (
        topic == "fragrance"
        and scope["commercial"]
        and has("toxicology|endocrine|toxicity|phthalates", body)
        and not has("sales|revenue|purchase intention|market share", body)
    ):
        return False
    if topic == "processing" and not has(
        r"industry|industrial|manufactur\w*|sector|exports?|business\w*|investment\w*|firms?|commercial|joint ventures?",
        body,
    ):
        return False
    if (
        topic == "processing"
        and "growth" in required
        and not any(
            has(RULES[topic][3], sentence)
            and has(
                r"expan\w*|exports?|invest\w*|growth|joint ventures?|sales|revenue|output|capacity|sector|industry",
                sentence,
            )
            for sentence in re.split(r"(?<=[.!?])\s+", body)
        )
    ):
        return False
    if (
        topic == "processing"
        and "growth" in required
        and not has(
            r"growth|expan\w*|exports?|invest\w*|joint ventures?|sales|revenue|output|capacity",
            body,
        )
    ):
        return False
    if topic == "startup" and "funding" in required:
        if not has(
            r"funding|financ\w*|grant\w*|raised|invested|investment round|seed|adoption|capital access\w*|fund of funds|capital funding|round of investment|million|thousand|users|clients|customers|[0-9]+,000",
            body,
        ):
            return False
        if not has(FACETS["funding"] + "|" + FACETS["adoption"], body):
            return False
        if not has(r"start[ -]?ups?|venture capital|fintech entrepreneurs", body[:450]):
            return False
    if "price" in required and topic in ("wheat", "milk"):
        return any(
            has(PRICE, body[max(0, m.start() - 95) : m.end() + 95])
            for m in re.finditer(r"\b(?:" + RULES[topic][3] + r")\b", body, re.I)
        )
    if "price" in required and not has(PRICE, body):
        if "demand" in required and has(
            r"purchase intention|sales|consumer demand|buying behavio\w*|repurchase",
            body,
        ):
            return True
        return topic == "smartphone" and "launch" in required and has(LAUNCH, body)
    return True


def missing(scope, hits):
    relevant = [
        body_of(h.get("text", ""), h.get("title", ""))
        for h in hits
        if 0 in h["questions"]
    ]
    missing = []
    for k in scope.get("required", []):
        if not any(has(FACETS[k], b) for b in relevant):
            missing.append(k)
        elif k == "premium" and not any(
            has(
                r"(?:premium|luxury|prestige|high.end) (?:perfumes?|fragrances?|brands?|scents?)|(?:premium|luxury) (?:segment|market|positioning)",
                b,
            )
            and not has("alternatives to|without paying|designer.inspired", b)
            for b in relevant
        ):
            missing.append("direct premium segment evidence")
        elif k == "price" and not any(
            re.search(
                r"(?:\b(?:rs\.?|pkr|usd|rupees?)|\$)\s*[\d,]+|\d[\d.,]*\s*(?:rupees|pkr|usd|dollars)",
                b,
                re.I,
            )
            for b in relevant
        ):
            missing.append("numeric price evidence")
    return missing
