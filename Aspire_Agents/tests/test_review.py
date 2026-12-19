import asyncio
import json

import pytest

from Aspire_Agents import adapter, finance, retrieve, runner

from .test_tools import fixture


def sample():
    return {
        "recommendation": "Start small",
        "alternative": "Wait",
        "claims": [],
        "assumptions": [],
        "constraint_checks": {},
        "missing_inputs": [],
        "confidence": 0.99,
    }


def test_evidence_and_cap():
    data = fixture()
    data["evidence"][0].update(background=False, body_words=50)
    p = adapter.packets(data)["finance"]
    _, refs = runner.prompt(p, finance.TASK)
    for ref in ["E9", "ceo-12", "E1"]:
        raw = json.dumps(dict(sample(), claims=[{"text": "Check", "refs": [ref]}]))
        if ref != "E1":
            with pytest.raises(ValueError):
                runner.validate(raw, p, refs)
        else:
            d = runner.validate(raw, p, refs).decision
            assert d.confidence == 0.6 and d.claims[0].refs == ["past"]


@pytest.mark.parametrize(
    "amount",
    ["PKR 80,000", "Rs. 80000", "USD 600", "PKR 600 thousand", "80,000 rupees"],
)
def test_reject_invented_budget(amount):
    p = adapter.packets(fixture())["finance"]
    with pytest.raises(ValueError):
        runner.validate(
            json.dumps(dict(sample(), recommendation="Spend " + amount)), p, {}
        )
    assert runner.validate(
        json.dumps(dict(sample(), recommendation="Price PKR 600")), p, {}
    )


def test_missing_knowledge(monkeypatch):
    ps = adapter.packets(fixture())

    async def missing(*a, **kw):
        raise retrieve.httpx.ConnectError("offline")

    monkeypatch.setattr(retrieve.httpx.AsyncClient, "post", missing)
    asyncio.run(retrieve.enrich(ps))
    assert all(not p.methods and p.limitations for p in ps.values())
    assert not finance.benchmarks(ps["finance"], None)


def test_provider_unavailable(monkeypatch):
    async def offline(*args, **kwargs):
        raise RuntimeError("offline")

    monkeypatch.setattr(runner.llm_gateway, "complete", offline)
    job = {"id": "agent-id", "rag_run_id": "rag-id", "policy": {"mode": "free"}}
    with pytest.raises(RuntimeError):
        asyncio.run(
            runner.analyze(
                None, job, adapter.packets(fixture())["finance"], finance.TASK
            )
        )


def test_constraint_coverage():
    data = fixture()
    data["scenario"]["constraints"] = [
        {
            "id": "c2",
            "label": "Maximum Investment Budget",
            "value": 2000,
            "currency": "PKR",
        }
    ]
    p = adapter.packets(data)["finance"]
    with pytest.raises(ValueError):
        runner.validate(json.dumps(sample()), p, {})
    assert runner.validate(
        json.dumps(dict(sample(), constraint_checks={"c2": "Needs startup costs"})),
        p,
        {},
    )


def test_lease_and_repair(monkeypatch):
    calls = []

    async def answer(pool, parent, op, messages, *args, **kw):
        calls.append(op)
        if len(calls) == 1:
            return json.dumps(dict(sample(), method_ids=["wrong"]))
        assert "method_ids" in messages[-1]["content"]
        return json.dumps(sample())

    monkeypatch.setattr(runner.llm_gateway, "complete", answer)
    job = {
        "id": "run",
        "rag_run_id": "parent",
        "attempts": 2,
        "policy": {"mode": "free"},
    }
    result = asyncio.run(
        runner.analyze(None, job, adapter.packets(fixture())["finance"], finance.TASK)
    )
    assert result.decision and calls == ["run-finance-0-lease2", "run-finance-1-lease2"]


def test_pinned_retry(monkeypatch):
    import litellm

    gateway = runner.llm_gateway
    calls = []

    async def fail(**kwargs):
        calls.append(kwargs["model"])
        raise TimeoutError()

    async def noop(*a, **kw):
        return True

    monkeypatch.setattr(litellm, "acompletion", fail)
    monkeypatch.setattr(gateway, "reserve", noop)
    monkeypatch.setattr(gateway, "settle", noop)
    monkeypatch.setattr(gateway.asyncio, "sleep", noop)
    model, key = gateway.FREE[0]
    monkeypatch.setenv(key, "fixture")
    with pytest.raises(RuntimeError):
        asyncio.run(gateway.complete(None, "run", "op", [], "free", model, agent=True))
    assert calls == [model, model]


@pytest.mark.parametrize(
    "price,quote", [("Rs. 47,999", "PKR 47999"), ("$50 million", "USD 50000000")]
)
def test_quote_price_only_from_cited_source(price, quote):
    data = fixture()
    data["evidence"][0].update(
        background=False, body_words=51, text="Offered at " + price
    )
    data["evidence"].append(
        {"id": "other", "body_words": 40, "text": "Unrelated source"}
    )
    data["agent_contexts"]["product"]["evidence_refs"].append("other")
    packet = adapter.packets(data)["product"]
    _, refs = runner.prompt(packet, "Product")
    payload = dict(
        sample(), claims=[{"text": "Reported amount " + quote, "refs": ["E1"]}]
    )
    assert runner.validate(json.dumps(payload), packet, refs).decision
    payload["claims"][0]["refs"] = ["E2"]
    with pytest.raises(runner.UnsupportedAmount):
        runner.validate(json.dumps(payload), packet, refs)
    payload["claims"][0]["refs"] = ["E1"]
    payload["recommendation"] = "Our budget is " + quote
    with pytest.raises(runner.UnsupportedAmount):
        runner.validate(json.dumps(payload), packet, refs)
