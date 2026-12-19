import asyncio
import json
from types import SimpleNamespace

import pytest

from Aspire_Agents import adapter, finance, runner, worker
from Aspire_Common import llm_gateway as gateway

from .test_review import sample
from .test_tools import fixture


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        ("free", ["groq", "gemini", "openrouter"]),
        ("paid", ["primary", "secondary"]),
        ("fallback", ["groq", "gemini", "openrouter", "primary", "secondary"]),
    ],
)
def test_live_routes_without_network(monkeypatch, mode, expected):
    import litellm

    calls = []
    reservations = []
    for _, key in gateway.FREE:
        monkeypatch.setenv(key, "test-only")
    monkeypatch.setenv(
        "PAID_ROUTES",
        json.dumps(
            [
                {"model": name + "/test", "max_usd": "0.05", "key_env": "TEST_PROVIDER"}
                for name in ("primary", "secondary")
            ]
        ),
    )
    monkeypatch.setenv("TEST_PROVIDER", "test-only")
    monkeypatch.setenv("MONTHLY_USD", "1")
    assert gateway.paid_ready()

    async def reserve(pool, run, call, model, resource, *args):
        reservations.append(resource)
        return True

    async def noop(*args, **kwargs):
        pass

    async def send(**kwargs):
        calls.append(kwargs["model"].split("/")[0])
        if len(calls) < len(expected):
            raise TimeoutError()
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))],
            usage=SimpleNamespace(total_tokens=15),
            _hidden_params={"response_cost": 0.01},
        )

    monkeypatch.setattr(gateway, "reserve", reserve)
    monkeypatch.setattr(gateway, "settle", noop)
    monkeypatch.setattr(gateway, "pace", noop)
    monkeypatch.setattr(litellm, "acompletion", send)
    assert (
        asyncio.run(gateway.complete(None, "run", "job", [], mode, agent=True)) == "ok"
    )
    assert calls == expected
    assert reservations == [
        "usd" if provider in ("primary", "secondary") else "free"
        for provider in expected
    ]


def test_no_extra_constraint_and_limited_decision():
    packet = adapter.packets(fixture())["ceo"]
    payload = sample()
    payload.update(
        constraint_checks={"invented": "wrong"},
        missing_inputs=["local demand"],
        review={
            "stance": "investigate",
            "metric": "paid trials",
            "trigger": "stop if no orders",
            "objection": "demand unverified",
        },
    )
    result = runner.validate(json.dumps(payload), packet, {}, require_review=True)
    assert result.decision.constraint_checks == {}
    assert result.decision.confidence <= packet.cap
    payload["review"]["stance"] = "proceed"
    with pytest.raises(ValueError):
        runner.validate(json.dumps(payload), packet, {}, require_review=True)


def test_internal_cost_case():
    data = fixture()
    data["scenario"]["assumptions"] = []
    p = adapter.packets(data)["finance"]
    finance.calculate(p)
    assert p.missing == [] and p.calculations == []


def test_personalized_evidence():
    data = fixture()
    data["evidence"] = [{"id": str(i), "text": f"Source {i}"} for i in range(6)]
    ctx = data["agent_contexts"]["finance"]
    for context in data["agent_contexts"].values():
        context["evidence_refs"] = [h["id"] for h in data["evidence"]]
    ctx["decision_needs"] = [
        {
            "key": "cost",
            "status": "supported",
            "role": "finance",
            "evidence_refs": ["5"],
        }
    ]
    p = adapter.packets(data)["finance"]
    messages, refs = runner.prompt(p, worker.TASKS["finance"])
    assert refs["E1"] == "5"
    assert json.loads(messages[1]["content"])["E"]["E1"]["text"] == "Source 5"


def test_budget_cap_is_not_proof_of_affordability():
    data = fixture()
    data["scenario"]["constraints"] = [
        {
            "id": "cap",
            "label": "Maximum Investment Budget",
            "value": 90000,
            "currency": "PKR",
        }
    ]
    packet = adapter.packets(data)["finance"]
    payload = sample()
    payload.update(constraint_checks={"cap": "Within budget", "extra": "ignore"})
    result = runner.validate(json.dumps(payload), packet, {})
    assert set(result.decision.constraint_checks) == {"cap"}
    assert result.decision.constraint_checks["cap"].startswith("Unverified")
    assert "Total upfront investment" in result.decision.missing_inputs
