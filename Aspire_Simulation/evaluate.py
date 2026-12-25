"""Evaluate exact saved links and, optionally, separate local what-if inputs."""

import argparse
import asyncio
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from Aspire_Global_RAG.config import DB

from .adapter import load_context, prepare
from .contracts import Request
from .panel import ROOT, freeze, verify_links
from .service import run, submit
from .store import read


async def evaluate(options, folder, save):
    rows, digest = freeze(ROOT.parent / "debate" / "evaluation" / "manifest.json")
    if set(options) - {r["case"] for r in rows}:
        raise ValueError("Unknown case in supplementary inputs")
    folder.mkdir(parents=True, exist_ok=False)
    details = []
    summary = []
    async with await psycopg.AsyncConnection.connect(
        DB, autocommit=True, row_factory=dict_row
    ) as conn:
        for row in rows:
            name = row["case"]
            context = await load_context(conn, row["debate"])
            verify_links(row, context)
            entry = {
                "case": name,
                "title": context.scenario["title"],
                "debate": row["debate"],
                "warnings": " | ".join(context.warnings),
                "market_candidates": sum(
                    q.kind in ("quote", "observation") for q in context.candidates
                ),
                "sector_comparators": len(context.benchmarks),
                "matched_checks": len(context.checks),
            }
            for label, params in [("original", {}), ("supplement", options.get(name))]:
                if params is None:
                    continue
                req = Request(debate_run_id=row["debate"], **params)
                prepared = prepare(req, context)
                local = run(prepared)
                if save:
                    key = f"m9-{folder.name}-{name}-{label}"
                    result = await submit(conn, req, key)
                    if (
                        await read(conn, result.simulation_run_id) != result
                        or result.outcome != local.outcome
                    ):
                        raise RuntimeError("Saved result differs for " + name)
                else:
                    result = local
                if result.outcome and run(prepared).outcome != result.outcome:
                    raise RuntimeError("Unstable replay for " + name)
                details.append(
                    dict(
                        case=name,
                        pass_name=label,
                        result=result.model_dump(mode="json"),
                    )
                )
                entry[label] = (
                    (
                        "illustrative"
                        if prepared.illustrative
                        else "conditional"
                        if prepared.conditional
                        else "supplied"
                    )
                    if result.outcome
                    else result.status
                )
                entry[label + "_reasons"] = " | ".join(prepared.missing)
                entry[label + "_run"] = str(result.simulation_run_id) if save else ""
                if save:
                    entry[label + "_link"] = (
                        "http://127.0.0.1:8001/simulation?run="
                        + str(result.simulation_run_id)
                    )
                if label == "supplement":
                    entry.update(
                        model=req.model, option=req.option, currency=req.currency
                    )
                    if result.outcome:
                        entry["supplement_median"] = result.outcome.overall.median
                        entry["supplement_unit"] = result.outcome.unit
                        entry["supplement_sources"] = json.dumps(
                            prepared.sources, sort_keys=True
                        )
                        for case in result.outcome.cases:
                            entry["supplement_" + case.name] = case.probability
            summary.append(entry)
    counts = {
        key: dict(Counter(r.get(key, "omitted") for r in summary))
        for key in ("original", "supplement")
    }
    (folder / "results.json").write_text(
        json.dumps(
            dict(manifest_sha256=digest, counts=counts, saved=save, results=details),
            indent=2,
            allow_nan=False,
        ),
        encoding="utf-8",
    )
    with (folder / "comparison.csv").open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(dict.fromkeys(k for row in summary for k in row))
        )
        writer.writeheader()
        for row in summary:
            writer.writerow(
                {
                    k: (
                        "'" + v
                        if isinstance(v, str)
                        and v.lstrip().startswith(("=", "+", "-", "@"))
                        else v
                    )
                    for k, v in row.items()
                }
            )
    print(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--options", type=Path)
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--name", required=True)
    args = parser.parse_args()
    if (
        not args.name.isascii()
        or not args.name.replace("-", "").isalnum()
        or len(args.name) > 60
    ):
        parser.error("Choose a short alphanumeric output name")
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(
        evaluate(
            json.loads(args.options.read_text(encoding="utf-8-sig"))
            if args.options
            else {},
            ROOT / args.name,
            args.save,
        )
    )
