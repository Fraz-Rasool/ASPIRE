"""Paired replay against immutable parent records. Exports CSV for blind grading."""

import argparse
import asyncio
import csv
import json
import sys
import uuid
from pathlib import Path

from psycopg.types.json import Jsonb

from Aspire_Common.llm_gateway import routes
from Aspire_Global_RAG import config, db

from . import store, worker
from .holdouts import REVIEW


async def run_pair(pool, graph, parent, key, pin, enabled):
    owner = uuid.uuid4()
    async with pool.connection() as c:
        policy = dict(
            parent["policy"],
            pin=pin,
            agent_evaluation=True,
            agent_prompt=worker.runner.PROMPT_VERSION,
        )
        job = await (
            await c.execute(
                """INSERT INTO agents.runs(id,rag_run_id,request_key,policy,use_playbooks,owner,status,lease_until,attempts)
            VALUES(%s,%s,%s,%s,%s,%s,'running',now()+interval '60 seconds',1)
            ON CONFLICT(request_key) DO UPDATE SET request_key=excluded.request_key RETURNING *""",
                (uuid.uuid4(), parent["id"], key, Jsonb(policy), enabled, owner),
            )
        ).fetchone()
    if (
        job["policy"] != policy
        or job["rag_run_id"] != parent["id"]
        or job["use_playbooks"] != enabled
    ):
        raise ValueError("Evaluation key conflict")
    job["output"] = parent["output"]
    if job["owner"] == owner:
        await worker.process_job(pool, graph, job)
    elif job["status"] == "running":
        raise RuntimeError(
            "Existing analysis still running. Resume with the same tag once complete."
        )
    async with pool.connection() as c:
        results = await store.results(c, job["id"])
    return str(job["id"]), results


def audit(role, result, enabled):
    packet = result["packet"]
    assert role == packet["role"] == result["role"]
    assert all(m["agent_role"] == role for m in packet["methods"])
    if not enabled:
        assert not packet["methods"]
    d = result["decision"]
    if not d:
        return False
    assert d["confidence"] <= packet["cap"]
    ids = {
        item["id"]
        for group in ("evidence", "observations", "calculations", "benchmarks")
        for item in packet[group]
    }
    refs = {r for claim in d["claims"] for r in claim["refs"]}
    assert refs <= ids and (
        not packet["evidence"] or refs.intersection(h["id"] for h in packet["evidence"])
    )
    assert set(d["method_ids"]) <= {m["id"] for m in packet["methods"]}
    assert set(d["constraint_checks"]) == {
        r["id"] for r in packet["scenario"]["constraints"]
    }
    return True


async def evaluate(args):
    if (
        config.AGENT_LLM_MODE != "free"
        or config.LLM_MODE != "free"
        or not routes("free", args.pin)
    ):
        raise ValueError("Select a configured free model")
    REVIEW.mkdir(exist_ok=True, parents=True)
    async with db.resources() as (pool, _):
        graph = worker.build(pool)
        failures = 0
        for path in args.inputs:
            record = json.loads(path.read_bytes())
            if record["status"] != "complete":
                raise ValueError(path.name)
            async with pool.connection() as c:
                parent = await (
                    await c.execute(
                        "select id,output,policy from rag.runs where id=%s and status='complete'",
                        (record["id"],),
                    )
                ).fetchone()
            if (
                not parent
                or parent["output"] != record["output"]
                or parent["policy"]["mode"] != "free"
                or parent["policy"].get("pin") not in ("", None, args.pin)
            ):
                raise ValueError("Parent mismatch " + path.name)
            for enabled in (False, True):
                key = f"paired-{args.tag}-{parent['id']}-{int(enabled)}"
                dest = REVIEW / (key + ".json")
                if dest.exists():
                    existing = json.loads(dest.read_bytes())
                    if (
                        existing["model"],
                        existing["parent"],
                        existing["enabled"],
                        existing["case"],
                    ) != (args.pin, record["id"], enabled, path.stem):
                        raise ValueError(
                            "Saved comparison differs. Use a new evaluation tag."
                        )
                    continue
                run, roles = await run_pair(pool, graph, parent, key, args.pin, enabled)
                if set(roles) != set(worker.TASKS):
                    raise RuntimeError("Incomplete worker output")
                valid = sum(audit(r, v, enabled) for r, v in roles.items())
                row = {
                    "case": path.stem,
                    "run": run,
                    "parent": record["id"],
                    "enabled": enabled,
                    "model": args.pin,
                    "roles": roles,
                }
                dest.write_text(json.dumps(row), encoding="utf8")
                print(path.stem, enabled, valid, run, flush=True)
                outage = all(
                    r["error"] in ("RuntimeError", "TimeoutError")
                    for r in roles.values()
                )
                failures = failures + 1 if outage else 0
                if failures >= 2:
                    raise RuntimeError(
                        "Provider unavailable for two groups. Recheck quota."
                    )
                await asyncio.sleep(args.pause)


def export(tag):
    with (REVIEW / (tag + "-rubric.csv")).open(
        "w", newline="", encoding="utf-8-sig"
    ) as f:
        w = csv.writer(f)
        w.writerow(
            [
                "case",
                "run",
                "role",
                "status",
                "recommendation",
                "relevance",
                "support",
                "math",
                "constraints",
                "uncertainty",
                "notes",
            ]
        )
        for path in sorted(REVIEW.glob("paired-" + tag + "-*.json")):
            item = json.loads(path.read_bytes())
            for role, result in item["roles"].items():
                recommendation = (result["decision"] or {}).get("recommendation", "")
                w.writerow(
                    [
                        item["case"],
                        item["run"],
                        role,
                        result["status"],
                        "'" + recommendation,
                    ]
                    + [""] * 6
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("inputs", nargs="+", type=Path)
    parser.add_argument("--tag", required=True)

    parser.add_argument("--pin", required=True)
    parser.add_argument("--pause", type=int, default=5)
    args = parser.parse_args()
    if not args.tag.isascii() or not args.tag.isalnum():
        parser.error("Use an alphanumeric evaluation tag")
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    try:
        asyncio.run(evaluate(args))
    finally:
        export(args.tag)
