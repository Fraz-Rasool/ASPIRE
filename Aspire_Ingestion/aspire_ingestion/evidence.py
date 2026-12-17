"""Ingestion read API. Snapshot exports are read as data, never executed."""

import hashlib, hmac, json, os
from datetime import datetime, timezone
from functools import lru_cache
from typing import Literal

import numpy as np
from fastapi import FastAPI, HTTPException, Header, Depends
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import context as state
from . import models, embeddings, retrieval
from . import discovery


def auth(x_api_key: str = Header(default="")):
    if not x_api_key or not hmac.compare_digest(
        os.getenv("ASPIRE_API_KEY", ""), x_api_key
    ):
        raise HTTPException(401, "Invalid key")


app = FastAPI(title="ASPIRE evidence", dependencies=[Depends(auth)])
VERSION = "kb_pilot_v6"


class Frozen:
    name = VERSION

    def __init__(self, root):
        self.sha = hashlib.sha256((root / "manifest.json").read_bytes()).hexdigest()
        manifest = json.loads((root / "manifest.json").read_bytes())
        if (
            self.sha
            != "abe9e51782c906e32646020375ddcd36b3f90c9c8f93eb8ca185197bff93218f"
        ):
            raise ValueError("Manifest mismatch")
        for path, digest in manifest["files"].items():
            if hashlib.sha256((root / path).read_bytes()).hexdigest() != digest:
                raise ValueError("Snapshot integrity failure")
        if (
            manifest["name"],
            manifest["embedding_model"],
            manifest["query_prefix"],
            manifest["retrieval"]["reranker"],
            manifest["embedding_provider"],
        ) != (VERSION, state.MODEL, state.QUERY_PREFIX, state.RERANKER, state.PROVIDER):
            raise ValueError("Snapshot model mismatch")
        self.cutoff = datetime.fromisoformat(manifest["evidence_cutoff"])
        self.data = json.loads((root / "vectors.json").read_bytes())
        self.matrix = np.asarray(self.data.pop("embeddings"), dtype=np.float32)
        self.numbers = json.loads((root / "database.json").read_bytes())[
            "market_observation"
        ]

    def count(self):
        return len(self.data["ids"])

    def get(self, include):
        return self.data

    def query(self, query_embeddings, n_results, where=None):
        scores = self.matrix @ np.asarray(query_embeddings[0], dtype=np.float32)
        filters = (where or {}).get("$and", [where or {}])
        indices = [
            i
            for i in np.argsort(-scores, kind="stable")
            if all(retrieval.matches(self.data["metadatas"][i], f) for f in filters)
        ][:n_results]
        return {
            **{
                k: [[self.data[k][i] for i in indices]]
                for k in ["ids", "documents", "metadatas"]
            },
            "distances": [[float(1 - scores[i]) for i in indices]],
        }


@lru_cache(maxsize=1)
def frozen():
    return Frozen(state.STATE / "snapshots" / VERSION)


class Request(models.Query):
    kb_version: Literal["live", "kb_pilot_v6"]
    metrics: list[str] = []
    days: int = 365
    min_body_words: int = Field(default=30, ge=0, le=100)
    public_topic: str = ""
    public_terms: list[str] = Field(default_factory=list,max_length=12)
    needs: list[str] = Field(default_factory=list,max_length=16)
    places: list[str] = Field(default_factory=list,max_length=14)
    subqueries: list[str] = Field(default_factory=list,max_length=8)


@app.post("/api/evidence")
def fetch(q: Request):
    if q.public_topic and (
        q.kb_version != "live"
        or q.public_topic not in discovery.CHANNELS
        or discovery.CHANNELS[q.public_topic][0] != q.domain
        or q.geography not in ("", "Pakistan")
        or q.days != 365
    ):
        raise HTTPException(422, "Invalid public lookup scope")
    if not 1 <= q.days <= 365 or q.include_synthetic or q.include_below_threshold:
        raise HTTPException(422, "Invalid evidence policy")
    with state.gate:
        snapshot = frozen() if q.kb_version == VERSION else None
        cutoff = snapshot.cutoff if snapshot else datetime.now(timezone.utc)
        if snapshot and not state.reranker():
            raise HTTPException(503, "Frozen reranker unavailable")
        collection = snapshot or state.client().get_collection(state.COLLECTION)
        allowed = None
        if not snapshot:
            with Session(state.engine) as db:
                allowed = {
                    s.id
                    for s in db.scalars(select(state.Source))
                    if s.data.get("enabled") is True
                    and s.data.get("license_status")
                    in {"academic_pilot", "approved_summary"}
                    and s.data.get("evidence_category")
                    not in (None, "", "synthetic", "unverified")
                }
        result = retrieval.search(
            q, collection, cutoff, q.days, allowed_sources=allowed
        )
        if q.public_topic:
            extra, log = discovery.live_candidates(
                q.public_topic,
                q.geography,
                q,
                {h["metadata"].get("source_url") for h in result["evidence"]},
            )
            result["registry_candidates"] = extra
            result["retrieval"]["registry_lookup"] = log
        numbers = []
        for metric in q.metrics[:4]:
            if len(metric) < 3 or not metric.replace(" ", "").isalnum():
                continue
            if snapshot:
                rows = [
                    o
                    for o in snapshot.numbers
                    if metric.casefold() in o["metric"].casefold()
                ]
            else:
                with Session(state.engine) as db:
                    rows = [
                        vars(o)
                        for o in db.scalars(
                            select(state.Observation).where(
                                state.Observation.metric.ilike("%" + metric + "%")
                            )
                        )
                    ]
            valid = [
                o
                for o in rows
                if o["data"].get("mapping_status") == "validated"
                and (
                    not q.geography
                    or q.geography == o["geography"]
                    or (
                        q.geography == "Pakistan"
                        and o["geography"] == "Pakistan (17-city average)"
                    )
                )
                and str(o["period"])[:10] <= cutoff.date().isoformat()
            ]
            for o in sorted(valid, key=lambda o: str(o["period"]), reverse=True)[:8]:
                numbers.append(
                    {
                        **{
                            k: o[k]
                            for k in (
                                "id",
                                "metric",
                                "period",
                                "value",
                                "unit",
                                "geography",
                                "document_id",
                            )
                        },
                        "provenance": {
                            k: o["data"].get(k)
                            for k in (
                                "mapping_status",
                                "source_id",
                                "row_number",
                                "reconciliation",
                            )
                        },
                    }
                )
        return dict(
            result,
            kb_version=q.kb_version,
            manifest=snapshot.sha if snapshot else None,
            cutoff=cutoff,
            observations=numbers,
        )
