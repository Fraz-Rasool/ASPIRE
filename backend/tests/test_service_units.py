"""Database-free policy, persistence-boundary and report tests."""

import asyncio
import json
from contextlib import nullcontext
from copy import deepcopy
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError
from test_auth import PASSWORD, Clock, Inbox
from test_business import scenario_input

from app.api.auth import Registration
from app.api.business import Context
from app.config import Settings
from app.db.business import results
from app.main import create_app
from app.orchestration import HttpsOrchestrator, StageRequest
from app.security.business import BusinessCipher
from app.security.credentials import password_hash, password_matches
from app.services.auth import AuthProblem, AuthService
from app.services.reports import build_report, export_report
from app.services.runs import FIXTURE_RESULT, Runs, initial
from app.services.scenarios import Scenarios, stamp, valid_context
from app.worker import claim, finish, process_stage


@pytest.fixture
def config():
    return Settings(
        _env_file=None,
        database_url="postgresql://127.0.0.1/aspire_test",
        aspire_environment="test",
        aspire_dev_runner=False,
        aspire_db_role="",
        jwt_signing_key="j" * 48,
        aspire_bff_key="b" * 48,
        aspire_data_key="ab" * 32,
        smtp_host="127.0.0.1",
        smtp_security="local",
        smtp_username="",
        smtp_password="",
    )


def database():
    return SimpleNamespace(begin=lambda: nullcontext(), execute=AsyncMock(), scalar=AsyncMock())


def records(*rows):
    result = MagicMock()
    result.mappings.return_value.all.return_value = list(rows)
    result.mappings.return_value.one_or_none.return_value = rows[0] if rows else None
    result.mappings.return_value.one.return_value = rows[0] if rows else None
    result.mappings.return_value.__iter__.return_value = iter(rows)
    return result


@pytest.fixture
def store(config):
    return Scenarios(database(), uuid4(), BusinessCipher(config.aspire_data_key), Clock())


@pytest.mark.parametrize(
    "section, kind, valid, invalid",
    [
        ("constraints", "maximum-team-size", "10", "0.1"),
        ("constraints", "project-duration", "6 weeks", "0 days"),
        ("constraints", "launch-deadline", "2026-12-25", "2026-02-29"),
        ("constraints", "maximum-risk", "High", "Unknown"),
        ("assumptions", "expected-demand", "0", "-1"),
        ("assumptions", "market-growth", "-1.5", "NaN"),
        ("assumptions", "conversion-rate", "100", "100.01"),
        ("assumptions", "unit-cost", "56.25 PKR", "9.332 PKR"),
    ],
)
def test_input_units(section, kind, valid, invalid):
    assert valid_context(section, Context(kind=kind, value=valid))
    assert not valid_context(section, Context(kind=kind, value=invalid))
    assert not valid_context(
        "constraints" if section == "assumptions" else "assumptions", Context(kind=kind, value=valid)
    )


def test_api_gate_without_database(config):
    app = create_app(config, Inbox())
    with TestClient(app, backend_options={"loop_factory": asyncio.SelectorEventLoop}) as client:
        assert client.get("/health/live").json() == {"status": "ok"}
        assert client.get("/api/analyses").status_code == 401
        client.headers["X-ASPIRE-BFF-Key"] = config.aspire_bff_key.get_secret_value()
        assert (
            client.get("/api/scenarios", headers={"Origin": "https://untrusted.example"}).status_code == 401
        )
        assert client.get("/api/scenarios").status_code == 401
        rejected = client.post("/api/auth/register", json={"password": "sensitive input"})
        assert rejected.json() == {"code": "invalid"}
        assert "no-store" in rejected.headers["Cache-Control"]
        assert (
            client.post(
                "/api/auth/register",
                json={"password": PASSWORD, "email": "user@gmail.com", "fullName": "Unit Test"},
            ).status_code
            == 503
        )
        assert client.post("/api/auth/forgot-password", json={"email": "user@gmail.com"}).json() == {}
        assert client.post("/api/auth/resend", json={"email": "user@gmail.com"}).json() == {}


async def test_private_fields_and_scenario_list(store):
    now = store.clock()
    key = uuid4()
    scenario = dict(id=key, version=1, created_at=now, updated_at=now, **scenario_input())
    scenario["description"] = store.cipher.seal(scenario["description"], f"scenario:{key}:description")
    context = {
        "scenario_id": key,
        "section": "assumptions",
        "kind": "expected-demand",
        "position": 0,
        "value": store.cipher.seal("145", f"scenario:{key}:assumptions:0"),
    }
    store.db.execute.side_effect = [records(scenario), records(context)]
    items = await store.list()
    assert items[0]["description"] == scenario_input()["description"]
    assert items[0]["assumptions"] == scenario_input()["assumptions"]
    for changed in (b"", context["value"][:-1], scenario["description"]):
        with pytest.raises(AuthProblem):
            store.cipher.open(changed, f"scenario:{key}:assumptions:0")
    with pytest.raises(AuthProblem):
        await store.write(dict(**scenario_input(), version=2), scenario)
    store.db.execute.side_effect = [records(scenario)]
    store.db.scalar.return_value = uuid4()
    with pytest.raises(AuthProblem) as conflict:
        await store.remove(key)
    assert conflict.value.status == 409


async def test_start_replay_conflict_and_cancellation(store):
    repo = Runs(store)
    key, request, run = uuid4(), uuid4(), uuid4()
    store.row = AsyncMock()
    store.content = AsyncMock(return_value=dict(id=str(key), version=1, **scenario_input()))
    prior = {"id": run, "scenario_id": key, "fixture": "standard"}
    store.db.execute.side_effect = [records(prior), records(prior), records(), records(), records()]
    assert await repo.start(key, request, "standard") == {"runId": str(run), "existing": True}
    with pytest.raises(AuthProblem):
        await repo.start(key, request, "failed")
    store.db.scalar.side_effect = [None, run]
    created = await repo.start(key, uuid4(), "standard")
    assert UUID(created["runId"]) == store.db.execute.await_args.args[0].compile().params["run_id"]
    row = {
        "id": run,
        "status": "running",
        "revision": 0,
        "progress": initial(run, store.content.return_value, store.clock(), "standard"),
    }
    cancelled = await repo.cancel(row)
    assert cancelled["revision"] == 1 and cancelled["activity"][-1]["sequence"] == 1
    assert all(item["status"] == "cancelled" for item in cancelled["stages"].values())
    with pytest.raises(AuthProblem):
        await repo.result(row)


def run_row(store, index=6):
    now = store.clock()
    key = uuid4()
    scenario = dict(id=str(uuid4()), **scenario_input())
    return {
        "id": key,
        "scenario_id": scenario["id"],
        "revision": 1,
        "stage_index": index,
        "status": "running",
        "retry": 0,
        "fixture": "standard",
        "created_at": now,
        "lease_id": uuid4(),
        "lease_until": now + timedelta(seconds=30),
        "progress": initial(key, scenario, now, "standard"),
    }


def worker_session(store, row):
    store.db.execute = AsyncMock(return_value=records(row))
    return SimpleNamespace(begin=lambda: nullcontext(store.db))


async def test_claim_and_worker_failure_policy(store):
    row = run_row(store, 1)
    sessions = worker_session(store, row)
    assert (await claim(sessions, store.clock))["id"] == row["id"]
    assert row["progress"]["agents"]["ceo"]["status"] == "analyzing"
    row["revision"] = row["progress"]["revision"]
    runner = SimpleNamespace(step=AsyncMock(side_effect=RuntimeError("private")))
    await process_stage(sessions, row, runner, store.cipher, store.clock)
    assert row["progress"]["stages"]["agents"]["status"] == "retrying"
    assert "private" not in str(row["progress"])
    row.update(retry=1, revision=row["progress"]["revision"])
    await process_stage(sessions, row, runner, store.cipher, store.clock)
    assert row["progress"]["status"] == "failed"
    runner.step.side_effect = SQLAlchemyError()
    with pytest.raises(SQLAlchemyError):
        await process_stage(sessions, row, runner, store.cipher, store.clock)


async def test_invalid_completed_payload_is_withheld(store):
    row = run_row(store)
    sessions = worker_session(store, row)
    await finish(sessions, row, None, clock=store.clock)
    assert row["progress"]["stages"]["recommendation"]["status"] == "retrying"
    assert store.db.execute.await_count == 2
    store.clock.advance(seconds=31)
    await finish(sessions, row, FIXTURE_RESULT, clock=store.clock)
    assert store.db.execute.await_count == 3


async def test_export_exact_snapshot_and_reject_inconsistent_results(store):
    row = run_row(store)
    sessions = worker_session(store, row)
    await finish(sessions, row, FIXTURE_RESULT, clock=store.clock)
    inserted = store.db.execute.await_args_list[1].args[0]
    assert inserted.table is results
    values = inserted.compile().params
    payload, ref = values["payload"], values["id"]
    assert payload["runId"] == str(row["id"])
    row["status"] = "completed"
    sealed = store.cipher.seal(json.dumps(scenario_input()), f"run:{row['id']}:context")
    pair = MagicMock()
    pair.one_or_none.return_value = payload, sealed, ref
    store.db.execute.side_effect = [records(row), pair, records(row), records()]
    seen = []

    def renderer(data):
        seen.append(data)
        return build_report(data)

    data = await export_report(row["id"], store, renderer)
    assert data.startswith(b"%PDF") and seen[0] == dict(payload, scenario=scenario_input())
    wrong = deepcopy(payload)
    wrong["recommendation"]["decision"] = "Corrupt"
    with pytest.raises(AuthProblem):
        Runs(store).validated(row, wrong, ref)
    with pytest.raises(AuthProblem):
        Runs(store).validated(row, payload, uuid4())
    reduced = dict(seen[0], analytics=None)
    assert build_report(reduced).startswith(b"%PDF")


async def test_session_expiry_proofs_and_profile(config):
    db, clock = database(), Clock()
    service = AuthService(db, config, Inbox(), clock, "unused")
    user = {
        "id": uuid4(),
        "email": "test@example.com",
        "full_name": "Analyst",
        "verified_at": clock(),
        "password_hash": "stored",
        "is_active": True,
    }
    session = {
        "id": uuid4(),
        "user_id": user["id"],
        "last_activity_at": clock(),
        "revoked_at": None,
        "absolute_expires_at": clock() + timedelta(hours=5),
    }
    service.row = AsyncMock(return_value=session)
    receipt = await service.open_session(user, clock())
    assert service.tokens.read(receipt["accessToken"], clock()) == (user["id"], session["id"])
    assert service.valid_signup_binding(user, service.signup_binding(user))
    assert not service.valid_signup_binding(user, "wrong")
    service.row.side_effect = [session, user, session, dict(user, full_name="Updated"), session]
    assert (await service.protected(receipt["accessToken"], "profile", "Updated"))["user"][
        "name"
    ] == "Updated"
    service.row.side_effect = [session, user, session]
    assert (await service.exchange(receipt["credential"]))["user"]["id"] == str(user["id"])
    clock.advance(minutes=60)
    service.row.side_effect = [session, user, session]
    with pytest.raises(AuthProblem):
        await service.exchange(receipt["credential"])
    with pytest.raises(AuthProblem):
        await service.protected(receipt["accessToken"])
    token = {
        "id": uuid4(),
        "digest": "token-digest",
        "user_id": user["id"],
        "consumed_at": None,
        "expires_at": clock() + timedelta(minutes=5),
    }
    service.row.side_effect = [token, user, token]
    recovery = await service.confirm("test", "recovery", None)
    assert recovery["purpose"] == "recovery" and "accessToken" not in recovery
    service.row.side_effect = [token, user, dict(token, consumed_at=clock())]
    with pytest.raises(AuthProblem):
        await service.recovery(recovery["credential"])
    await service.logout(receipt["credential"])


async def test_throttle_and_credentials(config):
    db, clock = database(), Clock()
    hashed = await password_hash(PASSWORD)
    assert await password_matches(PASSWORD, hashed, hashed)
    assert not await password_matches("x" * 73, hashed, hashed)
    service = AuthService(db, config, Inbox(), clock, hashed)
    record = {"subject": "example", "locked_until": None, "failures": [clock().timestamp()] * 4}
    assert (
        await service.record_attempt(record, clock(), 5, timedelta(minutes=10), timedelta(minutes=5)) == 300
    )
    service.attempt = AsyncMock(return_value=dict(record, locked_until=clock() + timedelta(minutes=5)))
    with pytest.raises(AuthProblem) as blocked:
        await service.login("test@example.com", PASSWORD, "client")
    assert blocked.value.status == 429 and blocked.value.retry_after == 300
    service.attempt.return_value = dict(record, failures=[])
    service.user_by_email = AsyncMock(return_value=None)
    with pytest.raises(AuthProblem) as rejected:
        await service.login("test@example.com", PASSWORD, "client")
    assert rejected.value.status == 401
    data = Registration(email="test@example.com", password=PASSWORD, fullName="Test User")
    service.row = AsyncMock(return_value={"id": uuid4(), "is_active": True, "verified_at": None})
    assert await service.send_link(data.email, "email", "client", registration=data) == {}
    assert service.mailer.last(data.email, "email")


async def test_transport_bounds(config):
    from pydantic import SecretStr

    config.aspire_orchestrator_url = "https://worker.example"
    config.aspire_orchestrator_key = SecretStr("x" * 48)
    data = scenario_input()
    del data["status"]
    request = StageRequest(
        runId=uuid4(),
        scenarioId=uuid4(),
        scenarioVersion=1,
        scenario=data,
        stage="retrieval",
        attempt=1,
        deadline=stamp(Clock()()),
    )
    for response in [
        httpx.Response(302, headers={"Location": "https://example.com"}),
        httpx.Response(200, content=b" " * 1500001, headers={"Content-Type": "application/json"}),
    ]:
        runner = HttpsOrchestrator(config, httpx.MockTransport(lambda req, response=response: response))
        with pytest.raises(ValueError):
            await runner.execute(request)
