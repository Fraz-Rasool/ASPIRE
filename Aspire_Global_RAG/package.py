from Aspire_Common.usage import report

from . import config as cfg
from .planning import role
from .scenario import ROLES


def assemble(s, usage):
    scenario = s["scenario"]
    scope = s["scope"]
    geo = scope["geography"]
    hits = s["hits"]
    fresh = [h for h in hits if not h["background"]]
    local = [h for h in fresh if geo and h["geography"] == geo]
    docs = {h["document_id"] for h in fresh}
    coverage = len(s["covered"]) / len(s["questions"])
    limited = (
        bool(scope["issues"])
        or len(fresh) < 3
        or len(docs) < 2
        or coverage < 1
        or bool(geo and len({h["document_id"] for h in local}) < 3)
    )
    issues = list(scope["issues"])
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
        domain=scope["domain"],
        subdomain=scenario["subdomain"],
        geography=geo,
        evidence=hits,
        numeric_observations=s["numbers"],
        assumption_assessments=assessments,
        constraint_checks=constraints,
        agent_contexts=contexts,
        quality=dict(
            relevant_chunks=len(fresh),
            independent_documents=len(docs),
            distinct_publishers=len({h["publisher"] for h in fresh if h["publisher"]}),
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
