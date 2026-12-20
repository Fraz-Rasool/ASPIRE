"""Process authenticated orchestration or explicit development runs with fenced leases."""

import asyncio
import json
import logging
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import insert, or_, select, update
from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings
from app.db.business import results, runs
from app.db.session import engine_for, selector_loop, sessions_for
from app.orchestration import HttpsOrchestrator, Orchestrator, request_for
from app.security.business import BusinessCipher
from app.services.auth import utc_now
from app.services.outputs import Output
from app.services.runs import ACTIVE, FIXTURE_RESULT, STAGES
from app.services.scenarios import stamp

logger = logging.getLogger(__name__)


class DevelopmentRunner:
    payload = FIXTURE_RESULT

    async def step(self, row):
        await asyncio.sleep(1.3)
        if row["stage_index"] == 1 and (
            row["fixture"] == "failed" or row["fixture"] == "retry" and not row["retry"]
        ):
            raise StageFailure
        return self.payload if row["stage_index"] == len(STAGES) - 1 else None


class StageFailure(Exception):
    pass


async def claim(sessions, clock=utc_now, *, external=False):
    async with sessions.begin() as db:
        now = clock()
        row = (
            (
                await db.execute(
                    select(runs)
                    .where(
                        (runs.c.fixture == "external")
                        if external
                        else runs.c.fixture.in_(("standard", "failed", "retry")),
                        runs.c.status.in_(ACTIVE),
                        or_(runs.c.lease_until.is_(None), runs.c.lease_until <= now),
                    )
                    .order_by(runs.c.created_at, runs.c.id)
                    .limit(1)
                    .with_for_update(skip_locked=True)
                )
            )
            .mappings()
            .one_or_none()
        )
        if not row:
            return None
        progress = row["progress"]
        stage = STAGES[row["stage_index"]]
        progress.update(stage=stage, status="running", revision=row["revision"] + 1)
        progress.setdefault("startedAt", stamp(now))
        progress["activity"] = [
            *progress["activity"][-29:],
            {
                "sequence": progress["revision"],
                "at": stamp(now),
                "summary": f"{stage.title()} {'retry started' if row['retry'] else 'started'}.",
            },
        ]
        progress["stages"][stage].update(status="retrying" if row["retry"] else "running")
        progress["stages"][stage].setdefault("startedAt", stamp(now))
        if stage == "agents":
            progress["agents"] = {role: {"status": "analyzing"} for role in progress["agents"]}
        result = await db.execute(
            update(runs)
            .where(runs.c.id == row["id"])
            .values(
                status="running",
                progress=progress,
                revision=progress["revision"],
                lease_id=uuid4(),
                lease_until=now + timedelta(seconds=30),
            )
            .returning(runs)
        )
        return result.mappings().one()


async def finish(sessions, claimed, payload, failed=False, clock=utc_now, *, cipher=None, reason="stage"):
    async with sessions.begin() as db:
        row = (
            (
                await db.execute(
                    select(runs)
                    .where(
                        runs.c.id == claimed["id"],
                        runs.c.lease_id == claimed["lease_id"],
                        runs.c.status == "running",
                        runs.c.revision == claimed["revision"],
                    )
                    .with_for_update()
                )
            )
            .mappings()
            .one_or_none()
        )
        now = clock()
        if not row or row["lease_until"] <= now:
            return
        progress = row["progress"]
        progress["revision"] += 1
        stage = STAGES[row["stage_index"]]
        fields = {
            "lease_id": None,
            "lease_until": None,
            "revision": progress["revision"],
            "progress": progress,
        }
        external = row["fixture"] == "external"
        if not failed:
            try:
                if (stage == STAGES[-1]) != (payload is not None):
                    raise ValueError("Unexpected result timing")
                if payload is not None:
                    if not external:
                        if payload != FIXTURE_RESULT:
                            raise ValueError("Development payload mismatch")
                        payload = {k: v for k, v in payload.items() if k != "durationSeconds"}
                    payload = Output.model_validate(payload).content()
                    if external and len(json.dumps(payload, ensure_ascii=False).encode()) > 1750000:
                        raise ValueError("Stored result exceeds browser limit")
                    if external and cipher is None:
                        raise ValueError("Missing result cipher")
            except (ValueError, TypeError):
                failed = True
        if failed:
            fields["retry"] = 1
            progress["stages"][stage].update(status="retrying", retry=1)
            if row["retry"]:
                progress.update(
                    status="failed", failure=reason, finishedAt=stamp(now), cancellationSupported=False
                )
                progress["stages"][stage].update(status="failed", finishedAt=stamp(now))
                fields.update(status="failed", finished_at=now)
        else:
            progress["stages"][stage].update(status="completed", finishedAt=stamp(now))
            fields.update(stage_index=row["stage_index"] + 1, retry=0)
            if payload is not None:
                reference = uuid4()
                stored = {
                    **payload,
                    "runId": str(row["id"]),
                    "scenarioId": str(row["scenario_id"]),
                    "source": "backend",
                    "reference": str(reference),
                    "completedAt": stamp(now),
                    **({} if external else {"fixture": True}),
                    "durationSeconds": max(0, (now - row["created_at"]).total_seconds()),
                }
                envelope = stored
                if external:
                    envelope = {
                        "sealed": cipher.seal(
                            json.dumps(stored, ensure_ascii=False), f"result:{row['id']}:{reference}"
                        ).hex()
                    }
                await db.execute(
                    insert(results).values(run_id=row["id"], id=reference, schema_version=1, payload=envelope)
                )
                rounds = stored["consensus"]["rounds"]
                progress.update(
                    status="completed",
                    finishedAt=stamp(now),
                    cancellationSupported=False,
                    result={
                        "reference": str(reference),
                        "limitedEvidence": stored["evidence"]["limited"],
                        "confidence": stored["confidence"]["score"],
                    },
                    agents={role: {"status": "final-ready"} for role in progress["agents"]},
                    evidence={
                        "status": "limited" if stored["evidence"]["limited"] else "available",
                        "chunks": stored["evidence"]["chunks"],
                    },
                    debate={
                        "status": "not-needed"
                        if not rounds
                        else "round-limit"
                        if rounds == 3
                        else "early-consensus",
                        "round": rounds,
                    },
                )
                fields.update(status="completed", finished_at=now)
        progress["activity"] = [
            *progress["activity"][-29:],
            {
                "sequence": progress["revision"],
                "at": stamp(now),
                "summary": f"{stage.title()} {progress['stages'][stage]['status']}.",
            },
        ]
        await db.execute(update(runs).where(runs.c.id == row["id"]).values(**fields))


async def remote_stage(sessions, row, cipher, runner: Orchestrator):
    request = await request_for(sessions, row, cipher)
    task = asyncio.create_task(runner.execute(request))
    try:
        while not task.done():
            done, _ = await asyncio.wait({task}, timeout=0.5)
            if done:
                break
            async with sessions() as db:
                lease = await db.scalar(select(runs.c.lease_id).where(runs.c.id == row["id"]))
            if lease != row["lease_id"]:
                task.cancel()
                if lease is None:
                    await asyncio.wait_for(runner.cancel(row["id"]), timeout=2)
                return None
        reply = task.result()
        if (reply.runId, reply.stage, reply.attempt) != (request.runId, request.stage, request.attempt):
            raise ValueError("Mismatched stage response")
        return reply
    finally:
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)


async def process_stage(sessions, row, runner, cipher, clock=utc_now, timeout=25):
    reason = "stage"
    payload = None
    failed = False
    try:
        async with asyncio.timeout(timeout):
            if row["fixture"] == "external":
                reply = await remote_stage(sessions, row, cipher, runner)
                if reply is None:
                    return
                if reply.failure:
                    failed, reason = True, reply.failure
                elif reply.result:
                    payload = reply.result.content()
            else:
                payload = await runner.step(row)
    except SQLAlchemyError:
        raise  # Reclaim after lease expiry with the same idempotency key.
    except Exception as exc:  # noqa: BLE001 - redact errors at the process or request boundary
        failed = True
        logger.warning(
            "stage_failed run=%s stage=%s attempt=%s kind=%s",
            row["id"],
            row["stage_index"],
            row["retry"] + 1,
            type(exc).__name__,
        )
    await finish(sessions, row, payload, failed, clock, cipher=cipher, reason=reason)


async def main():
    settings = Settings()
    external = bool(settings.aspire_orchestrator_url)
    if not (settings.aspire_dev_runner or external) or settings.aspire_data_key is None:
        raise SystemExit("No analysis runner configured.")
    engine = engine_for(settings.sqlalchemy_database_url, settings.aspire_db_role)
    sessions = sessions_for(engine)
    runner = HttpsOrchestrator(settings) if external else DevelopmentRunner()
    cipher = BusinessCipher(settings.aspire_data_key)
    try:
        while True:
            try:
                row = await claim(sessions, external=external)
                if row:
                    await process_stage(sessions, row, runner, cipher)
                else:
                    await asyncio.sleep(0.35)
            except Exception as exc:  # noqa: BLE001 - redact errors at the process or request boundary
                logger.warning("worker_iteration_failed kind=%s", type(exc).__name__)
                await asyncio.sleep(1)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    with asyncio.Runner(loop_factory=selector_loop) as loop:
        loop.run(main())
