"""Atomic monthly reservations. A timed-out request stays held for reconciliation."""

from datetime import datetime, timezone
from decimal import Decimal


async def reserve(pool, run, call, model, resource, amount, limit):
    amount, limit = Decimal(str(amount)), Decimal(str(limit))
    if not 0 <= amount <= limit:
        return False
    period = datetime.now(timezone.utc).date().replace(day=1)
    async with pool.connection() as c, c.transaction():
        await c.execute(
            "INSERT INTO usage.budgets(period,resource) VALUES(%s,%s) ON CONFLICT DO NOTHING",
            (period, resource),
        )
        b = await (
            await c.execute(
                "SELECT * FROM usage.budgets WHERE period=%s AND resource=%s FOR UPDATE",
                (period, resource),
            )
        ).fetchone()
        if b["used"] + b["held"] + amount > limit:
            return False
        added = await c.execute(
            "INSERT INTO usage.calls(run_id,call_id,model,resource,period,reserved,status) VALUES(%s,%s,%s,%s,%s,%s,'held') ON CONFLICT DO NOTHING",
            (run, call, model, resource, period, amount),
        )
        if not added.rowcount:
            return False
        await c.execute(
            "UPDATE usage.budgets SET held=held+%s WHERE period=%s AND resource=%s",
            (amount, period, resource),
        )
        return True


async def settle(pool, run, call, actual, tokens=0, status="ok"):
    async with pool.connection() as c, c.transaction():
        row = await (
            await c.execute(
                "UPDATE usage.calls SET status=%s,actual=%s,tokens=%s WHERE run_id=%s AND call_id=%s AND status='held' RETURNING *",
                (status, actual, tokens, run, call),
            )
        ).fetchone()
        if row:
            await c.execute(
                "UPDATE usage.budgets SET used=used+%s,held=held-%s WHERE period=%s AND resource=%s",
                (actual, row["reserved"], row["period"], row["resource"]),
            )


async def report(pool, run):
    async with pool.connection() as c:
        return await (
            await c.execute(
                "SELECT call_id,model,resource,tokens,status,actual::float,reserved::float FROM usage.calls WHERE run_id=%s ORDER BY created",
                (run,),
            )
        ).fetchall()
