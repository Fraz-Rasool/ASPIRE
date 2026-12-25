"""One immutable decision question and validated source IDs for the whole debate."""

import re

from Aspire_Agents.contracts import Packet, Result
from Aspire_Agents.quantitative import quantities
from Aspire_Global_RAG.scenario import ROLES, Scenario

from .contracts import Position


def legacy_stance(text):
    # Conservative mapping for pre-review runs. Keep the original wording available.
    if re.search(
        r"\b(?:do not|don't|cannot|can't|should not|avoid|never|no)\s+(?:recommend\s+)?(?:proceed|launch|approve|expand|pilot|start|commit)\b",
        text[:150],
        re.IGNORECASE,
    ):
        return "defer"
    for label, terms in [
        ("reject", "reject|abandon|cancel|avoid entirely"),
        ("defer", "defer|delay|pause|hold off|postpone|do not proceed"),
        ("pilot", "pilot|trial|small batch|limited rollout|prototype"),
        ("investigate", "investigate|validate|research|verify|assess"),
        ("proceed", "proceed|launch|approve|expand"),
    ]:
        if re.search(r"\b(" + terms + r")\b", text[:150], re.IGNORECASE):
            return label
    return "investigate"


def adapt(output, roles, *, minimum=2):
    scenario = Scenario.model_validate(output["scenario"])
    proposal = f"{scenario.title} — {scenario.description}"
    if not scenario.title.strip() or len(set(re.findall(r"\w+", proposal))) < 2:
        raise ValueError("Missing shared business proposal")
    positions = {}
    numeric = {}
    sources = {}
    invalid = []
    for role in ROLES:
        row = roles.get(role)
        if not row or not row.get("decision"):
            invalid.append(role)
            continue
        try:
            packet = Packet.model_validate(row["packet"])
            result = Result.model_validate(
                {k: v for k, v in row.items() if k != "packet"}
            )
            d = result.decision
            if (
                not d
                or result.role != role
                or packet.role != role
                or packet.scenario != scenario
            ):
                raise ValueError("Incompatible saved decision")
            valid = {
                x["id"]: x
                for x in packet.evidence
                + packet.observations
                + packet.benchmarks
                + packet.calculations
            }
            refs = list(dict.fromkeys(ref for claim in d.claims for ref in claim.refs))
            if set(refs) - valid.keys() or set(d.constraint_checks) != {
                c.id for c in scenario.constraints
            }:
                raise ValueError("Unresolved saved references")
            review = d.review
            limited = packet.limited or result.status == "limited"
            stance = review.stance if review else legacy_stance(d.recommendation)
            if limited and stance == "proceed":
                if review:
                    raise ValueError("Limited evidence cannot support a full launch")
                stance = "investigate"
            pos = Position(
                role=role,
                stance=stance,
                metric=review.metric if review else None,
                trigger=review.trigger if review else None,
                reason=d.recommendation,
                objection=review.objection if review else d.alternative,
                refs=refs,
                constraints=d.constraint_checks,
                gaps=d.missing_inputs,
                cap=min(packet.cap, 0.6 if limited else 1),
                limited=limited,
                source="review" if review else "legacy",
            )
        except (ValueError, TypeError, KeyError):
            invalid.append(role)
            continue
        positions[role] = {
            **pos.model_dump(),
            "claims": [claim.model_dump() for claim in d.claims],
        }
        sources[role] = valid
        # Recompute from the stored packet, including legacy runs. Free text
        # and edited decision payloads cannot introduce numerical inputs.
        numeric[role] = [q.model_dump() for q in quantities(packet)]
    if len(positions) < minimum:
        raise ValueError(
            "At least two valid M6 positions on the same proposal are required"
        )
    return {
        "proposal": proposal,
        "scenario": scenario.model_dump(),
        "positions": positions,
        "quantities": numeric,
        "excluded": invalid,
        "sources": sources,
        "limitations": output.get("limitations", []),
    }
