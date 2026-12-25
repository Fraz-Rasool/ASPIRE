"""Resolve saved RAG IDs without treating comparisons as direct evidence."""

from Aspire_Global_RAG.scenario import ROLES, Scenario

from .contracts import Packet
from Aspire_Global_RAG.numerical import signals


def resolve(items, refs):
    index = {r["id"]: r for r in items}
    if len(index) != len(items) or any(ref not in index for ref in refs):
        raise ValueError("Missing or ambiguous RAG reference")
    return [index[k] for k in dict.fromkeys(refs)]


def packets(output):
    scenario = Scenario.model_validate(output["scenario"])
    quality = output["quality"]
    limited = quality["limited_evidence"]
    cap = quality.get("confidence_cap")
    cap = min(1 if cap is None else cap, 0.6 if limited else 1)
    result = {}
    numbers = output.get("numeric_candidates")
    if numbers is None:
        numbers = signals(output["evidence"],output.get("numeric_observations",[]),
                          output.get("cutoff",""),output.get("geography",""))
    for role in ROLES:
        ctx = output["agent_contexts"][role]
        hits = resolve(output["evidence"], ctx["evidence_refs"])
        compared = resolve(
            output.get("comparative_context", []), ctx.get("context_only_refs", [])
        )
        obs = resolve(
            output.get("numeric_observations", []), ctx.get("observation_refs", [])
        )
        direct = [
            h
            for h in hits
            if not h.get("background")
            and not h.get("context_only")
            and h.get("body_words", 30) >= 30
        ]
        context = compared + [h for h in hits if h not in direct]
        ids = [h["id"] for h in hits + compared + obs]
        if len(ids) != len(set(ids)):
            raise ValueError("Overlapping reference groups")
        result[role] = Packet(
            numeric_candidates=[v for v in numbers if v["refs"][0] in ids],
            role=role,
            scenario=scenario,
            domain=output.get("domain") or scenario.domain,
            geography=output.get("geography") or scenario.geography,
            evidence=direct,
            context=context,
            observations=obs,
            needs=ctx.get("decision_needs", []),
            focus_rows=ctx.get("focus_rows", []),
            limitations=list(
                dict.fromkeys(
                    output.get("limitations", []) + ctx.get("limitations", [])
                )
            ),
            limited=limited or not direct,
            cap=min(cap, 1 if direct else 0.6),
        )
    return result
