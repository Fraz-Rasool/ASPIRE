import json
from pathlib import Path
from uuid import uuid4

from sqlalchemy import Date, String, cast, func, insert, select, update

from app.db.business import ACTIVE, results, runs, snapshots
from app.services.auth import AuthProblem
from app.services.outputs import Output
from app.services.scenarios import stamp

STAGES = ("retrieval", "agents", "debate", "outlook", "simulation", "confidence", "recommendation")
ROLES = ("ceo", "finance", "marketing", "product")
INPUTS = ("title", "description", "assumptions", "constraints")
FIXTURE_RESULT = json.loads(Path(__file__).with_name("development-result-v1.json").read_text(encoding="utf8"))


def initial(identifier, scenario, now, fixture):
    return {
        "runId": str(identifier),
        "scenarioId": scenario["id"],
        "title": scenario["title"],
        "revision": 0,
        "status": "queued",
        "source": "backend",
        **({"fixture": True} if fixture != "external" else {}),
        "createdAt": stamp(now),
        "stages": {stage: {"status": "pending"} for stage in STAGES},
        "agents": {role: {"status": "waiting"} for role in ROLES},
        "evidence": {"status": "pending"},
        "debate": {"status": "pending", "round": 0},
        "activity": [],
        "cancellationSupported": True,
    }


class Runs:
    def __init__(self, store):
        self.store = store
        self.db, self.owner, self.clock = store.db, store.owner, store.clock

    def owned(self):
        return select(runs).where(runs.c.owner_id == self.owner)

    async def row(self, run, lock=False):
        query = self.owned().where(runs.c.id == run)
        row = (await self.db.execute(query.with_for_update() if lock else query)).mappings().one_or_none()
        if row is None:
            raise AuthProblem(404, "missing")
        return row

    async def start(self, scenario_id, request_key, fixture):
        scenario = await self.store.content(await self.store.row(scenario_id, lock=True))
        previous = (
            (await self.db.execute(self.owned().where(runs.c.request_key == request_key)))
            .mappings()
            .one_or_none()
        )
        if previous:
            if previous["scenario_id"] != scenario_id or previous["fixture"] != fixture:
                raise AuthProblem(409, "conflict")
            return {"runId": str(previous["id"]), "existing": True}
        if scenario["status"] != "Saved":
            raise AuthProblem(409, "conflict")
        if await self.db.scalar(
            select(runs.c.id).where(
                runs.c.scenario_id == scenario_id,
                runs.c.status.in_(ACTIVE),
            )
        ):
            raise AuthProblem(409, "conflict")
        identifier, now = uuid4(), self.clock()
        # Same key used concurrently against different scenarios is also rejected.
        from sqlalchemy.dialects.postgresql import insert as pg_insert

        inserted = await self.db.scalar(
            pg_insert(runs)
            .values(
                id=identifier,
                owner_id=self.owner,
                scenario_id=scenario_id,
                request_key=request_key,
                title=scenario["title"],
                status="queued",
                revision=0,
                progress=initial(identifier, scenario, now, fixture),
                created_at=now,
                fixture=fixture,
                stage_index=0,
                retry=0,
            )
            .on_conflict_do_nothing()
            .returning(runs.c.id)
        )
        if not inserted:
            raise AuthProblem(409, "conflict")
        context = json.dumps({name: scenario[name] for name in INPUTS}, ensure_ascii=False)
        await self.db.execute(
            insert(snapshots).values(
                run_id=identifier,
                scenario_version=scenario["version"],
                schema_version=1,
                context=self.store.cipher.seal(context, f"run:{identifier}:context"),
            )
        )
        return {"runId": str(identifier)}

    async def cancel(self, row):
        if row["status"] not in ACTIVE:
            return row["progress"]
        progress = row["progress"]
        now = self.clock()
        progress.update(
            status="cancelled",
            revision=row["revision"] + 1,
            finishedAt=stamp(now),
            cancellationSupported=False,
        )
        progress["activity"] = [
            *progress["activity"][-29:],
            {
                "sequence": progress["revision"],
                "at": stamp(now),
                "summary": "Analysis cancelled.",
            },
        ]
        for stage in progress["stages"].values():
            if stage["status"] != "completed":
                stage["status"] = "cancelled"
        for agent in progress["agents"].values():
            agent["status"] = "cancelled"
        await self.db.execute(
            update(runs)
            .where(runs.c.id == row["id"])
            .values(
                progress=progress,
                status="cancelled",
                revision=progress["revision"],
                finished_at=now,
                lease_id=None,
                lease_until=None,
            )
        )
        return progress

    async def result(self, row):
        if row["status"] != "completed":
            raise AuthProblem(409, "conflict")
        pair = (
            await self.db.execute(
                select(results.c.payload, snapshots.c.context, results.c.id)
                .join(
                    snapshots,
                    snapshots.c.run_id == results.c.run_id,
                )
                .where(
                    results.c.run_id == row["id"],
                    results.c.schema_version == 1,
                    snapshots.c.schema_version == 1,
                )
            )
        ).one_or_none()
        if not pair:
            raise AuthProblem(404, "missing")
        payload, encrypted, reference = pair
        context = json.loads(self.store.cipher.open(encrypted, f"run:{row['id']}:context"))
        return {**self.validated(row, payload, reference), "scenario": context}

    def validated(self, row, payload, reference):
        fixture = row["fixture"] != "external"
        summary = row["progress"].get("result") or {}
        try:
            if not fixture:
                raw = self.store.cipher.open(
                    bytes.fromhex(payload["sealed"]), f"result:{row['id']}:{reference}"
                )
                payload = json.loads(raw)
            if (
                row["status"] != "completed"
                or payload["runId"] != str(row["id"])
                or payload["scenarioId"] != str(row["scenario_id"])
                or payload["reference"] != str(reference)
                or summary.get("reference") != str(reference)
                or payload["completedAt"] != row["progress"].get("finishedAt")
                or payload["source"] != "backend"
                or ("fixture" in payload) != fixture
                or fixture
                and payload["fixture"] is not True
                or summary.get("confidence") != payload["confidence"]["score"]
                or summary.get("limitedEvidence") is not payload["evidence"]["limited"]
                or row["progress"]["evidence"]["chunks"] != payload["evidence"]["chunks"]
                or payload["durationSeconds"] < 0
            ):
                raise ValueError("Result mismatch")
            content = {
                key: value
                for key, value in payload.items()
                if key
                not in {
                    "runId",
                    "scenarioId",
                    "reference",
                    "completedAt",
                    "source",
                    "fixture",
                    "durationSeconds",
                }
            }
            validated = Output.model_validate(content)
            if validated.content() != content:
                raise ValueError("Stored result is not canonical")
            if fixture and content != {k: v for k, v in FIXTURE_RESULT.items() if k != "durationSeconds"}:
                raise ValueError("Fixture mismatch")
            return payload
        except (KeyError, TypeError, ValueError, AttributeError):
            raise AuthProblem(503, "unavailable") from None

    async def history(self, limit, after, order, status, q, from_date, to_date):
        payload = results.c.payload
        score = func.coalesce(runs.c.progress["result"]["confidence"].as_float(), -1)
        query = (
            select(
                runs.c.id,
                runs.c.progress,
                runs.c.created_at,
                runs.c.scenario_id,
                runs.c.status,
                runs.c.fixture,
                results.c.id.label("reference"),
                payload,
                score.label("score"),
            )
            .outerjoin(
                results,
                results.c.run_id == runs.c.id,
            )
            .where(runs.c.owner_id == self.owner)
        )
        if status:
            query = query.where(runs.c.status == status)
        if q:
            query = query.where(
                runs.c.title.icontains(q, autoescape=True)
                | cast(runs.c.id, String).startswith(q.lower(), autoescape=True)
            )
        if from_date:
            query = query.where(func.timezone("UTC", runs.c.created_at).cast(Date) >= from_date)
        if to_date:
            query = query.where(func.timezone("UTC", runs.c.created_at).cast(Date) <= to_date)
        total = await self.db.scalar(select(func.count()).select_from(query.subquery()))
        if after:
            boundary = (await self.db.execute(query.where(runs.c.id == after))).mappings().one_or_none()
            if not boundary:
                raise AuthProblem(400, "invalid")
            date_after = (
                (
                    (runs.c.created_at > boundary["created_at"])
                    | ((runs.c.created_at == boundary["created_at"]) & (runs.c.id > after))
                )
                if order == "oldest"
                else (
                    (runs.c.created_at < boundary["created_at"])
                    | ((runs.c.created_at == boundary["created_at"]) & (runs.c.id < after))
                )
            )
            query = query.where(
                (score < boundary["score"]) | ((score == boundary["score"]) & date_after)
                if order == "confidence"
                else date_after
            )
        sort = (
            (runs.c.created_at.asc(), runs.c.id.asc())
            if order == "oldest"
            else (runs.c.created_at.desc(), runs.c.id.desc())
        )
        if order == "confidence":
            sort = (score.desc(), *sort)
        rows = (await self.db.execute(query.order_by(*sort).limit(limit + 1))).mappings().all()
        items = []
        for row in rows[:limit]:
            progress = row["progress"]
            item = {
                key: progress[key]
                for key in (
                    "runId",
                    "scenarioId",
                    "title",
                    "status",
                    "createdAt",
                    "finishedAt",
                    "failure",
                    "fixture",
                )
                if key in progress
            }
            item["runResult"] = progress.get("result")
            if row["status"] == "completed" and row["payload"] is None:
                raise AuthProblem(503, "unavailable")
            if row["payload"] is not None:
                result = self.validated(row, row["payload"], row["reference"])
                item["result"] = {
                    "confidence": result["confidence"]["score"],
                    "trend": result["trend"]["label"],
                    "risk": result["risk"]["level"],
                    "limitedEvidence": result["evidence"]["limited"],
                    "exportable": True,
                }
            items.append(item)
        return {
            "items": items,
            "next": str(rows[limit - 1]["id"]) if len(rows) > limit else None,
            "total": total,
        }
