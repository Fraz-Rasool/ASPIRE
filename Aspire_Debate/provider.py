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
    try:
        routes = llm_gateway.routes(policy["mode"], policy["pin"])
        ready = policy["mode"] != "paid" or llm_gateway.paid_ready(policy["pin"])
    except (ArithmeticError, KeyError, TypeError, ValueError, AttributeError) as exc:
        raise RuntimeError("Check PAID_ROUTES and MONTHLY_USD configuration") from exc
    if policy["pin"] and not routes:
        raise ValueError("Parent pin incompatible with debate mode")
    if not ready:
        raise RuntimeError(
            "Configure paid model credentials, routes and monthly budget"
        )
    return policy


class PinnedModelUnavailable(RuntimeError):
    """The only permitted route failed after the gateway's own retry policy."""


def requester(pool, job):
    policy = job["policy"]

    async def ask(n, role, messages, attempt):
        operation = f"m7-{job['id']}-{n}-{role}-{attempt}-lease{job['attempts']}"
        try:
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
        except RuntimeError as exc:
            if policy["pin"] and str(exc) == "Required model unavailable":
                raise PinnedModelUnavailable() from exc
            raise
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
