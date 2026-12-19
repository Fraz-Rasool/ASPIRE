import json

from Aspire_Debate.debate import Debate
from Aspire_Debate.graph import run

from .test_graph import sample


async def test_targeted_round():
    job = sample(1, True)
    calls = []

    async def ask(n, role, messages, attempt):
        calls.append(role)
        if role == "check":
            if n:
                return '{"disputes":[]}'
            return (
                '{"disputes":[{"left":"product","right":"finance","issue":"timing"}]}'
            )
        return json.dumps(
            {
                "stance": "pilot",
                "reason": "Make the pilot conditional",
                "objection": "cost",
                "refs": [],
                "addressed": ["finance-product-reasoning"],
            }
        )

    async def save(*args):
        pass

    state = await run(Debate(job, ask, save, []))
    assert sorted(calls) == ["check", "check", "finance", "product"]
    assert state["positions"]["marketing"]["source"] == "unchanged"
    assert state["stop"] == "consensus"


async def test_missing_evidence_stops():
    job = sample()
    for p in job["inputs"]["positions"].values():
        p.update(limited=True, gaps=["supplier quote"])

    async def ask(n, role, messages, attempt):
        assert role == "check"
        return '{"disputes":[]}'

    async def save(*args):
        pass

    state = await run(Debate(job, ask, save, []))
    assert state["stop"] == "evidence_required" and state["number"] == 0
