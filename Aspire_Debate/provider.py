import asyncio
from Aspire_Common import llm_gateway
from .configuration import ACTIVE


def policy_for(parent):
    policy = {**ACTIVE, "pin": parent.get("pin") or ""}
    if policy["pin"] and not llm_gateway.routes(policy["mode"], policy["pin"]):
        raise ValueError("Parent pin incompatible with debate mode")
    if policy["mode"] == "paid" and not llm_gateway.paid_ready(policy["pin"]):
        raise RuntimeError(
            "Configure paid model credentials, routes and monthly budget"
        )
    return policy


def requester(pool, job):
    policy = job["policy"]

    async def ask(n, role, messages, attempt):
        operation = f"m7-{job['id']}-{n}-{role}-{attempt}-lease{job['attempts']}"
        async with asyncio.timeout(215):
            raw = await llm_gateway.complete(
                pool,
                str(job["rag_run_id"]),
                operation,
                messages,
                policy["mode"],
                policy["pin"],
                agent=True,
                repair=bool(attempt),
            )
        if not raw:
            raise RuntimeError("No available model")
        return (
            raw.strip()
            .removeprefix("```json")
            .removeprefix("```")
            .removesuffix("```")
            .strip()
        )

    return ask
