"""Run alongside the existing authenticated read API in the ingestion environment."""

from functools import lru_cache
from threading import Lock
from typing import Literal

from aspire_ingestion.embeddings import embedding_model
from aspire_ingestion.evidence import app
from pydantic import BaseModel, Field

from .library import BOOKS, ROOT, VERSION, digest, sections

lock = Lock()


class Query(BaseModel):
    text: str = Field(min_length=1, max_length=2500)
    version: Literal["1.0"]


@lru_cache(maxsize=1)
def collection():
    import chromadb

    rows = sections()
    model = embedding_model()
    key = digest(
        [
            model.get_sentence_embedding_dimension()
            if hasattr(model, "get_sentence_embedding_dimension")
            else str(model),
            str(model),
            rows,
        ]
    )
    client = chromadb.PersistentClient(path=str(ROOT / "chroma"))
    index = client.get_or_create_collection(
        "playbooks-" + key, metadata={"hnsw:space": "cosine"}, embedding_function=None
    )
    if index.count() != len(rows):
        vectors = model.encode(
            [r["method"] + " " + r["body"] for r in rows],
            batch_size=8,
            normalize_embeddings=True,
        )
        index.upsert(
            ids=[r["section_id"] for r in rows],
            documents=[r["body"] for r in rows],
            metadatas=[
                {
                    k: r[k]
                    for k in (
                        "agent_role",
                        "version",
                        "domain",
                        "page",
                        "title",
                        "method",
                    )
                }
                for r in rows
            ],
            embeddings=vectors.tolist(),
        )
    return index


@lru_cache(maxsize=96)
def lookup(text):
    index = collection()
    vec = embedding_model().encode(
        ["Represent this sentence for searching relevant passages: " + text],
        normalize_embeddings=True,
    )
    result = {}
    for role in BOOKS:
        res = index.query(
            query_embeddings=vec.tolist(),
            where={"$and": [{"agent_role": role}, {"version": VERSION}]},
            n_results=9,
        )
        hits = []
        for i, key in enumerate(res["ids"][0]):
            m = res["metadatas"][0][i]
            if res["distances"][0][i] > 0.57 or any(
                r["method"] == m["method"] for r in hits
            ):
                continue
            hits.append(dict(m, id=key, text=res["documents"][0][i]))
            if len(hits) == 3:
                break
        result[role] = hits
    return result


@app.post("/api/agent-methods")
def search(query: Query):
    with lock:
        return lookup(query.text)
