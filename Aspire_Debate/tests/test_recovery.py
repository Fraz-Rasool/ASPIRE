import asyncio

import pytest

from Aspire_Debate import graph, provider
from Aspire_Debate.debate import Debate

from .test_graph import sample


def test_pin_and_budget(monkeypatch):
    model = provider.llm_gateway.FREE[1][0]
    monkeypatch.setitem(provider.ACTIVE, "mode", "free")
    assert provider.policy_for({"pin": model})["pin"] == model
    with pytest.raises(ValueError):
        provider.policy_for({"pin": "paid/model"})
    monkeypatch.setitem(provider.ACTIVE, "mode", "paid")
    monkeypatch.setenv("PAID_ROUTES", "[]")
    with pytest.raises(RuntimeError):
        provider.policy_for({})


def test_resume_partial_round():
    job = sample(1)
    original = job["inputs"]["positions"]["ceo"]
    calls = []

    async def ask(n, role, messages, attempt):
        calls.append((n, role, attempt))
        if role == "check":
            raise RuntimeError("unavailable")
        return "malformed"

    async def save(*args):
        pass

    events = [{"round": 1, "stage": "ceo", "payload": original}]
    result = asyncio.run(graph.run(Debate(job, ask, save, events)))
    assert all(role != "ceo" for _, role, _ in calls)
    assert result["check"]["detection_error"] and result["stop"] == "round_limit"
    assert result["positions"]["finance"]["source"] == "carried"
    assert result["positions"]["ceo"] == original
    assert sum(role == "finance" for _, role, _ in calls) == 2


def test_no_false_agreement():
    async def offline(*args):
        raise RuntimeError()

    async def save(*args):
        pass

    result = asyncio.run(graph.run(Debate(sample(1, True), offline, save, [])))
    assert result["stop"] == "round_limit"


@pytest.mark.parametrize("mode", ["free", "fallback", "paid"])
def test_gateway_usage(monkeypatch, mode):
    async def complete(pool, rag, operation, messages, selected, pin, **kwargs):
        assert (rag, selected, pin) == ("parent", mode, "")
        assert operation == "m7-a-1-ceo-1-lease2" and kwargs["repair"]
        return "{}"

    monkeypatch.setattr(provider.llm_gateway, "complete", complete)
    job = {
        "id": "a",
        "rag_run_id": "parent",
        "attempts": 2,
        "policy": {"mode": mode, "pin": ""},
    }
    assert asyncio.run(provider.requester(None, job)(1, "ceo", [], 1)) == "{}"


def test_exhausted_pin_ends_without_fabricating_debate(monkeypatch):
    calls = []

    async def offline(*args, **kwargs):
        calls.append(1)
        raise RuntimeError("Required model unavailable")

    async def save(*args):
        pass

    monkeypatch.setattr(provider.llm_gateway, "complete", offline)
    job = sample()
    job.update(id="test", rag_run_id="parent", attempts=1)
    job["policy"].update(pin="one-model", mode="free")
    state = asyncio.run(graph.run(Debate(job, provider.requester(None, job), save, [])))
    assert state["stop"] == "model_unavailable" and state["number"] == 0
    assert state["check"]["detection_error"] == "PinnedModelUnavailable"
    assert calls == [1] and state["positions"] == job["inputs"]["positions"]
