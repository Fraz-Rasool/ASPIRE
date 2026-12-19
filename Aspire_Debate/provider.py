import asyncio
from Aspire_Common import llm_gateway
from Aspire_Global_RAG import config
from .configuration import ACTIVE


def policy_for(parent):
    policy = {**ACTIVE, "pin": parent.get("pin") or ""}
    if parent.get("evaluation") and (
        not policy["pin"] or parent.get("mode") != policy["mode"]
    ):
        raise ValueError("Respect the original evaluation model and mode")
    if policy["evaluation"] and (
        not parent.get("evaluation") or config.PIN != policy["pin"]
    ):
        raise ValueError("Evaluation needs a matching frozen, pinned parent")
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
