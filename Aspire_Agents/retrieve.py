import os

import httpx

from Aspire_Global_RAG import config

from .library import VERSION


async def enrich(packets):
    scenario = packets["ceo"].scenario
    text = " ".join(
        [scenario.title, scenario.description]
        + [r.label for r in scenario.assumptions + scenario.constraints]
    )
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=120) as client:
            response = await client.post(
                config.INGEST + "/api/agent-methods",
                headers={"X-API-Key": os.getenv("ASPIRE_API_KEY", "")},
                json={"text": text[:2500], "version": VERSION},
            )
            data = response.raise_for_status().json()
            for role, packet in packets.items():
                hits = data[role]
                if len(hits) > 3 or any(
                    h["agent_role"] != role
                    or h["version"] != VERSION
                    or not h["id"].startswith(role + "-")
                    or not h["text"]
                    for h in hits
                ):
                    raise ValueError("Unexpected method")
            for role, packet in packets.items():
                packet.methods = data[role]
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        for packet in packets.values():
            packet.limitations.append("Optional playbook lookup unavailable.")
