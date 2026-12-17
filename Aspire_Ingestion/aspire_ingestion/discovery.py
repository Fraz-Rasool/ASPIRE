"""Bounded, registry-backed discovery of attributed excerpts and abstracts.

Only public vocabulary can leave this process. Lookup is read-only. The separate
refresh command re-fetches and indexes explicitly reviewed records.
"""

from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
import re
import time
from urllib.parse import urlsplit
from xml.etree import ElementTree

import httpx

from . import context as st
from .evidence_depth import body_word_count

# Fixed endpoints, domain, topic and publisher-supplied search terms. No scenario
# text or arbitrary URL from a request is forwarded to a public service.
APP = "www.app.com.pk"
PP = "propakistani.pk"
TJ = "www.techjuice.pk"
OA = "api.openalex.org"
NLM = "eutils.ncbi.nlm.nih.gov"
COS, TECH, FOOD = "Cosmetics", "Technology", "Food and Beverages"
CHANNELS = {
    "fragrance": (
        COS,
        [(PP, "perfume"), (OA, '("perfume" OR "fragrance") AND "brand"')],
    ),
    "skincare": (
        COS,
        [
            (PP, "skincare"),
            (OA, '("skincare" OR "skin care") AND "purchase intention"'),
            (NLM, "(creams OR cosmetics) AND skin"),
        ],
    ),
    "mercury": (
        COS,
        [(PP, "beauty creams"), (NLM, "mercury AND (creams OR cosmetics)")],
    ),
    "cosmetics": (COS, [(PP, "cosmetics"), (OA, '"cosmetics" AND "consumer"')]),
    "haircare": (COS, [(OA, '"hair care" AND "consumer"')]),
    "smartphone": (TECH, [(PP, "smartphone"), (TJ, "price in Pakistan smartphone")]),
    "startup": (
        TECH,
        [
            (TJ, "startup funding"),
            (PP, "startup funding"),
            (OA, '"fintech" AND "startup" AND "adoption"'),
        ],
    ),
    "software": (TECH, [(TJ, "software adoption"), (OA, '"software" AND "adoption"')]),
    "invoicing": (
        TECH,
        [
            (TJ, "invoicing"),
            (PP, "invoicing"),
            (OA, '("e-invoicing" OR "invoicing") AND "software"'),
        ],
    ),
    "small_business_security": (
        TECH,
        [(OA, '"cybersecurity" AND ("SMEs" OR "small business") AND "threats"')],
    ),
    "ai": (
        TECH,
        [
            (TJ, "generative AI adoption"),
            (OA, '"generative AI" AND "adoption" AND "businesses"'),
        ],
    ),
    "cybersecurity": (
        TECH,
        [(TJ, "cybersecurity"), (OA, '"cybersecurity" AND "business"')],
    ),
    "hygiene": (
        FOOD,
        [
            (APP, "restaurants hygiene"),
            (OA, '("restaurant" OR "bakery") AND "hygiene" AND "inspection"'),
        ],
    ),
    "bakery": (FOOD, [(APP, "bakeries"), (OA, '"bakery" AND "food safety"')]),
    "restaurant": (FOOD, [(APP, "restaurants"), (OA, '"restaurant" AND "consumer"')]),
    "processing": (
        FOOD,
        [
            (PP, "food processing"),
            (APP, "food processing"),
            (OA, '("food processing" OR "processed food") AND "industry"'),
        ],
    ),
    "beverage": (FOOD, [(OA, '"beverage" AND "soft drink" AND "consumer"')]),
    "wheat": (FOOD, [(APP, "wheat prices"), (PP, "flour prices")]),
    "milk": (FOOD, [(APP, "milk prices"), (OA, '"milk" AND "prices"')]),
}
_cache = {}


def trusted(url, hosts):
    try:
        p = urlsplit(url)
        return p.scheme == "https" and p.netloc in hosts and not (p.query or p.fragment)
    except ValueError:
        return False


def permitted(src, host, domain):
    if (
        src.get("enabled") is not True
        or src.get("license_status") != "academic_pilot"
        or src.get("evidence_category")
        not in {"proxy", "secondary research", "primary research"}
        or src.get("domain") not in {domain, "Cross-domain"}
    ):
        return False
    base = src.get("source_url", "").split("?")[0]
    path = {OA: "/works", NLM: "/entrez/eutils/esearch.fcgi"}.get(host, "/feed/")
    kind = "LIVE_API" if host in (OA, NLM) else "LIVE_RSS"
    return (
        src.get("source_kind") == kind
        and base == "https://" + host + path
        and (host != NLM or "skincare" in src["source_url"])
    )


def request(client, url, params):
    with client.stream("GET", url, params=params) as res:
        res.raise_for_status()
        data = bytearray()
        for block in res.iter_bytes():
            data.extend(block)
            if len(data) > 3_000_000:
                raise ValueError("oversize")
        return bytes(data)


def records(client, host, query, geo, today):
    if host == OA:
        params = {
            "per-page": 25,
            "search": query + (' AND "Pakistan"' if geo else ""),
            "filter": f"from_publication_date:{today - timedelta(days=365)},to_publication_date:{today}",
            "select": "id,doi,display_name,publication_date,abstract_inverted_index,primary_location,is_retracted",
        }
        if os.getenv("OPENALEX_API_KEY"):
            params["api_key"] = os.environ["OPENALEX_API_KEY"]
        data = json.loads(request(client, "https://api.openalex.org/works", params))
        for w in data["results"]:
            if w.get("is_retracted") is not False:
                continue
            journal = ((w.get("primary_location") or {}).get("source") or {}).get(
                "display_name"
            )
            url = w.get("doi") or w.get("id")
            if journal and trusted(url, {"doi.org", "openalex.org"}):
                yield (
                    w["display_name"],
                    st.A._abstract(w.get("abstract_inverted_index")),
                    url,
                    w["publication_date"],
                    journal,
                )
    elif host == NLM:
        base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
        data = json.loads(
            request(
                client,
                base + "esearch.fcgi",
                dict(
                    term=query + (" AND Pakistan" if geo else ""),
                    db="pubmed",
                    retmode="json",
                    datetype="pdat",
                    reldate=365,
                    retmax=12,
                ),
            )
        )
        ids = [x for x in data["esearchresult"]["idlist"] if x.isdigit()]
        if not ids:
            return
        time.sleep(0.4)
        raw = request(
            client,
            base + "efetch.fcgi",
            dict(db="pubmed", id=",".join(ids), retmode="xml", rettype="abstract"),
        )
        for article in ElementTree.fromstring(raw).findall("PubmedArticle"):
            pmid = article.findtext("./MedlineCitation/PMID")
            pub = article.find(".//ArticleDate[@DateType='Electronic']")
            if (
                pmid not in ids
                or pub is None
                or any(
                    "retract" in (p.text or "").lower()
                    for p in article.findall(".//PublicationType")
                )
            ):
                continue
            date = "-".join(pub.findtext(k, "") for k in ["Year", "Month", "Day"])
            body = " ".join(
                "".join(x.itertext())
                for x in article.findall(".//Article/Abstract/AbstractText")
            )
            yield (
                "".join(article.find(".//ArticleTitle").itertext()),
                body,
                "https://pubmed.ncbi.nlm.nih.gov/" + pmid + "/",
                date,
                article.findtext(".//Journal/Title"),
            )
    else:
        rows = json.loads(
            request(
                client,
                "https://" + host + "/wp-json/wp/v2/posts",
                dict(search=query, _fields="link,title,excerpt,date_gmt", per_page=25),
            )
        )
        for w in rows[:25]:
            if trusted(w["link"], {host}) and not w["excerpt"].get("protected"):
                yield (
                    w["title"]["rendered"],
                    w["excerpt"]["rendered"],
                    w["link"],
                    w["date_gmt"] + "Z",
                    host,
                )


def clean(record, src, host, now):
    title, body, url, date, publisher = record
    if not all(isinstance(x, str) and x.strip() for x in record):
        return
    title, body = st.Q.clean_text(title), st.Q.clean_text(body)
    if host not in (OA, NLM):
        # WordPress excerpts commonly end mid-sentence.
        end = list(re.finditer(r"[.!?](?=\s|$)", body))
        if (
            end
            and not body.endswith((".", "!", "?"))
            and end[-1].end() >= len(body) * 0.6
        ):
            body = body[: end[-1].end()]
    when = datetime.fromisoformat(date.replace("Z", "+00:00"))
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    if not now - timedelta(days=365) <= when <= now:
        return
    if (
        body_word_count(body, title) < 30
        or len(set(body.lower().split())) < 18
        or re.search(
            r"ignore (?:all|previous)|system prompt|api[_ -]?key|<script",
            title + " " + body,
            re.I,
        )
    ):
        return
    return dict(
        title=title,
        text=body,
        url=url,
        published=when.isoformat(),
        publisher=publisher,
        source_id=src["source_id"],
        kind="abstract" if host in (OA, NLM) else "publisher_excerpt",
    )


def lookup(topic, geo, sources, timeout=16, selected=None, check=permitted):
    domain, channels = CHANNELS[topic]
    if selected is not None:
        channels = selected
    if geo not in ("Pakistan", ""):
        return [], ["unsupported geography"]
    deadline = time.monotonic() + timeout
    now = datetime.now(timezone.utc)
    collected, log = {}, []
    for host, term in channels:
        src = next((s for s in sources if check(s, host, domain)), None)
        if not src:
            log.append(host + " unavailable in registry")
            continue
        key = src["source_id"], term, geo
        expiry, batch = _cache.get(key, (0, []))
        if expiry <= time.monotonic():
            if deadline - time.monotonic() < 1:
                log.append("lookup deadline")
                break
            batch = []
            try:
                with httpx.Client(
                    trust_env=False,
                    follow_redirects=False,
                    timeout=min(10, deadline - time.monotonic()),
                    headers={"User-Agent": st.X.USER_AGENT},
                ) as client:
                    for record in records(client, host, term, geo, now.date()):
                        try:
                            item = clean(record, src, host, now)
                            if item:
                                batch.append(item)
                        except (TypeError, ValueError):
                            continue
                _cache[key] = time.monotonic() + 3600, batch
            except (
                httpx.HTTPError,
                ValueError,
                TypeError,
                KeyError,
                AttributeError,
                ElementTree.ParseError,
            ):
                log.append(host + " unavailable")
                continue
        for item in batch:
            if datetime.fromisoformat(item["published"]) < now - timedelta(days=365):
                continue
            location = st.Q.detect_geography(item["title"] + " " + item["text"])[0]
            if not geo or geo == location:
                collected[item["url"]] = item
        log.append(host + " checked")
    return list(collected.values()), log


def live_candidates(topic, geo, query, existing):
    """Return temporary, independently reranked results. Never mutate the KB."""
    with st.Session(st.engine) as db:
        sources = [s.data for s in db.scalars(st.select(st.Source))]
    from .regional import regional_lookup, PFA

    rows, log = regional_lookup(
        topic, geo, sources, query.public_terms, query.needs, query.places
    )
    rows = [x for x in rows if x["url"] not in existing]
    model = st.reranker()
    if not rows or not model:
        return [], log
    terms = set(st.tokenize(query.text))

    def rank(r):
        words = set(st.tokenize(r["title"] + " " + r["text"]))
        return (
            -len(terms & words)
            - 3 * len(set(query.places) & words)
            - 2 * len(set(query.public_terms) & words)
        )

    rows.sort(key=rank)
    rows = rows[:24]
    texts = [r["title"] + ". " + r["text"][:2200] for r in rows]
    scores = model.predict([(query.text, t) for t in texts])
    out = []
    import math

    for row, text, score in sorted(zip(rows, texts, scores), key=lambda x: -x[-1]):
        prob = 1 / (1 + math.exp(-max(-60, float(score))))
        if prob < max(query.min_relevance, st.RERANK_MIN):
            continue
        meta = dict(
            domain=CHANNELS[topic][0],
            title=row["title"],
            source_url=row["url"],
            publisher=row["publisher"],
            source_id=row["source_id"],
            published_at=row["published"],
            document_id=hashlib.sha256(row["url"].encode()).hexdigest(),
            background=False,
            evidence_category="proxy",
            official_source=row["publisher"] == PFA,
            geography=st.Q.detect_geography(text)[0],
            content_kind=row["kind"],
            fulltext_source="live_registry",
        )
        words = body_word_count(text, row["title"])
        if words >= max(query.min_body_words, 30):
            out.append(
                dict(
                    text=text,
                    metadata=meta,
                    relevant=True,
                    body_words=words,
                    rerank_score=round(prob, 4),
                )
            )
    return out[: query.top_k], log
