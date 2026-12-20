from uuid import UUID, uuid4
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import asyncio
from threading import Event

import pytest
import psycopg

from test_auth import app_client, bearer, verified


def scenario_input(**changes):
    return {
        "title": "Rehearsal scenario",
        "description": "A recognizable synthetic description for the encrypted workflow rehearsal.",
        "status": "Saved",
        "assumptions": [{"kind": "expected-demand", "value": "145"}],
        "constraints": [{"kind": "maximum-risk", "value": "Low"}],
        **changes,
    }


def test_scenario_versions_ownership_and_encryption(app_client):
    client, mail, _, url = app_client
    _, owner = verified(client, mail)
    _, outsider = verified(client, mail)
    data = scenario_input()
    assert client.post("/api/scenarios", json=data).status_code == 401
    response = client.post("/api/scenarios", json=data, headers=bearer(owner))
    assert response.status_code == 201
    saved = response.json()
    path = "/api/scenarios/" + saved["id"]
    assert saved["version"] == 1 and saved["assumptions"] == data["assumptions"]
    assert client.get(path, headers=bearer(owner)).json() == saved
    assert client.get(path, headers=bearer(outsider)).status_code == 404
    assert client.put(path, json={**data, "version": 1}, headers=bearer(outsider)).status_code == 404
    with psycopg.connect(url.value) as db:
        encoded = db.execute("SELECT description FROM scenarios WHERE id=%s", (saved["id"],)).fetchone()[0]
        values = db.execute("SELECT value FROM scenario_context WHERE scenario_id=%s", (saved["id"],)).fetchall()
        assert data["description"].encode() not in encoded
        assert all(b"145" not in field and b"Low" not in field for field, in values)
    update = client.put(path, headers=bearer(owner), json={**data, "title":"Updated", "version":1})
    assert update.json()["version"] == 2
    assert client.put(path, headers=bearer(owner), json={**data, "version":1}).status_code == 409
    copy = client.post(path + "/duplicate", headers=bearer(owner)).json()
    assert copy["id"] != saved["id"] and copy["title"] == "Updated (copy)"
    draft = client.post("/api/scenarios", headers=bearer(owner), json=scenario_input(
        title="", description="", status="Draft",
    ))
    assert draft.status_code == 201
    assert client.delete(path, headers=bearer(outsider)).status_code == 404
    assert client.delete(path).status_code == 401
    deleted = client.delete(path, headers=bearer(owner))
    assert deleted.status_code == 204 and not deleted.content
    assert client.delete(path, headers=bearer(owner)).status_code == 404
    assert client.get(path, headers=bearer(owner)).status_code == 404
    assert client.put(path, headers=bearer(owner), json={**data, "version":2}).status_code == 404
    assert client.post(path + "/duplicate", headers=bearer(owner)).status_code == 404
    assert {row["id"] for row in client.get("/api/scenarios", headers=bearer(owner)).json()} == {
        copy["id"], draft.json()["id"],
    }
    assert client.get("/api/scenarios", headers=bearer(outsider)).json() == []


def test_runs_lease_history_export_and_isolation(app_client):
    from app.db.session import engine_for, selector_loop, sessions_for
    from app.worker import DevelopmentRunner, claim, finish
    from starlette.websockets import WebSocketDisconnect

    client, mail, clock, url = app_client
    _, owner = verified(client, mail)
    _, stranger = verified(client, mail)
    headers = bearer(owner)
    data = scenario_input()
    scenario = client.post("/api/scenarios", json=data, headers=headers).json()
    scenario_path = "/api/scenarios/" + scenario["id"]
    route = "/api/analyses"
    key = uuid4()
    start = {"scenario_id": scenario["id"], "request_key": str(key)}
    with ThreadPoolExecutor(max_workers=2) as workers:
        concurrent = list(workers.map(
            lambda i: client.post(route, headers=headers, json={**start,"request_key":str(key if i == 0 else uuid4())}),
            range(2),
        ))
    assert sorted(response.status_code for response in concurrent) == [202,409]
    original = next(response.json()["runId"] for response in concurrent if response.status_code == 202)
    blocked = client.delete(scenario_path, headers=headers)
    assert blocked.status_code == 409 and blocked.json() == {"code": "active_run"}
    with psycopg.connect(url.value) as db:
        request_key = db.execute("SELECT request_key FROM analysis_runs WHERE id=%s", (original,)).fetchone()[0]
        snapshot = db.execute("SELECT context FROM run_snapshots WHERE run_id=%s", (original,)).fetchone()[0]
        assert data["description"].encode() not in snapshot
        assert not db.execute("SELECT has_table_privilege(current_user, 'run_snapshots', 'UPDATE')").fetchone()[0]
    assert client.post(route, headers=headers, json={**start,"request_key":str(request_key)}).json()["runId"] == original
    run = f"{route}/{original}"
    assert client.get(run + "/results", headers=headers).status_code == 409
    assert client.post(run + "/ticket", headers=bearer(stranger)).status_code == 404
    assert client.post(run + "/cancel", headers=bearer(stranger)).status_code == 404
    assert client.get(run + "/report?format=pdf", headers=bearer(stranger)).status_code == 404

    origin = {"Origin": client.app.state.settings.aspire_public_origin}
    ticket = client.post(run + "/ticket", headers=headers).json()["ticket"]
    ws = f"/ws/runs/{original}"
    protocols = ["aspire.run.v1", "ticket." + ticket]
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(ws, subprotocols=protocols, headers={"Origin":"https://wrong.example"}):
            pass
    with client.websocket_connect(ws, subprotocols=protocols, headers=origin) as socket:
        assert socket.receive_json()["snapshot"]["runId"] == original
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(ws, subprotocols=protocols, headers=origin):
            pass
    stale = client.post(run + "/ticket", headers=headers).json()["ticket"]
    clock.advance(seconds=25)
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(ws, subprotocols=["aspire.run.v1", "ticket." + stale], headers=origin):
            pass

    edited = client.put("/api/scenarios/" + scenario["id"], headers=headers,
                        json={**data, "description":"New synthetic scenario text that must not alter history.", "version":1})
    assert edited.status_code == 200

    async def process():
        engine = engine_for(url.value.replace("postgresql://", "postgresql+psycopg://", 1))
        sessions = sessions_for(engine)
        try:
            lost = await claim(sessions, clock)
            assert lost["id"] == UUID(original)
            running = client.delete(scenario_path, headers=headers)
            assert running.status_code == 409 and running.json() == {"code": "active_run"}
            clock.advance(seconds=31)
            current = await claim(sessions, clock)
            assert current["id"] == lost["id"] and current["lease_id"] != lost["lease_id"]
            await finish(sessions, lost, None, clock=clock)
            await finish(sessions, current, None, clock=clock)
            for index in range(1, 7):
                stage = await claim(sessions, clock)
                assert stage["stage_index"] == index
                await finish(sessions, stage, DevelopmentRunner().payload if index == 6 else None, clock=clock)
        finally:
            await engine.dispose()

    with asyncio.Runner(loop_factory=selector_loop) as runner:
        runner.run(process())
    exact = client.get(run + "/results", headers=headers)
    assert exact.status_code == 200
    assert exact.json()["scenario"]["description"] == data["description"]
    assert exact.json()["fixture"] is True
    pdf = client.get(run + "/report?format=pdf", headers=headers)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
    with psycopg.connect(url.value) as db:
        assert db.execute("SELECT count(*) FROM report_exports WHERE run_id=%s AND status='served'", (original,)).fetchone()[0] == 1
    second = client.post(route, headers=headers, json={**start, "request_key":str(uuid4())}).json()["runId"]
    assert client.post(f"{route}/{second}/cancel", headers=headers).json()["status"] == "cancelled"
    page = client.get(route + "?limit=1", headers=headers).json()
    assert page["total"] == 2 and page["next"]
    remaining = client.get(route + "?limit=1&after=" + page["next"], headers=headers).json()
    assert remaining["items"][0]["runId"] != page["items"][0]["runId"]
    assert client.get(route, headers=bearer(stranger)).json()["total"] == 0

    failed_id = client.post(route, headers=headers, json={
        **start, "request_key": str(uuid4()), "fixture": "failed",
    }).json()["runId"]

    async def retry_failed_stage():
        engine = engine_for(url.value.replace("postgresql://", "postgresql+psycopg://", 1))
        sessions = sessions_for(engine)
        try:
            stage = await claim(sessions, clock)
            assert str(stage["id"]) == failed_id
            await finish(sessions, stage, None, clock=clock)
            for expected_retry in (0, 1):
                stage = await claim(sessions, clock)
                assert stage["stage_index"] == 1 and stage["retry"] == expected_retry
                await finish(sessions, stage, None, failed=True, clock=clock)
        finally:
            await engine.dispose()

    with asyncio.Runner(loop_factory=selector_loop) as runner:
        runner.run(retry_failed_stage())
    failed = client.get(f"{route}/{failed_id}", headers=headers).json()
    assert failed["status"] == "failed" and failed["stages"]["agents"]["retry"] == 1
    assert client.get(f"{route}/{failed_id}/report?format=pdf", headers=headers).status_code == 409
    assert client.get(route + "?status=failed", headers=headers).json()["total"] == 1
    assert client.get(route + "?q=Rehearsal&order=confidence", headers=headers).json()["items"][0]["runId"] == original

    stranger_headers = bearer(stranger)
    unrelated = client.post("/api/scenarios", headers=stranger_headers, json=scenario_input()).json()
    unrelated_run = client.post(route, headers=stranger_headers, json={
        "scenario_id": unrelated["id"], "request_key": str(uuid4()),
    }).json()["runId"]
    assert client.post(f"{route}/{unrelated_run}/cancel", headers=stranger_headers).status_code == 200
    unused = client.post(run + "/ticket", headers=headers).json()["ticket"]
    deleted = client.delete(scenario_path, headers=headers)
    assert deleted.status_code == 204 and not deleted.content
    assert client.get(route, headers=headers).json()["total"] == 0
    assert client.get(f"/api/scenarios/{unrelated['id']}", headers=stranger_headers).json() == unrelated
    assert client.get(f"{route}/{unrelated_run}", headers=stranger_headers).json()["status"] == "cancelled"
    assert client.get(run, headers=headers).status_code == 404
    assert client.get(run + "/results", headers=headers).status_code == 404
    assert client.get(run + "/report?format=pdf", headers=headers).status_code == 404
    assert client.post(run + "/ticket", headers=headers).status_code == 404
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(ws, subprotocols=["aspire.run.v1", "ticket." + unused], headers=origin):
            pass
    with psycopg.connect(url.value) as db:
        assert not db.execute("SELECT 1 FROM scenarios WHERE id=%s", (scenario["id"],)).fetchone()
        assert not db.execute("SELECT 1 FROM scenario_context WHERE scenario_id=%s", (scenario["id"],)).fetchone()
        ids = [UUID(original), UUID(second), UUID(failed_id)]
        assert not db.execute("SELECT 1 FROM analysis_runs WHERE scenario_id=%s", (scenario["id"],)).fetchone()
        assert not db.execute("SELECT 1 FROM run_snapshots WHERE run_id=ANY(%s)", (ids,)).fetchone()
        assert not db.execute("SELECT 1 FROM analysis_results WHERE run_id=ANY(%s)", (ids,)).fetchone()
        assert not db.execute("SELECT 1 FROM report_exports WHERE run_id=ANY(%s)", (ids,)).fetchone()
        assert not db.execute("SELECT 1 FROM ws_tickets WHERE run_id=ANY(%s)", (ids,)).fetchone()
        for table in ("analysis_results", "analysis_runs", "report_exports", "run_snapshots", "ws_tickets"):
            assert not db.execute("SELECT has_table_privilege(current_user, %s, 'DELETE')", (table,)).fetchone()[0]


@pytest.mark.parametrize("first", ["start", "delete"])
def test_scenario_delete_and_start_share_row_lock(app_client, monkeypatch, first):
    from app.services.scenarios import Scenarios

    client, mail, _, _ = app_client
    _, owner = verified(client, mail)
    headers = bearer(owner)
    scenario = UUID(client.post("/api/scenarios", json=scenario_input(), headers=headers).json()["id"])
    scenario_path = f"/api/scenarios/{scenario}"
    locked, contender, proceed = Event(), Event(), Event()
    original_row = Scenarios.row

    async def hold_first_lock(store, identifier, lock=False):
        if identifier != scenario or not lock:
            return await original_row(store, identifier, lock)
        if locked.is_set():
            contender.set()
            return await original_row(store, identifier, lock)
        row = await original_row(store, identifier, lock)
        locked.set()
        assert await asyncio.to_thread(proceed.wait, 5)
        return row

    def start_run():
        return client.post("/api/analyses", headers=headers, json={
            "scenario_id": str(scenario), "request_key": str(uuid4()),
        })

    def delete_scenario():
        return client.delete(scenario_path, headers=headers)

    monkeypatch.setattr(Scenarios, "row", hold_first_lock)
    with ThreadPoolExecutor(max_workers=2) as workers:
        start_first = first == "start"
        prior = workers.submit(start_run if start_first else delete_scenario)
        try:
            assert locked.wait(5)
            later = workers.submit(delete_scenario if start_first else start_run)
            assert contender.wait(5)
        finally:
            proceed.set()
        first_result, second_result = prior.result(), later.result()
    if start_first:
        assert first_result.status_code == 202
        assert second_result.status_code == 409 and second_result.json() == {"code": "active_run"}
        assert client.get(scenario_path, headers=headers).status_code == 200
        run_id = first_result.json()["runId"]
        assert client.post(f"/api/analyses/{run_id}/cancel", headers=headers).status_code == 200
        assert delete_scenario().status_code == 204
    else:
        assert first_result.status_code == 204
        assert second_result.status_code == 404


@pytest.mark.parametrize("first", ["delete", "export"])
def test_scenario_delete_and_pdf_delivery_ordering(app_client, monkeypatch, first):
    from app.api import analysis
    from app.db.session import engine_for, selector_loop, sessions_for
    from app.services.runs import FIXTURE_RESULT, STAGES, Runs
    from app.services.scenarios import Scenarios
    from app.worker import claim, finish

    client, mail, clock, url = app_client
    _, owner = verified(client, mail)
    headers = bearer(owner)
    scenario = client.post("/api/scenarios", json=scenario_input(), headers=headers).json()["id"]
    run = client.post("/api/analyses", headers=headers, json={
        "scenario_id": scenario, "request_key": str(uuid4()),
    }).json()["runId"]
    path = f"/api/analyses/{run}/report?format=pdf"

    async def complete():
        engine = engine_for(url.value.replace("postgresql://", "postgresql+psycopg://", 1))
        sessions = sessions_for(engine)
        try:
            for index in range(len(STAGES)):
                stage = await claim(sessions, clock)
                assert str(stage["id"]) == run and stage["stage_index"] == index
                await finish(sessions, stage, FIXTURE_RESULT if index == len(STAGES) - 1 else None, clock=clock)
        finally:
            await engine.dispose()

    with asyncio.Runner(loop_factory=selector_loop) as runner:
        runner.run(complete())

    export_waiting, scenario_locked, proceed = Event(), Event(), Event()
    if first == "delete":
        render = analysis.build_report

        def pause_render(payload):
            export_waiting.set()
            assert proceed.wait(8)
            return render(payload)

        monkeypatch.setattr(analysis, "build_report", pause_render)
    else:
        run_row, scenario_row = Runs.row, Scenarios.row

        async def pause_final_export(store, identifier, lock=False):
            row = await run_row(store, identifier, lock)
            if lock and str(identifier) == run:
                export_waiting.set()
                assert await asyncio.to_thread(proceed.wait, 5)
            return row

        async def observe_cascade(store, identifier, lock=False):
            row = await scenario_row(store, identifier, lock)
            if lock and str(identifier) == scenario:
                scenario_locked.set()
            return row

        monkeypatch.setattr(Runs, "row", pause_final_export)
        monkeypatch.setattr(Scenarios, "row", observe_cascade)

    def remove():
        return client.delete(f"/api/scenarios/{scenario}", headers=headers)

    with ThreadPoolExecutor(max_workers=2) as workers:
        report = workers.submit(client.get, path, headers=headers)
        try:
            assert export_waiting.wait(5)
            deletion = workers.submit(remove)
            if first == "delete":
                assert deletion.result(timeout=5).status_code == 204
            else:
                assert scenario_locked.wait(5)
        finally:
            proceed.set()
        assert deletion.result().status_code == 204
        result = report.result()
    if first == "delete":
        assert result.status_code == 404
    else:
        assert result.status_code == 200 and result.content.startswith(b"%PDF-")
    assert client.get(path, headers=headers).status_code == 404

