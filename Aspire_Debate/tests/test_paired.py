from copy import deepcopy

import httpx
import pytest

from Aspire_Debate.fusion import fuse
from Aspire_Debate.paired import compare, report

from .test_graph import sample


def test_matched_runs_and_exclusions(tmp_path):
    job = sample(1, True)
    ps = job["inputs"]["positions"]
    policy = {
        **job["policy"],
        "pin": "fixed",
        "mode": "free",
        "evaluation": False,
        "prompt": "baseline",
    }
    check = {"conflicts": {}, "detection_error": None}
    state = {"number": 0, "positions": ps, "stop": "consensus", "check": check}
    old = {
        "id": "old",
        "agent_run_id": "agent",
        "rag_run_id": "rag",
        "initial": ps,
        "status": "complete",
        "round": 0,
        "proposal": "Test launch",
        "policy": policy,
        "usage": [],
        "output": fuse(job, state),
        "events": [{"stage": "check", "round": 0, "payload": check}],
        "created": "2026-01-01T00:00:00",
        "finished": "2026-01-01T00:00:01",
    }
    new = deepcopy(old)
    new["id"] = "new"
    new["policy"]["prompt"] = "candidate"
    case = {
        "case": "test",
        "group": "pilot",
        "agent": "agent",
        "rag": "rag",
        "pin": "fixed",
        "debate": "old",
        "candidate": "new",
    }
    assert compare(case, old, new)["matched"]

    def serve(request):
        data = {
            "old": old,
            "new": new,
            "agent": {
                "roles": {
                    role: {
                        "packet": {
                            "evidence": [],
                            "observations": [],
                            "benchmarks": [],
                            "calculations": [],
                            "scenario": {},
                        }
                    }
                    for role in ps
                }
            },
        }
        return httpx.Response(200, json=data[request.url.path.split("/")[-1]])

    with httpx.Client(
        base_url="http://testserver", transport=httpx.MockTransport(serve)
    ) as client:
        report(client, tmp_path, [case])
        ratings = tmp_path / "ratings.csv"
        ratings.write_text("Reviewer annotation")
        report(client, tmp_path, [case])
        assert ratings.read_text() == "Reviewer annotation"
        assert "baseline" not in (tmp_path / "blind.json").read_text()

    new["events"][0]["payload"]["detection_error"] = "TimeoutError"
    assert not compare(case, old, new)["matched"]
    new["initial"]["ceo"]["stance"] = "reject"
    with pytest.raises(ValueError):
        compare(case, old, new)
