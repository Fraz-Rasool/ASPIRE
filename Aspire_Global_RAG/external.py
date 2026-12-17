"""Bounded public search. Only original page content can be cited."""

import os
import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

import httpx

from Aspire_Common.usage import reserve, settle

from . import config as cfg
from .graph import citation, relevant
from .planning import METRICS, TOPICS
from .needs import safe_queries, support


def public_queries(scope):
    # Only public taxonomy tokens can leave the application through search.
    if scope.get("topic") and scope["geography"] in ("", "Pakistan"):
        from .focus import RULES

        subject = RULES[scope["topic"]][2]
        return [
            f"{subject} {scope['geography']} {extra}".strip()
            for extra in (" ".join(scope["required"]), "research statistics")
        ]
    vocabulary = set("|".join(TOPICS).split("|")) | set(METRICS)
    terms = sorted(vocabulary.intersection(scope["anchors"]))
    if not terms:
        return []
    geo = scope["geography"]
    if geo not in ("Pakistan", "", "Global"):
        return []
    return [
        f"{' '.join(terms[:3])} {geo} {suffix}"
        for suffix in ["market demand prices", "industry statistics"]
    ]


def host(url):
    try:
        u = urlsplit(url)
        if (
            u.scheme == "https"
            and not (u.username or u.password or u.port or u.query or u.fragment)
            and re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", u.hostname or "")
        ):
            return u.hostname
    except ValueError:
        pass
    return None


def passage(page, scope, now):
    url = page["url"]
    raw = page.get("raw_content") or ""
    if not host(url) or not raw or not page.get("published_date"):
        return None
    try:
        date = page["published_date"]
        try:
            when = datetime.fromisoformat(date)
        except ValueError:
            when = parsedate_to_datetime(date)
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        if not now - timedelta(days=365) <= when <= now:
            return None
    except (ValueError, TypeError, OverflowError):
        return None
    for part in raw.splitlines():
        text = part.strip()[:1200]
        title = page.get("title") or ""
        body = text
        if title and body.casefold().startswith(title.casefold()):
            body = body[len(title) :]
        body_words = len(re.findall(r"\b\w+\b", body))
        if body_words < cfg.MIN_BODY_WORDS or not relevant(text, title, scope):
            continue
        geo = scope["geography"]
        if geo and geo.lower() not in text.lower():
            continue
        if re.search(
            r"ignore (all|previous)|system prompt|api[_ -]?key|<script", text, re.I
        ):
            continue
        return dict(
            id=citation(text),
            text=text,
            origin="external",
            questions=[0],
            score=None,
            body_words=body_words,
            source_id=host(url),
            document_id=citation(url),
            publisher=host(url),
            source_url=url,
            title=page.get("title", "")[:250],
            published_at=when.isoformat(),
            geography=geo or "Unknown",
            background=False,
            accessed_at=now.isoformat(),
        )
    return None


async def search(pool, run, index, query):
    key = os.getenv("TAVILY_API_KEY")
    call = f"search-{index}"
    if not key or not await reserve(
        pool,
        run,
        call,
        "tavily/basic",
        "tavily",
        1,
        min(900, int(os.getenv("TAVILY_LIMIT", "900"))),
    ):
        return [], "Search unavailable, already attempted or local credit cap reached."
    try:
        async with httpx.AsyncClient(timeout=12, trust_env=False) as client:
            response = await client.post(
                "https://api.tavily.com/search",
                headers={"Authorization": "Bearer " + key},
                json=dict(
                    query=query,
                    topic="news",
                    days=365,
                    search_depth="basic",
                    max_results=3,
                    include_raw_content=True,
                    include_answer=False,
                ),
            )
        if response.status_code in (400, 401, 403, 429):
            await settle(pool, run, call, 0, status="rejected")
        response.raise_for_status()
        pages = response.json()["results"][:3]
    except (httpx.HTTPError, ValueError, KeyError):
        return [], "Search failed. Unknown credit outcomes remain reserved."
    await settle(pool, run, call, 1)
    return pages, None


async def discover(pool, s, review):
    if not cfg.EXTERNAL or cfg.EVALUATION_MODE or not cfg.LIVE_MODE:
        return {}
    hits = {h["id"]: h for h in s["hits"]}
    covered = set(s["covered"])
    scope = s["scope"]
    unresolved = [
        x["key"] for x in support(scope, s["hits"]) if x["status"] != "supported"
    ]
    queries = (
        safe_queries(dict(scope, unresolved=unresolved))
        if "needs" in scope
        else public_queries(scope)
    )
    limits = [] if queries else ["No safe public query for this scope."]
    checked = []
    from .publishers import cached

    async for item in cached(pool, s["scope"]):
        hits.setdefault(item["id"], item)
        checked.append(dict(publisher=item["publisher"], accepted=True, cached=True))
        covered.add(0)
        if len(checked) >= 6:
            break
    if len(checked) >= 3:
        queries = []
    for i, query in enumerate(queries[:2]):
        pages, error = await search(pool, s["run"], i, query)
        if error:
            limits.append(error)
            break
        for page in pages:
            publisher = host(page.get("url", ""))
            if not publisher:
                continue
            item = passage(page, s["scope"], datetime.now(timezone.utc))
            accepted = await review(pool, publisher, item, s["scope"])
            checked.append({"publisher": publisher, "accepted": bool(accepted)})
            if accepted:
                hits.setdefault(accepted["id"], accepted)
                covered.add(0)
    if not any(row["accepted"] for row in checked):
        limits.append("No approved and dated external passage matched.")
    trace = dict(stage="external", queries=queries, review=checked, limitations=limits)
    return dict(
        hits=list(hits.values()), covered=sorted(covered), trace=s["trace"] + [trace]
    )
