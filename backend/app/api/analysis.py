import asyncio
from datetime import date, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ConfigDict
from sqlalchemy import insert, update

from app.api.business import Principal, Store
from app.db.business import tickets
from app.db.schema import auth_sessions
from app.security.business import BusinessCipher
from app.security.credentials import digest, new_secret
from app.services.auth import AuthProblem, AuthService
from app.services.reports import build_report, export_report
from app.services.runs import ACTIVE, Runs
from app.services.scenarios import Scenarios

router = APIRouter()
PROTOCOL = "aspire.run.v1"


class Start(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario_id: UUID
    request_key: UUID
    fixture: Literal["standard", "retry", "failed"] = "standard"


@router.post("/api/analyses", status_code=202)
async def start(data: Start, store: Store, request: Request):
    settings = request.app.state.settings
    if not settings.aspire_dev_runner and not settings.aspire_orchestrator_url:
        raise AuthProblem(503, "unavailable")
    if settings.aspire_orchestrator_url and data.fixture != "standard":
        raise AuthProblem(400, "invalid")
    async with store.db.begin():
        return await Runs(store).start(
            data.scenario_id,
            data.request_key,
            "external" if settings.aspire_orchestrator_url else data.fixture,
        )


@router.get("/api/analyses")
async def history(
    store: Store,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    after: UUID | None = None,
    order: Literal["newest", "oldest", "confidence"] = "newest",
    status: Literal["queued", "running", "failed", "cancelled", "completed"] | None = None,
    q: Annotated[str, Query(max_length=140)] = "",
    from_date: date | None = None,
    to_date: date | None = None,
):
    async with store.db.begin():
        return await Runs(store).history(limit, after, order, status, q, from_date, to_date)


@router.get("/api/analyses/{run}")
async def status(run: UUID, store: Store):
    async with store.db.begin():
        return (await Runs(store).row(run))["progress"]


@router.post("/api/analyses/{run}/cancel")
async def cancel(run: UUID, store: Store):
    async with store.db.begin():
        repository = Runs(store)
        return await repository.cancel(await repository.row(run, lock=True))


@router.get("/api/analyses/{run}/results")
async def result(run: UUID, store: Store):
    async with store.db.begin():
        repository = Runs(store)
        return await repository.result(await repository.row(run))


@router.get("/api/analyses/{run}/report")
async def report(run: UUID, format: Literal["pdf"], store: Store):
    data = await export_report(run, store, build_report)
    return Response(
        data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="aspire-report-{run}.pdf"'},
    )


@router.post("/api/analyses/{run}/ticket")
async def ticket(run: UUID, store: Store, identity: Principal, request: Request):
    origin = request.app.state.settings.aspire_public_origin
    proof = new_secret()
    async with store.db.begin():
        await Runs(store).row(run, lock=True)
        await store.db.execute(
            insert(tickets).values(
                digest=digest(proof),
                run_id=run,
                session_id=identity[1],
                origin=origin,
                expires_at=store.clock() + timedelta(seconds=25),
            )
        )
    return {"ticket": proof}


@router.websocket("/ws/runs/{run}")
async def live(socket: WebSocket, run: UUID):
    state = socket.app.state
    offered = [part.strip() for part in socket.headers.get("sec-websocket-protocol", "").split(",")]
    origin = socket.headers.get("origin")
    if (
        len(offered) != 2
        or offered[0] != PROTOCOL
        or not offered[1].startswith("ticket.")
        or len(offered[1]) != 50
        or origin != state.settings.aspire_public_origin
    ):
        await socket.close(code=1008)
        return
    try:
        async with state.sessions.begin() as db:
            now = state.clock()
            session = await db.scalar(
                update(tickets)
                .where(
                    tickets.c.digest == digest(offered[1][7:]),
                    tickets.c.run_id == run,
                    tickets.c.origin == origin,
                    tickets.c.used_at.is_(None),
                    tickets.c.expires_at > now,
                )
                .values(used_at=now)
                .returning(tickets.c.session_id)
            )
            if session is None:
                raise AuthProblem(401, "unauthorized")
        previous = -1
        connected = False
        while True:
            async with state.sessions.begin() as db:
                auth = AuthService(db, state.settings, state.mailer, state.clock, state.dummy_hash)
                user, _, _ = await auth.identify(auth_sessions.c.id == session)
                repository = Runs(
                    Scenarios(db, user["id"], BusinessCipher(state.settings.aspire_data_key), state.clock)
                )
                progress = (await repository.row(run))["progress"]
            if not connected:
                await socket.accept(subprotocol=PROTOCOL)
                connected = True
            if progress["revision"] > previous:
                await socket.send_json({"version": 1, "type": "snapshot", "snapshot": progress})
                previous = progress["revision"]
            if progress["status"] not in ACTIVE:
                await socket.close()
                return
            try:
                message = await asyncio.wait_for(socket.receive(), timeout=0.6)
                if message["type"] == "websocket.disconnect":
                    return
                await socket.close(code=1008)
                return
            except TimeoutError:
                pass
    except WebSocketDisconnect:
        return
    except AuthProblem:
        await socket.close(code=1008)
