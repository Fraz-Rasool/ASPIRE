import asyncio
import json

import pytest

from Aspire_Agents.adapter import packets
from Aspire_Agents.tests.test_tools import fixture
from Aspire_Debate import graph, provider
from Aspire_Debate.adapter import adapt, legacy_stance
from Aspire_Debate.constraints import assessment
from Aspire_Debate.contradictions import Findings, identify
from Aspire_Debate.debate import Debate
from Aspire_Debate.fusion import fuse

from .test_graph import sample


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("The deadline is not met", "violated"),
        ("The maximum cost is not satisfied", "violated"),
        ("Potentially within budget if demand grows", "unverified"),
        ("The rule is not yet met", "unverified"),
        ("No evidence the requirement is met", "unverified"),
        ("Delivery meets the deadline", "satisfied"),
    ],
)
def test_constraints(text, expected):
    assert assessment(text) == expected


def test_legacy_limit_and_source_scope():
    output = fixture()
    roles = {}
    for role, packet in packets(output).items():
        roles[role] = {
            "packet": packet.model_dump(),
            "role": role,
            "status": "limited",
            "decision": {
                "recommendation": "Launch the product",
                "alternative": "Wait",
                "claims": [],
                "assumptions": [],
                "constraint_checks": {},
                "missing_inputs": ["demand"],
                "confidence": 0.5,
            },
        }
    roles["ceo"]["packet"]["scenario"]["title"] = "Other proposal"
    roles["finance"]["decision"]["claims"] = [
        {"text": "Made-up claim", "refs": ["past"]}
    ]
    inputs = adapt(output, roles)
    assert set(inputs["excluded"]) == {"finance", "ceo"}
    assert inputs["positions"]["product"]["stance"] == "investigate"
    assert legacy_stance("Do not launch now") == "defer"
    del roles["marketing"]
    with pytest.raises(ValueError, match="two valid"):
        adapt(output, roles)


def test_pair_validation():
    ps = sample()["inputs"]["positions"]
    ps["ceo"]["refs"] = ["claim-1"]
    ps["finance"]["refs"] = ["claim-2"]
    findings = Findings(
        disputes=[{"left": "finance", "right": "ceo", "issue": "Launch timing"}]
    )
    issues = identify(ps, findings)
    assert issues["ceo-finance-reasoning"]["refs"] == ["claim-1", "claim-2"]
    assert "ceo-finance-stance" in issues
    del ps["finance"]
    with pytest.raises(ValueError):
        identify(ps, findings)


async def ignore(*args):
    pass


def test_role_citation_repair_and_round_isolation():
    job = sample()
    data = job["inputs"]
    data["positions"]["finance"]["refs"] = ["own", "second"]
    data["sources"]["finance"] = {
        "own": {"text": "Margins"},
        "second": {"text": "Cash"},
    }
    data["positions"]["finance"]["limited"] = True
    issues = {"conflicts": {"cash": {"issue": "Cash risk"}}}
    calls = []

    async def ask(n, role, messages, attempt):
        calls.append((n, attempt))
        assert list(json.loads(messages[1]["content"])["sources"]) == ["S1", "S2"]
        return json.dumps(
            {
                "reason": "Require a cash test S99"
                if n == 2 and not attempt
                else f"Require a cash test S{n}",
                "objection": "Timing",
                "stance": "defer",
                "refs": ["other-role" if attempt == 0 and n == 1 else f"S{n}"],
                "addressed": ["cash"],
            }
        )

    debate = Debate(job, ask, ignore, [])
    first = asyncio.run(debate.revise(1, "finance", data["positions"], issues))
    assert first["refs"] == ["own"]
    second = asyncio.run(
        debate.revise(2, "finance", {**data["positions"], "finance": first}, issues)
    )
    assert second["refs"] == ["second"]
    assert calls == [(1, 0), (1, 1), (2, 0), (2, 1)]


def test_failed_rebuttal_does_not_create_consensus():
    job = sample(1)

    async def ask(n, role, messages, attempt):
        if role == "check":
            return '{"disputes":[]}'
        if role == "finance":
            raise RuntimeError("Offline")
        return json.dumps(
            {
                "stance": "defer",
                "reason": "Check cash before launch",
                "objection": "Delay",
                "refs": [],
                "addressed": [next(iter(json.loads(messages[1]["content"])["issues"]))],
            }
        )

    result = fuse(job, asyncio.run(graph.run(Debate(job, ask, ignore, []))))
    assert result["agreement"] == 1 and result["stop_reason"] == "round_limit"
    assert result["carried"] == ["finance"] and result["review_required"]


def test_invalid_routes_fail_before_charging(monkeypatch):
    monkeypatch.setitem(provider.ACTIVE, "mode", "fallback")
    monkeypatch.setenv("PAID_ROUTES", '[{"model":"placeholder"}]')
    with pytest.raises(RuntimeError, match="PAID_ROUTES"):
        provider.policy_for({})
