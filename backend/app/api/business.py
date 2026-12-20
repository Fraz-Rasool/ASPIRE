from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.api.auth import Auth, Bearer
from app.security.business import BusinessCipher
from app.services.scenarios import Scenarios, SECTIONS, valid_context

router = APIRouter(prefix="/api")
Title = Annotated[str, StringConstraints(strip_whitespace=True, max_length=140)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class Context(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    kind: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    value: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class ScenarioInput(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    title: Title
    description: Description
    status: Literal["Draft", "Saved"]
    assumptions: list[Context] = Field(max_length=20)
    constraints: list[Context] = Field(max_length=20)

    @model_validator(mode="after")
    def ready(self):
        if self.status == "Saved" and (not self.title or len(self.description) < 50):
            raise ValueError("Complete the scenario before saving.")
        if any(not valid_context(section, field) for section in SECTIONS for field in getattr(self, section)):
            raise ValueError("Check the scenario context.")
        return self


class ScenarioChange(ScenarioInput):
    version: int = Field(ge=1)


async def principal(auth: Auth, token: Bearer):
    receipt = await auth.protected(token)
    return UUID(receipt["user"]["id"]), UUID(receipt["user"]["sessionId"])


Principal = Annotated[tuple[UUID, UUID], Depends(principal)]


def scenarios_for(request: Request, auth: Auth, identity: Principal):
    state = request.app.state
    return Scenarios(auth.db, identity[0], BusinessCipher(state.settings.aspire_data_key), state.clock)


Store = Annotated[Scenarios, Depends(scenarios_for)]


@router.get("/scenarios")
async def list_scenarios(store: Store):
    async with store.db.begin():
        return await store.list()


@router.get("/scenarios/{scenario}")
async def get_scenario(scenario: UUID, store: Store):
    async with store.db.begin():
        return await store.content(await store.row(scenario))


@router.post("/scenarios", status_code=201)
async def create_scenario(data: ScenarioInput, store: Store):
    async with store.db.begin():
        return await store.write(data.model_dump())


@router.put("/scenarios/{scenario}")
async def update_scenario(scenario: UUID, data: ScenarioChange, store: Store):
    async with store.db.begin():
        return await store.write(data.model_dump(), await store.row(scenario, lock=True))


@router.post("/scenarios/{scenario}/duplicate", status_code=201)
async def duplicate_scenario(scenario: UUID, store: Store):
    async with store.db.begin():
        data = await store.content(await store.row(scenario, lock=True))
        data["title"] = data["title"][:133] + " (copy)"
        return await store.write(data)


@router.delete("/scenarios/{scenario}", status_code=204)
async def delete_scenario(scenario: UUID, store: Store):
    async with store.db.begin():
        await store.remove(scenario)
    return Response(status_code=204)
