from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Request

from . import service, store
from .adapter import InvalidParent, MissingDebate
from .contracts import Request as SimulationRequest
from .contracts import Result
from .models import NOTES, PERCENT, SPECS

router = APIRouter(prefix="/api/simulation", tags=["Simulation"])


@router.get("/models")
async def catalog():
    return {
        name: dict(
            drivers=spec,
            target="%" if name in PERCENT else "money",
            description=NOTES[name],
        )
        for name, spec in SPECS.items()
    }


@router.post("/runs", response_model=Result)
async def submit(
    request: Request,
    body: SimulationRequest,
    idempotency_key: str = Header(min_length=1, max_length=120),
):
    async with request.app.state.pool.connection() as conn:
        try:
            return await service.submit(conn, body, idempotency_key)
        except MissingDebate as exc:
            raise HTTPException(404, str(exc)) from exc
        except (store.KeyConflict, InvalidParent) as exc:
            raise HTTPException(409, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, "Check request and saved parent records") from exc


@router.get("/runs/{simulation_run_id}", response_model=Result)
async def read(request: Request, simulation_run_id: UUID):
    async with request.app.state.pool.connection() as conn:
        saved = await store.read(conn, simulation_run_id)
        if not saved:
            raise HTTPException(404, "Unknown simulation")
        return saved
