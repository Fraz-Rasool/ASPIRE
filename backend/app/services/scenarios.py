import json
import re
from datetime import UTC, date
from math import isfinite
from pathlib import Path
from uuid import uuid4

from sqlalchemy import delete, insert, select, update

from app.db.business import ACTIVE, context_rows, runs, scenarios
from app.services.auth import AuthProblem

SECTIONS = ("assumptions", "constraints")
CATALOGUE = json.loads(Path(__file__).with_name("scenario-catalogue.json").read_text(encoding="utf8"))


def valid_context(section, field):
    opposite = "constraints" if section == "assumptions" else "assumptions"
    if field.kind in CATALOGUE[opposite]:
        return False
    kind = CATALOGUE[section].get(field.kind)
    value = field.value
    if kind in ("money", "duration"):
        pattern = (
            r"([0-9]+(?:\.[0-9]{1,2})?) [A-Z]{3}"
            if kind == "money"
            else r"([0-9]+(?:\.[0-9]+)?) (?:days?|weeks?|months?|years?)"
        )
        match = re.fullmatch(pattern, value, 0 if kind == "money" else re.IGNORECASE)
        return bool(match and isfinite(float(match[1])) and (kind == "money" or float(match[1]) > 0))
    if kind == "date":
        try:
            return date.fromisoformat(value).isoformat() == value
        except ValueError:
            return False
    if kind == "level":
        return value in ("Low", "Medium", "High")
    if kind in ("integer", "quantity", "rate", "percentage"):
        if not re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", value):
            return False
        number = float(value)
        return isfinite(number) and (
            kind == "rate"
            or kind == "percentage"
            and 0 <= number <= 100
            or kind == "quantity"
            and number >= 0
            or kind == "integer"
            and number.is_integer()
            and 0 <= number < 2**53
        )
    return True


def stamp(value):
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


class Scenarios:
    def __init__(self, db, owner, cipher, clock):
        self.db, self.owner, self.cipher, self.clock = db, owner, cipher, clock

    def owned(self):
        return select(scenarios).where(
            scenarios.c.owner_id == self.owner,
            scenarios.c.deleted_at.is_(None),
        )

    async def row(self, scenario, lock=False):
        query = self.owned().where(scenarios.c.id == scenario)
        row = (await self.db.execute(query.with_for_update() if lock else query)).mappings().one_or_none()
        if row is None:
            raise AuthProblem(404, "missing")
        return row

    async def content(self, row):
        records = await self.db.execute(
            select(context_rows)
            .where(
                context_rows.c.scenario_id == row["id"],
            )
            .order_by(context_rows.c.section, context_rows.c.position)
        )
        return self.decode(row, records.mappings())

    def decode(self, row, records):
        key = str(row["id"])
        fields = {section: [] for section in SECTIONS}
        for field in records:
            section, index = field["section"], field["position"]
            fields[section].append(
                {
                    "kind": field["kind"],
                    "value": self.cipher.open(field["value"], f"scenario:{key}:{section}:{index}"),
                }
            )
        return {
            "id": key,
            "title": row["title"],
            "status": row["status"],
            "version": row["version"],
            "description": self.cipher.open(row["description"], f"scenario:{key}:description"),
            "createdAt": stamp(row["created_at"]),
            "updatedAt": stamp(row["updated_at"]),
            **fields,
        }

    async def list(self):
        rows = (
            (
                await self.db.execute(
                    self.owned().order_by(
                        scenarios.c.updated_at.desc(),
                        scenarios.c.id.desc(),
                    )
                )
            )
            .mappings()
            .all()
        )
        if not rows:
            return []
        fields = {row["id"]: [] for row in rows}
        records = await self.db.execute(
            select(context_rows)
            .where(context_rows.c.scenario_id.in_(list(fields)))
            .order_by(context_rows.c.scenario_id, context_rows.c.section, context_rows.c.position)
        )
        for record in records.mappings():
            fields[record["scenario_id"]].append(record)
        return [self.decode(row, fields[row["id"]]) for row in rows]

    async def remove(self, scenario):
        # Run creation locks this same scenario before it checks or inserts a run.
        await self.row(scenario, lock=True)
        active_run = await self.db.scalar(
            select(runs.c.id).where(
                runs.c.scenario_id == scenario,
                runs.c.owner_id == self.owner,
                runs.c.status.in_(ACTIVE),
            )
        )
        if active_run is not None:
            raise AuthProblem(409, "active_run")
        await self.db.execute(
            delete(scenarios).where(
                scenarios.c.id == scenario,
                scenarios.c.owner_id == self.owner,
            )
        )

    async def write(self, data, previous=None):
        identifier = previous["id"] if previous else uuid4()
        now = self.clock()
        options = {
            "title": data["title"],
            "status": data["status"],
            "updated_at": now,
            "description": self.cipher.seal(data["description"], f"scenario:{identifier}:description"),
        }
        if previous:
            if data.get("version") != previous["version"]:
                raise AuthProblem(409, "conflict")
            statement = (
                update(scenarios)
                .where(scenarios.c.id == identifier)
                .values(version=previous["version"] + 1, **options)
            )
            await self.db.execute(delete(context_rows).where(context_rows.c.scenario_id == identifier))
        else:
            statement = insert(scenarios).values(
                id=identifier, owner_id=self.owner, created_at=now, version=1, **options
            )
        row = (await self.db.execute(statement.returning(scenarios))).mappings().one()
        context = [
            {
                "scenario_id": identifier,
                "section": section,
                "position": index,
                "kind": field["kind"],
                "value": self.cipher.seal(field["value"], f"scenario:{identifier}:{section}:{index}"),
            }
            for section in SECTIONS
            for index, field in enumerate(data[section])
        ]
        if context:
            await self.db.execute(insert(context_rows), context)
        return await self.content(row)
