import asyncio
import hashlib
import re
import time
from datetime import datetime, timedelta
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from . import ingestion, planning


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
    if set(scope["anchors"]) & {"fragrance", "perfume"} and not scope.get("automotive"):
        if re.search(
            r"air freshener|car perfume|vent clip|hanging perfume card|car diffuser",
            title,
            re.I,
        ):
            return False
    return matches(title + " " + body, scope)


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


def needs_more(s):
    return (
        sum(not h["background"] for h in s["hits"]) < 3
        or len(s["covered"]) < len(s["questions"])
        or len({h["document_id"] for h in s["hits"]}) < 2
    )


async def retrieve(s):
    scope = s["scope"]
    hits = {h["id"]: dict(h) for h in s["hits"]}
    numbers = {o["id"]: o for o in s["numbers"]}
    trace = list(s["trace"])
    covered = set(s["covered"])
    n = s["round"]
    geo = scope["geography"]
    todo = [i for i in range(len(s["questions"])) if i not in covered] or [0]
    cutoff = s.get("cutoff", "")
    for i in todo:
        remaining = s.get("deadline", time.time() + 180) - time.time() - 30
        if remaining <= 0 and cutoff:
            trace.append(dict(stage="budget", reason="retrieval time exhausted"))
            break
        question = s["questions"][i]
        suffix = ["", s["expansion"], " ".join(scope["anchors"]) + " market trends"][n]
        query = (question["query"] + " " + suffix).strip()
        try:
            result = await asyncio.wait_for(
                ingestion.retrieve(
                    query if len(query) >= 3 else s["scenario"]["description"],
                    scope["domain"],
                    geo if scope["hard_geography"] or n == 0 else "",
                    scope["metrics"] if i == 0 else [],
                    background=n == 2,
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
            if not relevant(text, m["title"], scope) or (
                scope["hard_geography"] and m["geography"].casefold() != geo.casefold()
            ):
                continue
            rows = [
                r
                for r in s["scenario"]["assumptions"] + s["scenario"]["constraints"]
                if r["id"] in question["rows"]
            ]
            if rows and not all(row_match(r, text) for r in rows):
                continue
            ref = citation(text)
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
                    questions=[],
                    score=hit["rerank_score"],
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
            not hits[r]["background"] and (not geo or hits[r]["geography"] == geo)
            for r in refs
        ):
            covered.add(i)
        trace.append(
            dict(
                stage="retrieve",
                round=n,
                query=query,
                question=i,
                refs=refs,
                cutoff=result["cutoff"],
                method=result["retrieval"],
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
        if needs_more(s):
            if s["round"] < 3 and s["trace"][-1]["stage"] != "budget":
                return "retrieve"
            if external:
                return "discover"
        return "package"

    graph.add_conditional_edges("retrieve", route)
    graph.add_edge("package", END)
    return graph.compile(checkpointer=saver)
