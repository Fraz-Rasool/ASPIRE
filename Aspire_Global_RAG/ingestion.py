"""No ingestion database dependencies cross this boundary."""

import os

import httpx

from . import config as cfg


async def retrieve(
    text,
    domain="",
    geography="",
    metrics=(),
    background=False,
    public_topic="",
    scope=None,
    subqueries=(),
):
    payload = dict(
        text=text,
        domain=domain,
        geography=geography,
        metrics=metrics,
        kb_version=cfg.VERSION,
        include_background=background,
        top_k=14,
        min_body_words=cfg.MIN_BODY_WORDS,
        subqueries=list(subqueries),
    )
    if public_topic and cfg.LIVE_MODE and cfg.EXTERNAL and not cfg.EVALUATION_MODE:
        payload["public_topic"] = public_topic
        if scope:
            payload.update(
                places=scope.get("locations", []),
                public_terms=scope.get("public_terms", []),
                needs=scope.get("unresolved", scope.get("required", []))[:16],
            )
    async with httpx.AsyncClient(timeout=150, trust_env=False) as client:
        response = await client.post(
            cfg.INGEST + "/api/evidence",
            json=payload,
            headers={"X-API-Key": os.environ["ASPIRE_API_KEY"]},
        )
        response.raise_for_status()
        data = response.json()
    if "registry_candidates" in data:
        if not payload.get("public_topic"):
            raise ValueError("Unexpected public lookup")
        data["evidence"].extend(data.pop("registry_candidates"))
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
        if hit.get("body_words", 0) < cfg.MIN_BODY_WORDS:
            raise ValueError(
                "Evidence reader returned a passage below the body-text threshold"
            )
    for obs in data["observations"]:
        if obs["provenance"]["mapping_status"] != "validated":
            raise ValueError("Provisional observation")
