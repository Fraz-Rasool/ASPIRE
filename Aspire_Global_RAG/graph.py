import asyncio
import hashlib
import re
import time
from datetime import datetime, timedelta
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from . import ingestion, planning
from .config import MIN_BODY_WORDS
from .focus import body_of, qualifies, missing
from . import needs
from .numerical import searches, signals, series_queries


class State(TypedDict, total=False):
    deadline: float
    run: str
    scenario: dict
    scope: dict
    questions: list
    expansion: str
    round: int
    trace: list
    hits: list
    numbers: list
    covered: list
    cutoff: str
    output: dict


def matches(text, scope):
    return any(
        re.search(
            r"\b" + re.escape(w) + (r"(?:s|ing)?\b" if w == "ski" else r"[a-z]*\b"),
            text.lower(),
        )
        for w in scope["anchors"]
        if w
    )


def relevant(text, title, scope):
    # Ingestion prepends taxonomy metadata. Only match the original passage.
    body = re.sub(r"^\[[^\]]+\]\s*", "", text)
    if scope.get("locations") and not any(
        re.search(r"\b" + re.escape(place) + r"\b", body_of(text, title), re.I)
        for place in scope["locations"]
    ):
        return False
    if (
        scope.get("topic") == "fragrance"
        or set(scope["anchors"]) & {"fragrance", "perfume"}
    ) and not scope.get("automotive"):
        if re.search(
            r"air freshener|car perfume|vent clip|hanging perfume card|car diffuser",
            title + " " + body,
            re.I,
        ):
            return False
    if scope.get("topic"):
        return qualifies(body_of(text, title), scope)
    return matches(body_of(text, title), scope)


def row_match(row, text):
    terms = set(re.findall(r"[a-z]{3,}", row["label"].lower())) - set(
        "maximum minimum acceptable expected selling monthly per limit rate operating project".split()
    )
    if row["label"] == "Geographic Restriction":
        return str(row["value"]).casefold() in text.casefold()
    if "margin" in terms:
        terms = {"margin"}
    return any(
        re.search(r"\b" + re.escape(word) + r"s?\b", text.lower()) for word in terms
    )


def citation(text):
    return hashlib.sha256(" ".join(text.lower().split()).encode()).hexdigest()[:20]


def same_research_record(left, right):
    # Preprints and conference copies can have distinct URLs, IDs and spacing.
    if (
        left.get("content_kind") != "abstract"
        or right.get("content_kind") != "abstract"
    ):
        return False
    words = re.findall(r"\w+", (left.get("title") or "").casefold())
    return len(words) >= 6 and words == re.findall(
        r"\w+", (right.get("title") or "").casefold()
    )


def current_evidence(hit):
    return (
        not hit["background"]
        and not hit.get("context_only")
        and hit.get("body_words", 0) >= MIN_BODY_WORDS
    )


def publishers(hits):
    return {
        (h.get("publisher") or "").casefold().split("·")[0].strip().removeprefix("www.")
        for h in hits
        if h.get("publisher")
    }


def needs_more(s):
    current = [hit for hit in s["hits"] if current_evidence(hit)]
    geography = s["scope"]["geography"]
    return (
        len(current) < 3
        or len(s["covered"]) < len(s["questions"])
        or len({h["document_id"] for h in current}) < 3
        or len(publishers(current)) < 2
        or any(
            x["required"] and x["status"] != "supported"
            for x in needs.support(s["scope"], current)
        )
        or bool(
            missing(
                s["scope"],
                [h for h in current if not geography or h["geography"] == geography],
            )
        )
        or bool(
            geography
            and len({h["document_id"] for h in current if h["geography"] == geography})
            < 3
        )
    )


async def retrieve(s):
    scope = s["scope"]
    hits = {h["id"]: dict(h) for h in s["hits"]}
    numbers = {o["id"]: o for o in s["numbers"]}
    trace = list(s["trace"])
    covered = set(s["covered"])
    n = s["round"]
    geo = scope["geography"]
    todo = [i for i in range(len(s["questions"])) if i not in covered]
    if 0 not in todo and (needs_more(s) or n == 1 and scope.get("numeric_queries")):
        todo.insert(0, 0)
    cutoff = s.get("cutoff", "")
    for i in todo:
        remaining = s.get("deadline", time.time() + 180) - time.time() - 30
        if remaining <= 0 and cutoff:
            trace.append(dict(stage="budget", reason="retrieval time exhausted"))
            break
        question = s["questions"][i]
        suffix = ["", s["expansion"], " ".join(scope["anchors"]) + " market trends"][n]
        query = (question["query"] + " " + suffix).strip()
        if n == 2 and scope.get("focus"):
            query = " ".join(
                [
                    scope["focus"],
                    geo,
                    *scope["required"],
                    *[
                        r["label"]
                        for r in s["scenario"]["assumptions"]
                        + s["scenario"]["constraints"]
                        if r["id"] in question["rows"]
                    ],
                ]
            ).strip()
        lookup = (
            scope.get("topic", "")
            if n == 2 and i == 0 and geo in ("", "Pakistan")
            else ""
        )
        if lookup in ("ai", "software") and "invoicing" in scope["required"]:
            lookup = "invoicing"
        elif lookup == "cybersecurity" and "small business" in scope["required"]:
            lookup = "small_business_security"
        subqueries = (
            needs.detailed_queries(scope, list(hits.values())) if i == 0 else []
        )
        if n == 1 and subqueries:
            query = subqueries[0]
        elif n == 1 and i == 0 and scope.get("numeric_queries"):
            query = scope["numeric_queries"][0]
        if i == 0:
            subqueries = searches(scope, n, subqueries)
        # Keep the final pass local. An intermediate wider search may
        # supply comparative context only if the user did not restrict it.
        wider = n == 1 and geo == "Pakistan" and not scope["hard_geography"] and i == 0
        unresolved = [
            x["key"]
            for x in needs.support(scope, list(hits.values()))
            if x["status"] != "supported"
        ]
        try:
            result = await asyncio.wait_for(
                ingestion.retrieve(
                    query if len(query) >= 3 else s["scenario"]["description"],
                    scope["domain"],
                    "" if wider else geo,
                    series_queries(scope, n) if i == 0 else [],
                    background=n == 2,
                    public_topic=lookup,
                    scope=dict(scope, unresolved=unresolved),
                    subqueries=subqueries,
                ),
                timeout=max(1, remaining),
            )
        except TimeoutError:
            if not cutoff:
                raise
            trace.append(dict(stage="budget", reason="retrieval time exhausted"))
            break
        cutoff = result["cutoff"]
        for o in result["observations"]:
            if (
                not geo
                or o["geography"] == geo
                or (
                    geo == "Pakistan" and o["geography"] == "Pakistan (17-city average)"
                )
            ):
                since = (
                    (datetime.fromisoformat(cutoff) - timedelta(days=365))
                    .date()
                    .isoformat()
                )
                period = str(o["period"])
                historical = (
                    not re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", period) or period < since
                )
                numbers[o["id"]] = dict(o, background=historical)
        refs = []
        for hit in result["evidence"]:
            m = hit["metadata"]
            text = hit["text"]
            body = body_of(text, m["title"])
            tier = needs.tier(scope, m, body)
            broader = tier == "outside_or_unknown" or (
                scope.get("locations") and tier != "requested_area"
            )
            direct = relevant(text, m["title"], scope)
            context = bool(broader or not direct)
            if context:
                if scope["hard_geography"] and broader:
                    continue
                if not (
                    direct
                    or relevant(text, m["title"], dict(scope, locations=[]))
                    or needs.related(scope, body)
                ):
                    continue
                if (
                    sum(
                        h.get("context_only", False)
                        and h.get("geographic_tier") == tier
                        for h in hits.values()
                    )
                    >= 3
                ):
                    continue
            rows = [
                r
                for r in s["scenario"]["assumptions"] + s["scenario"]["constraints"]
                if r["id"] in question["rows"]
            ]
            if rows and not all(row_match(r, body_of(text, m["title"])) for r in rows):
                continue
            ref = citation(text)
            # A transient registry excerpt and an indexed copy can have different IDs.
            if m.get("source_url"):
                other = next(
                    (
                        h
                        for h in hits.values()
                        if (
                            h.get("source_url") == m["source_url"]
                            or same_research_record(h, m)
                        )
                        and h["document_id"] != m["document_id"]
                    ),
                    None,
                )
                if other:
                    continue
            if (
                ref not in hits
                and sum(h["document_id"] == m["document_id"] for h in hits.values())
                >= 2
            ):
                continue
            item = hits.setdefault(
                ref,
                dict(
                    id=ref,
                    text=text,
                    origin="ingestion",
                    geographic_tier=tier,
                    context_only=context,
                    questions=[],
                    score=hit["rerank_score"],
                    body_words=hit["body_words"],
                    **{
                        k: m.get(k)
                        for k in [
                            "document_id",
                            "publisher",
                            "title",
                            "source_id",
                            "source_url",
                            "published_at",
                            "geography",
                            "background",
                            "content_kind",
                            "fulltext_source",
                            "section",
                            "page",
                            "rows",
                        ]
                    },
                ),
            )
            if i not in item["questions"]:
                item["questions"] = [*item["questions"], i]
            refs.append(ref)
        if any(
            current_evidence(hits[r]) and (not geo or hits[r]["geography"] == geo)
            for r in refs
        ):
            covered.add(i)
        trace.append(
            dict(
                stage="retrieve",
                round=n,
                query=query,
                subqueries=subqueries,
                geographic_search="comparative" if wider else "requested",
                question=i,
                refs=refs,
                cutoff=result["cutoff"],
                method=result["retrieval"],
                rejected_or_duplicate=len(result["evidence"]) - len(refs),
                excluded_short_candidates=result.get("excluded_short_candidates", 0),
            )
        )
    return dict(
        hits=list(hits.values()),
        numbers=list(numbers.values()),
        trace=trace,
        covered=sorted(covered),
        round=n + 1,
        cutoff=cutoff,
    )


def build(pool, saver, package, external=None):
    graph = StateGraph(State)

    async def initialize(state: State):
        return await planning.plan(pool, state)

    graph.add_node("plan", initialize)
    graph.add_node("retrieve", retrieve)
    graph.add_node("package", package)
    graph.add_edge(START, "plan")
    graph.add_edge("plan", "retrieve")
    if external:
        graph.add_node("discover", external)
        graph.add_edge("discover", "package")

    def route(s):
        if (s["round"] == 1 and s["scope"].get("numeric_queries")
                and s["trace"][-1]["stage"] != "budget"
                and not signals(s["hits"], s["numbers"], s["cutoff"], s["scope"]["geography"])):
            return "retrieve"
        if needs_more(s):
            if s["round"] < 3 and s["trace"][-1]["stage"] != "budget":
                return "retrieve"
            if external:
                return "discover"
        return "package"

    graph.add_conditional_edges("retrieve", route)
    graph.add_edge("package", END)
    return graph.compile(checkpointer=saver)
