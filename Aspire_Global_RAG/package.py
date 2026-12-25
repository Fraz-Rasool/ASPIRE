from Aspire_Common.usage import report

from . import config as cfg
from .planning import role
from .scenario import ROLES
from .graph import current_evidence, publishers
from .focus import missing
from .needs import support
from .numerical import signals


def assemble(s, usage):
    scenario = s["scenario"]
    scope = s["scope"]
    geo = scope["geography"]
    hits = [h for h in s["hits"] if h.get("body_words", 0) >= cfg.MIN_BODY_WORDS]
    needs = support(scope, hits)
    related = [h for h in hits if h.get("context_only")]
    hits = [h for h in hits if not h.get("context_only")]
    fresh = [h for h in hits if current_evidence(h)]
    local = [h for h in fresh if geo and h["geography"] == geo]
    docs = {h["document_id"] for h in fresh}
    covered = {
        question
        for hit in fresh
        if not geo or hit["geography"] == geo
        for question in hit["questions"]
    }
    coverage = len(covered) / len(s["questions"])
    gaps = missing(scope, local if geo else fresh)
    for row in needs:
        if (
            row["required"]
            and row["key"] not in scope.get("required", [])
            and row["status"] != "supported"
        ):
            gaps.append(row["key"])
    for place in scope.get("locations", []):
        if not any(place in h["text"].lower() for h in fresh):
            gaps.append(place)
    if scope.get("required"):
        coverage = (
            len(covered)
            + len(scope["required"])
            - min(len(gaps), len(scope["required"]))
        ) / (len(s["questions"]) + len(scope["required"]))
    limited = (
        bool(scope["issues"])
        or len(fresh) < 3
        or len(docs) < 3
        or len(publishers(fresh)) < 2
        or bool(gaps)
        or coverage < 1
        or bool(geo and len({h["document_id"] for h in local}) < 3)
    )
    issues = list(scope["issues"])
    if needs:
        required = [r for r in needs if r["required"]]
        coverage = (
            len(covered) + sum(r["status"] == "supported" for r in required)
        ) / (len(s["questions"]) + len(required))
    if related:
        issues.append(
            "Comparative references have a different scope or address only a related question. Exclude them from local conclusions."
        )
    if gaps:
        issues.append("Missing direct support for " + ", ".join(gaps) + ".")
    if fresh and len(publishers(fresh)) < 2:
        issues.append("Only one publisher. Seek independent corroboration.")
    if any(t["stage"] == "budget" for t in s["trace"]):
        issues.append("Retrieval reached the time limit. Partial coverage only.")
        limited = True
    if limited:
        issues.append(
            "Insufficient independent, local or on-topic evidence. Do not treat missing data as zero."
        )
    if any(o["background"] for o in s["numbers"]):
        issues.append(
            "Historical observations are background only. Do not use them as current prices."
        )
    if not s["numbers"]:
        issues.append("No matching validated numeric series.")
    if not s["trace"][0]["model_used"]:
        issues.append("Model unavailable. Used the scenario for query expansion.")
    if s["trace"][-1]["stage"] == "external":
        issues.extend(s["trace"][-1]["limitations"])

    def refs(i):
        return [h["id"] for h in hits if i in h["questions"]]

    assessments = []
    for row in scenario["assumptions"]:
        links = {
            r
            for i, q in enumerate(s["questions"])
            if row["id"] in q["rows"]
            for r in refs(i)
        }
        assessments.append(
            dict(
                id=row["id"],
                status="unverified" if links else "insufficient_evidence",
                candidate_refs=sorted(links),
            )
        )
    constraints = [
        dict(
            id=r["id"],
            status="applied_filter"
            if r["label"] == "Geographic Restriction" and not r["custom"]
            else "requires_feasibility_check",
        )
        for r in scenario["constraints"]
    ]
    contexts = {}
    for name in ROLES:
        relevant = {
            i
            for i, q in enumerate(s["questions"])
            if q["role"] == name or name == "ceo" or i == 0
        }
        contexts[name] = dict(
            decision_needs=[
                row for row in needs if name == "ceo" or row["role"] == name
            ],
            context_only_refs=[h["id"] for h in related],
            evidence_refs=[
                h["id"] for h in hits if relevant.intersection(h["questions"])
            ],
            observation_refs=[o["id"] for o in s["numbers"]],
            constraints=scenario["constraints"],
            assumptions=scenario["assumptions"],
            focus_rows=[
                r["id"]
                for kind in ("assumptions", "constraints")
                for r in scenario[kind]
                if role(r["label"], kind) == name
            ],
            limitations=issues,
        )
    return dict(
        schema_version="1.0",
        run_id=s["run"],
        scenario_id=scenario["scenario_id"],
        scenario=scenario,
        data_mode=cfg.VERSION if cfg.LIVE_MODE else "frozen",
        kb_version=cfg.VERSION,
        manifest=None if cfg.LIVE_MODE else cfg.MANIFEST,
        cutoff=s["cutoff"],
        prompt_version=cfg.PROMPT,
        evidence_policy=cfg.EVIDENCE_POLICY,
        domain=scope["domain"],
        subdomain=scenario["subdomain"],
        geography=geo,
        evidence=hits,
        comparative_context=related,
        decision_needs=needs,
        numeric_observations=s["numbers"],
        numeric_candidates=signals(hits, s["numbers"], s["cutoff"], geo),
        assumption_assessments=assessments,
        constraint_checks=constraints,
        agent_contexts=contexts,
        quality=dict(
            missing_facets=gaps,
            relevant_chunks=len(fresh),
            independent_documents=len(docs),
            distinct_publishers=len(publishers(fresh)),
            local_evidence_count=len(local),
            global_evidence_count=sum(
                h["geography"] not in (geo, "Unknown", "") for h in fresh
            ),
            coverage_score=round(coverage, 3),
            limited_evidence=limited,
            confidence_cap=0.6 if limited else None,
        ),
        limitations=issues,
        retrieval_trace=s["trace"],
        model_usage=usage,
    )


async def package(pool, s):
    return {"output": assemble(s, await report(pool, s["run"]))}
