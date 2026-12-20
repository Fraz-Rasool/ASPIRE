"""Outbound v1 integration port. M5 retains its own execution state keyed by runId."""

import json
from datetime import timedelta
from typing import Literal, Protocol
from uuid import UUID

import httpx
from pydantic import Field, model_validator
from sqlalchemy import select

from app.db.business import snapshots
from app.services.outputs import Model, Output
from app.services.runs import STAGES
from app.services.scenarios import stamp

Stage = Literal["retrieval", "agents", "debate", "outlook", "simulation", "confidence", "recommendation"]


class FieldValue(Model):
    kind: str = Field(min_length=1, max_length=100)
    value: str = Field(min_length=1, max_length=500)


class Snapshot(Model):
    title: str = Field(min_length=1, max_length=140)
    description: str = Field(min_length=50, max_length=2000)
    assumptions: list[FieldValue] = Field(max_length=20)
    constraints: list[FieldValue] = Field(max_length=20)


class StageRequest(Model):
    version: Literal[1] = 1
    runId: UUID
    scenarioId: UUID
    scenarioVersion: int = Field(gt=0)
    scenario: Snapshot
    stage: Stage
    attempt: Literal[1, 2]
    deadline: str


class StageReply(Model):
    version: Literal[1]
    runId: UUID
    stage: Stage
    attempt: Literal[1, 2]
    status: Literal["completed", "failed"]
    failure: Literal["provider", "quota", "stage"] | None = None
    result: Output | None = None

    @model_validator(mode="after")
    def check_status(self):
        if (self.status == "failed") != bool(self.failure) or (
            (self.status == "completed" and self.stage == "recommendation") != bool(self.result)
        ):
            raise ValueError("Inconsistent stage response")
        return self


class Orchestrator(Protocol):
    async def execute(self, request: StageRequest) -> StageReply: ...
    async def cancel(self, run: UUID) -> None: ...


class HttpsOrchestrator:
    def __init__(self, settings, transport=None):
        self.origin = settings.aspire_orchestrator_url.rstrip("/")
        self.key = settings.aspire_orchestrator_key.get_secret_value()
        self.transport = transport

    def client(self):
        return httpx.AsyncClient(
            base_url=self.origin,
            trust_env=False,
            follow_redirects=False,
            transport=self.transport,
            timeout=20,
            headers={"Authorization": f"Bearer {self.key}", "Accept-Encoding": "identity"},
        )

    async def execute(self, request: StageRequest) -> StageReply:
        key = f"{request.runId}:{request.stage}:{request.attempt}"
        async with (
            self.client() as client,
            client.stream(
                "POST", "/v1/stages", json=request.model_dump(mode="json"), headers={"Idempotency-Key": key}
            ) as response,
        ):
            if (
                response.status_code != 200
                or response.headers.get("content-type", "").split(";")[0] != "application/json"
                or response.headers.get("content-encoding", "identity") != "identity"
            ):
                raise ValueError("Unexpected orchestration response")
            raw = bytearray()
            async for part in response.aiter_bytes():
                if len(raw) + len(part) > 1_500_000:
                    raise ValueError("Result exceeds application limit")
                raw.extend(part)
        return StageReply.model_validate_json(raw)

    async def cancel(self, run: UUID):
        async with self.client() as client, client.stream("POST", f"/v1/runs/{run}/cancel") as response:
            if response.status_code not in (200, 202, 204, 404):
                raise ValueError("Cancellation unconfirmed")


async def request_for(sessions, row, cipher):
    async with sessions() as db:
        snapshot = (
            (
                await db.execute(
                    select(snapshots).where(snapshots.c.run_id == row["id"], snapshots.c.schema_version == 1)
                )
            )
            .mappings()
            .one()
        )
    context = cipher.open(snapshot["context"], f"run:{row['id']}:context")
    return StageRequest(
        runId=row["id"],
        scenarioId=row["scenario_id"],
        scenarioVersion=snapshot["scenario_version"],
        scenario=Snapshot.model_validate(json.loads(context)),
        stage=STAGES[row["stage_index"]],
        attempt=row["retry"] + 1,
        deadline=stamp(row["lease_until"] - timedelta(seconds=5)),
    )
