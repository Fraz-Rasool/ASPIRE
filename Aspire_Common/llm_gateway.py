"""Shared LLM policy for RAG, agents, debate and judge."""

import asyncio
import json
import logging
import os
import weakref
from decimal import Decimal

from .usage import reserve, settle

FREE = [
    ("groq/openai/gpt-oss-120b", "GROQ_API_KEY"),
    ("gemini/gemini-3.5-flash-lite", "GEMINI_API_KEY"),
    ("openrouter/z-ai/glm-5.3:free", "OPENROUTER_API_KEY"),
]

# Spread requests sharing a free provider across a single worker event loop.
_next_request = weakref.WeakKeyDictionary()


async def pace(model):
    loop = asyncio.get_running_loop()
    schedule = _next_request.setdefault(loop, {})
    now = loop.time()
    start = max(now, schedule.get(model, now))
    schedule[model] = start + (7 if model.startswith("gemini/") else 2)
    await asyncio.sleep(start - now)


def routes(mode, pin=""):
    if mode not in ("free", "paid", "fallback"):
        raise ValueError("Invalid policy")
    options = []
    if mode != "paid":
        options.extend((model, key, Decimal(0)) for model, key in FREE)
    if mode != "free":
        for item in json.loads(os.getenv("PAID_ROUTES", "[]"))[:2]:
            cap = Decimal(str(item["max_usd"]))
            if cap <= 0 or item["model"].endswith(":free"):
                raise ValueError("Invalid paid route")
            options.append((item["model"], item["key_env"], cap))
    if pin:
        options = [item for item in options if item[0] == pin][:1]
    return options


async def complete(pool, run, operation, messages, mode, pin="", *, agent=False):
    import litellm

    litellm.suppress_debug_info = True
    litellm.set_verbose = False
    for i, (model, key, bound) in enumerate(routes(mode, pin)):
        if not os.getenv(key):
            continue
        if agent and not bound:
            await pace(model)
        call = f"{operation}-{i}"
        if not await reserve(
            pool,
            run,
            call,
            model,
            "usd" if bound else "free",
            bound,
            os.getenv("MONTHLY_USD", "0") if bound else 0,
        ):
            continue
        try:
            response = await asyncio.wait_for(
                litellm.acompletion(
                    model=model,
                    api_key=os.environ[key],
                    messages=messages,
                    **(
                        {}
                        if model == "gemini/gemini-3.5-flash-lite"
                        else {"temperature": 0}
                    ),
                    max_tokens=1400 if agent else 700,
                    **(
                        {"response_format": {"type": "json_object"}}
                        if agent and model.startswith(("groq/", "gemini/"))
                        else {}
                    ),
                    num_retries=0,
                    timeout=42 if agent else 15,
                ),
                48 if agent else 20,
            )
            content = response.choices[0].message.content
            charge = response._hidden_params.get("response_cost") if bound else 0
            if charge is not None:
                await settle(pool, run, call, charge, response.usage.total_tokens)
            if content:
                return content
        except Exception as exc:  # noqa: BLE001 - Handle provider-specific failures at the routing boundary.
            code = getattr(exc, "status_code", None)
            if agent:
                logging.getLogger(__name__).warning(
                    "Agent call %s on %s: %s (%s)",
                    call,
                    model,
                    type(exc).__name__,
                    code,
                )
            if (
                agent
                and pin
                and not bound
                and (code in (429, 500, 502, 503, 504) or isinstance(exc, TimeoutError))
                and not operation.endswith("-retry")
                and "day" not in str(exc).lower()
            ):
                await settle(pool, run, call, 0, status="failed")
                await asyncio.sleep(35 if code == 429 else 4)
                return await complete(
                    pool, run, operation + "-retry", messages, mode, pin, agent=True
                )
            if not bound or code in (400, 401, 403, 404, 429):
                await settle(pool, run, call, 0, status="failed")
            if (
                bound
                and code not in (408, 429, 500, 502, 503, 504)
                and not isinstance(exc, TimeoutError)
            ):
                break
    if pin or mode == "paid":
        raise RuntimeError("Required model unavailable")
    return None
