import asyncio
import json

import pytest

from Aspire_Debate.configuration import WEIGHTS, settings
from Aspire_Debate.consensus import score
from Aspire_Debate.debate import Debate
from Aspire_Debate.fusion import fuse
from Aspire_Debate.graph import run


def sample(n=2, unanimous=False):
    positions = {}
    for r in WEIGHTS:
        positions[r] = {
            "role": r,
            "reason": "Review the launch",
            "stance": "pilot" if unanimous or r != "finance" else "defer",
            "source": "review",
            "refs": [],
            "limited": False,
            "cap": 1,
            "gaps": [],
            "objection": "Check cash",
            "constraints": {},
        }
    return {
        "policy": {"weights": WEIGHTS, "max_rounds": n},
        "inputs": {
            "positions": positions,
            "scenario": {"constraints": [], "assumptions": [], "geography": "Pakistan"},
            "proposal": "Launch the pilot",
            "sources": {r: {} for r in positions},
            "limitations": [],
            "excluded": [],
        },
    }


def test_formula():
    ps = {
        r: {"stance": s}
        for r, s in zip(WEIGHTS, ["proceed", "reject", "pilot", "investigate"])
    }
    result = score(ps, WEIGHTS)
    assert result["stance"] == pytest.approx(0.1)
    assert result["agreement"] == pytest.approx(1 - (0.546875**0.5))
    del ps["product"]
    assert score(ps, WEIGHTS)["stance"] == pytest.approx(0.125)
    assert (
        score({"finance": {"stance": "reject"}, "ceo": {"stance": "reject"}}, WEIGHTS)[
            "agreement"
        ]
        == 1
    )
    with pytest.raises(ValueError):
        score({"finance": {"stance": "reject"}}, WEIGHTS)


@pytest.mark.parametrize(
    "maximum,resolve,unanimous,expected",
    [
        (1, False, False, 1),
        (2, False, False, 2),
        (3, False, False, 3),
        (3, True, False, 1),
        (3, False, True, 0),
    ],
)
def test_loop(maximum, resolve, unanimous, expected):
    job = sample(maximum, unanimous)
    events = []

    async def save(n, k, payload):
        events.append((n, k))

    async def ask(n, role, messages, attempt):
        if role == "check":
            return '{"disputes":[]}'
        data = json.loads(messages[1]["content"])
        assert data["positions"]["finance"]["stance"] == "defer"
        return json.dumps(
            {
                "stance": "pilot" if resolve else data["positions"][role]["stance"],
                "reason": "Review demand before expansion",
                "objection": "Cost",
                "refs": [],
                "addressed": [next(iter(data["issues"]))],
            }
        )

    result = fuse(job, asyncio.run(run(Debate(job, ask, save, []))))
    assert result["rounds"] == expected
    assert result["stop_reason"] == (
        "consensus" if resolve or unanimous else "round_limit"
    )
    assert len(events) == 1 + 5 * expected
    assert bool(result["conflicts"]) == (not resolve and not unanimous)


def test_budget():
    job = sample(unanimous=True)
    inputs = job["inputs"]
    inputs["scenario"]["constraints"] = [
        {"id": "c", "label": "Maximum Investment Budget"}
    ]
    for p in inputs["positions"].values():
        p["constraints"] = {"c": "within budget"}
    state = {
        "number": 0,
        "stop": "consensus",
        "check": {"conflicts": {}, "detection_error": None},
        "positions": inputs["positions"],
    }
    assert fuse(job, state)["constraints"]["c"] == "unverified"
    inputs["positions"]["finance"]["constraints"]["c"] = "exceeds budget"
    assert fuse(job, state)["constraints"]["c"] == "violated"


@pytest.mark.parametrize("value", ["0", "4", "1.5", "three"])
def test_invalid_rounds(monkeypatch, value):
    monkeypatch.setenv("DEBATE_MAX_ROUNDS", value)
    with pytest.raises(ValueError):
        settings()
