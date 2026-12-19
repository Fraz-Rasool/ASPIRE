from Aspire_Agents.adapter import packets
from Aspire_Agents.contracts import Result
from Aspire_Agents.tests.test_tools import fixture
from Aspire_Debate import recovery


async def test_one_missing_role_reused_across_resume(monkeypatch):
    output = fixture()

    def result(role):
        return Result(
            role=role,
            status="limited",
            decision={
                "recommendation": "Test a small batch",
                "alternative": "Wait",
                "claims": [],
                "assumptions": [],
                "missing_inputs": ["orders"],
                "confidence": 0.5,
                "constraint_checks": {},
            },
        )

    roles = {
        k: {**result(k).model_dump(), "packet": p.model_dump()}
        for k, p in packets(output).items()
    }
    del roles["finance"]
    job = {
        "id": "test",
        "policy": {"mode": "free"},
        "inputs": recovery.prepare(output, roles),
    }
    calls = []

    async def analyze(pool, request, packet, task):
        calls.append(packet.role)
        return result(packet.role)

    async def checkpoint(*args):
        pass

    monkeypatch.setattr(recovery.runner, "analyze", analyze)
    monkeypatch.setattr(recovery, "checkpoint", checkpoint)
    await recovery.recover(None, job)
    await recovery.recover(None, job)
    assert calls == ["finance"]
    assert not job["inputs"]["excluded"] and "finance" not in roles
