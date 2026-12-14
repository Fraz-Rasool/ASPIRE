"""No ingestion database dependencies cross this boundary."""

import os

import httpx

from . import config as cfg


async def retrieve(text, domain="", geography="", metrics=(), background=False):
    payload = dict(
        text=text,
        domain=domain,
        geography=geography,
        metrics=metrics,
        kb_version=cfg.VERSION,
        include_background=background,
        top_k=8,
    )
    async with httpx.AsyncClient(timeout=150, trust_env=False) as client:
        response = await client.post(
            cfg.INGEST + "/api/evidence",
            json=payload,
            headers={"X-API-Key": os.environ["ASPIRE_API_KEY"]},
        )
        response.raise_for_status()
        data = response.json()
    validate(data)
    return data


def validate(data):
    if data["kb_version"] != cfg.VERSION or (
        not cfg.LIVE_MODE and data["manifest"] != cfg.MANIFEST
    ):
        raise ValueError("Unexpected knowledge base")
    for hit in data["evidence"]:
        if not hit["relevant"] or hit["metadata"]["evidence_category"] == "synthetic":
            raise ValueError("Disallowed evidence")
    for obs in data["observations"]:
        if obs["provenance"]["mapping_status"] != "validated":
            raise ValueError("Provisional observation")
