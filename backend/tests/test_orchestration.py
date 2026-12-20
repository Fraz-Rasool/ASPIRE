"""The external boundary uses only synthetic requests and an in-memory HTTP transport."""

import asyncio
import json
from copy import deepcopy
from time import monotonic
from uuid import UUID, uuid4

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.websockets import WebSocketDisconnect
from test_auth import PASSWORD, bearer, verified
from test_business import scenario_input

from app.config import Settings
from app.db.session import engine_for, selector_loop, sessions_for
from app.main import create_app
from app.orchestration import HttpsOrchestrator, StageReply
from app.security.business import BusinessCipher
from app.services.outputs import Output
from app.services.runs import FIXTURE_RESULT, STAGES
from app.worker import claim, process_stage

pytest_plugins = ["test_auth"]


def sample():
    value = deepcopy(FIXTURE_RESULT)
    del value["durationSeconds"]
    value["recommendation"]["decision"] = "Contract test recommendation"
    return value


@pytest.mark.parametrize(
    "path,value",
    [
        ("confidence.score", 1.2),
        ("recommendation.decision", "  "),
        ("agents.1.role", "ceo"),
        ("consensus.rounds", 4),
        ("risk.level", "High"),
        ("simulation.cases.0.probability", 0.99),
        ("evidence.chunks", 2),
        ("reasoning.steps", []),
        ("agents.0.sources", ["missing"]),
        ("analytics.trend.observations.0.date", "2026-02-31"),
        ("analytics.agents.rounds.0.round", 3),
        ("analytics.confidence.uncapped", 0.1),
        ("analytics.evidence.0.sourceId", "missing"),
        ("analytics.simulation.distribution.bins.0.upper", -999999),
        ("evidence.sources.0.url", "https://name:password@example.com"),
        ("fixture", True),
    ],
)
def test_reject_inconsistent_result(path, value):
    data = sample()
    item = data
    *parts, last = path.split(".")
    for name in parts:
        item = item[int(name)] if name.isdigit() else item[name]
    item[last] = value
    with pytest.raises(ValidationError):
        Output.model_validate(data)


def test_remote_configuration():
    config = {
        "_env_file": None,
        "database_url": "postgresql://127.0.0.1/aspire_test",
        "jwt_signing_key": "a" * 48,
        "aspire_bff_key": "b" * 48,
        "aspire_data_key": "de" * 32,
        "aspire_orchestrator_url": "https://worker.example",
        "aspire_orchestrator_key": "c" * 48,
        "aspire_dev_runner": False,
    }
    for changes in (
        {"aspire_dev_runner": True},
        {"aspire_orchestrator_url": "http://worker.example"},
        {"aspire_orchestrator_key": "b" * 48},
        {"aspire_orchestrator_key": None},
    ):
        with pytest.raises(ValidationError):
            Settings(**{**config, **changes})
    with pytest.raises(ValidationError):
        StageReply(
            version=1,
            runId=uuid4(),
            stage="agents",
            attempt=1,
            status="completed",
            result=Output.model_validate(sample()),
        )


def start(client, owner):
    headers = bearer(owner)
    data = scenario_input()
    saved = client.post("/api/scenarios", json=data, headers=headers).json()
    route = "/api/analyses"
    body = {"scenario_id": saved["id"], "request_key": str(uuid4())}
    response = client.post(route, json=body, headers=headers)
    assert response.status_code == 202
    return response.json()["runId"], saved["id"], headers


def remote(client):
    settings = client.app.state.settings
    settings.aspire_dev_runner = False
    settings.aspire_orchestrator_url = "https://worker.example"
    from pydantic import SecretStr

    settings.aspire_orchestrator_key = SecretStr("c" * 48)
    return settings


def test_remote_lifecycle_and_restart(app_client, monkeypatch):
    client, mail, clock, url = app_client
    _, owner = verified(client, mail)
    config = remote(client)
    run, scenario, headers = start(client, owner)
    path = "/api/analyses/" + run
    updated = scenario_input(
        description="The updated decision must never replace the first saved analysis input."
    )
    assert client.put(
        "/api/scenarios/" + scenario, headers=headers, json={**updated, "version": 1}
    ).is_success
    calls = []

    def transport(request):
        data = json.loads(request.content)
        calls.append(
            (
                data,
                request.headers["Idempotency-Key"],
                request.headers["Authorization"] == "Bearer " + "c" * 48,
            )
        )
        reply = {key: data[key] for key in ("runId", "stage", "version", "attempt")}
        if data["stage"] == "agents" and data["attempt"] == 1:
            reply.update(status="failed", failure="provider")
        else:
            reply.update(status="completed")
            if data["stage"] == STAGES[-1]:
                reply["result"] = sample()
        return httpx.Response(200, json=reply)

    runner = HttpsOrchestrator(config, httpx.MockTransport(transport))
    cipher = BusinessCipher(config.aspire_data_key)

    async def process(count):
        engine = engine_for(config.sqlalchemy_database_url)
        sessions = sessions_for(engine)
        try:
            for _ in range(count):
                row = await claim(sessions, clock, external=True)
                assert row and row["id"] == UUID(run)
                await process_stage(sessions, row, runner, cipher, clock)
        finally:
            await engine.dispose()

    ticket = client.post(path + "/ticket", headers=headers).json()["ticket"]
    with client.websocket_connect(
        "/ws/runs/" + run,
        subprotocols=["aspire.run.v1", "ticket." + ticket],
        headers={"Origin": config.aspire_public_origin},
    ) as socket:
        assert socket.receive_json()["snapshot"]["revision"] == 0
        with asyncio.Runner(loop_factory=selector_loop) as loop:
            loop.run(process(1))
        began = monotonic()
        first = socket.receive_json()["snapshot"]
        if first["revision"] == 1:
            first = socket.receive_json()["snapshot"]
        assert first["revision"] == 2 and monotonic() - began < 2
        assert client.get(path, headers=headers).json() == first
    with asyncio.Runner(loop_factory=selector_loop) as loop:
        loop.run(process(7))
    assert [d["stage"] for d, _, _ in calls] == [STAGES[0], "agents", *STAGES[1:]]
    assert len({key for _, key, _ in calls}) == 8
    assert all(
        auth
        and d["scenario"] == {k: v for k, v in scenario_input().items() if k != "status"}
        and d["scenarioVersion"] == 1
        and d["runId"] == run
        for d, _, auth in calls
    )
    with psycopg.connect(url.value) as db:
        stored = db.execute("SELECT payload FROM analysis_results WHERE run_id=%s", (run,)).fetchone()[0]
        assert set(stored) == {"sealed"} and "recommendation" not in str(stored)
    with TestClient(
        create_app(config, mail, clock), backend_options={"loop_factory": selector_loop}
    ) as reopened:
        reopened.headers["X-ASPIRE-BFF-Key"] = config.aspire_bff_key.get_secret_value()
        result = reopened.get(path + "/results", headers=headers).json()
        assert "fixture" not in result and result["recommendation"] == sample()["recommendation"]
        assert result["scenario"]["description"] == scenario_input()["description"]
        assert (
            reopened.get("/api/analyses", headers=headers).json()["items"][0]["result"]["confidence"]
            == result["confidence"]["score"]
        )
        pdf = reopened.get(path + "/report?format=pdf", headers=headers)
        assert pdf.content.startswith(b"%PDF-")
        from app.api import analysis

        monkeypatch.setattr(analysis, "build_report", lambda data: b"bad")
        assert reopened.get(path + "/report?format=pdf", headers=headers).status_code == 503
    with psycopg.connect(url.value) as db:
        assert {r[0] for r in db.execute("select status from report_exports where run_id=%s", (run,))} == {
            "served",
            "failed",
        }


def test_bad_reply_timeout_and_cancellation(app_client):
    client, mail, clock, _ = app_client
    _, owner = verified(client, mail)
    config = remote(client)
    cipher = BusinessCipher(config.aspire_data_key)
    seen = []

    async def transport(request):
        seen.append(request.url.path)
        if request.url.path.endswith("cancel"):
            return httpx.Response(204)
        if len(seen) == 1:
            return httpx.Response(
                200,
                json={
                    "runId": str(uuid4()),
                    "version": 1,
                    "stage": "retrieval",
                    "attempt": 1,
                    "status": "completed",
                },
            )
        await asyncio.sleep(30)

    runner = HttpsOrchestrator(config, httpx.MockTransport(transport))

    async def process(run, cancel=False):
        engine = engine_for(config.sqlalchemy_database_url)
        sessions = sessions_for(engine)
        try:
            for _ in range(1 if cancel else 2):
                row = await claim(sessions, clock, external=True)
                assert row["id"] == UUID(run)
                task = asyncio.create_task(
                    process_stage(sessions, row, runner, cipher, clock, timeout=4 if cancel else 0.3)
                )
                if cancel:
                    await asyncio.sleep(0.15)
                    assert client.post("/api/analyses/" + run + "/cancel", headers=bearer(owner)).is_success
                await task
        finally:
            await engine.dispose()

    with asyncio.Runner(loop_factory=selector_loop) as loop:
        for cancel in (False, True):
            run, _, headers = start(client, owner)
            loop.run(process(run, cancel))
            path = "/api/analyses/" + run
            assert client.get(path, headers=headers).json()["status"] == ("cancelled" if cancel else "failed")
            assert client.get(path + "/results", headers=headers).status_code == 409
    assert seen == ["/v1/stages"] * 3 + [f"/v1/runs/{run}/cancel"]


@pytest.mark.parametrize("expire", [True, False])
def test_socket_session_revocation(app_client, expire):
    client, mail, clock, _ = app_client
    _, owner = verified(client, mail)
    config = remote(client)
    run, _, headers = start(client, owner)
    path = "/api/analyses/" + run
    ticket = client.post(path + "/ticket", headers=headers).json()["ticket"]
    with client.websocket_connect(
        "/ws/runs/" + run,
        subprotocols=["aspire.run.v1", "ticket." + ticket],
        headers={"Origin": config.aspire_public_origin},
    ) as socket:
        assert socket.receive_json()["snapshot"]["status"] == "queued"
        if expire:
            clock.advance(minutes=60)
        else:
            assert client.post("/api/auth/logout", json={"credential": owner["credential"]}).is_success
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
        assert closed.value.code == 1008
    login = client.post("/api/auth/login", json={"email": owner["user"]["email"], "password": PASSWORD})
    assert client.post(path + "/cancel", headers=bearer(login.json())).is_success
