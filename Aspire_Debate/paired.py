"""Compare two saved M7 versions on identical M6 decisions."""

import argparse
import json
import secrets
import time
from datetime import datetime
from pathlib import Path

import httpx

from .evaluate import BASE, load, review, table


def fetch(client, uid):
    return client.get("/api/debate/runs/" + uid).raise_for_status().json()


def replay(client, directory, cases, batch, delay):
    if (
        client.get("/api/global-rag/catalog").raise_for_status().json()["debate_mode"]
        != "free"
    ):
        raise ValueError("Replay requires free mode")
    if (directory / "blind.json").exists():
        raise ValueError("Use a new directory for a new review")
    manifest = []
    for case in cases:
        old = fetch(client, case["debate"])
        review(case, old)
        if old["status"] != "complete" or old.get("recovered"):
            raise ValueError("Use completed baselines without recovery")
        response = client.post(
            "/api/debate/runs",
            headers={
                "Idempotency-Key": batch + "-" + case["debate"],
                "X-Evaluation-Model": case["pin"],
            },
            json={
                "agent_run_id": case["agent"],
                "retry_missing": False,
                "round_cap": old["policy"]["max_rounds"],
            },
        )
        uid = response.raise_for_status().json()["debate_run_id"]
        manifest.append({**case, "candidate": uid})
        (directory / "pairs.json").write_text(
            json.dumps(manifest, indent=2), encoding="utf-8"
        )
        if delay and len(manifest) < len(cases):
            while fetch(client, uid)["status"] in ("running", "queued"):
                time.sleep(4)
            time.sleep(delay)


def initial(row):
    # Earlier M7 snapshots omitted the original claim text.
    return {
        role: {k: v for k, v in p.items() if k != "claims"}
        for role, p in row["initial"].items()
    }


def measure(case, row):
    metrics = review({**case, "debate": row["id"]}, row)
    if row["status"] in ("queued", "running"):
        raise ValueError("Wait for both runs to finish")
    output = row["output"] or {}
    claims = list(output.get("claim_checks", {}).values())
    constraints = list(output.get("constraints", {}).values())
    return {
        "eligible": bool(output)
        and not any(
            (
                metrics["errors"],
                metrics["check_failures"],
                metrics["carried"],
                row.get("recovery"),
                output.get("detection_error"),
                output.get("carried"),
            )
        ),
        "outcome": metrics["stop"] or row["status"],
        "calls": metrics["calls"],
        "turns": metrics["replies"],
        "seconds": round(
            (
                datetime.fromisoformat(row["finished"])
                - datetime.fromisoformat(row["created"])
            ).total_seconds(),
            2,
        ),
        "checked_claims": len(claims) if "claim_checks" in output else "",
        "supported": sum(c["status"] == "supported" for c in claims) if claims else "",
        "unsupported": sum(c["status"] == "unsupported" for c in claims)
        if claims
        else "",
        "unverified_claims": sum(c["status"] == "unverified" for c in claims)
        if claims
        else "",
        "violations": constraints.count("violated"),
        "unverified_constraints": constraints.count("unverified"),
        "link": metrics["link"],
    }


def compare(case, old, new):
    if (
        old["id"] != case["debate"]
        or new["id"] != case["candidate"]
        or old["id"] == new["id"]
    ):
        raise ValueError("Incorrect pair")
    if (
        initial(old) != initial(new)
        or old["proposal"] != new["proposal"]
        or any(
            old["policy"][k] != new["policy"][k]
            for k in ("pin", "weights", "mode", "max_rounds", "evaluation")
        )
    ):
        raise ValueError("Mismatched inputs or policies")
    before, after = measure(case, old), measure(case, new)
    return {
        "case": case["case"],
        "group": case["group"],
        "matched": before["eligible"] and after["eligible"],
        **{"baseline_" + k: v for k, v in before.items()},
        **{"candidate_" + k: v for k, v in after.items()},
    }


def anonymize(row):
    out = row["output"]
    return {
        r: {
            k: p[k]
            for k in ("stance", "reason", "objection", "refs", "constraints", "gaps")
        }
        for r, p in out["positions"].items()
    }


def report(client, directory, cases):
    comparisons = []
    blind = []
    key = []
    for case in cases:
        old, new = (fetch(client, case[k]) for k in ("debate", "candidate"))
        comparison = compare(case, old, new)
        comparisons.append(comparison)
        if not comparison["matched"]:
            continue
        parent = (
            client.get("/api/agents/runs/" + case["agent"]).raise_for_status().json()
        )
        cited = {}
        for role, position in old["initial"].items():
            packet = parent["roles"][role]["packet"]
            cited[role] = [
                item
                for group in ("evidence", "observations", "calculations", "benchmarks")
                for item in packet[group]
                if item["id"] in position["refs"]
            ]
        order = [old, new]
        secrets.SystemRandom().shuffle(order)
        for label, row in zip(("A", "B"), order):
            blind.append(
                {
                    "case": case["case"],
                    "option": label,
                    "proposal": row["proposal"],
                    "recommendations": anonymize(row),
                    "scenario": parent["roles"][next(iter(old["initial"]))]["packet"][
                        "scenario"
                    ],
                    "sources": cited,
                }
            )
            key.append(
                {
                    "case": case["case"],
                    "option": label,
                    "version": "baseline" if row == old else "candidate",
                }
            )
    table(directory / "paired.csv", comparisons)
    if (directory / "blind.json").exists():
        expected = {(r["case"], r["option"]): r["recommendations"] for r in blind}
        existing = {
            (r["case"], r["option"]): r["recommendations"]
            for r in json.loads((directory / "blind.json").read_text(encoding="utf-8"))
        }
        if any(
            not any(k[0] == case and existing[k] == v for k in existing)
            for (case, _), v in expected.items()
        ) or len(existing) != len(expected):
            raise ValueError(
                "New sample needs a new directory to preserve human ratings"
            )
    if blind and not (directory / "blind.json").exists():
        table(directory / "answer-key.csv", key)
        table(
            directory / "ratings.csv",
            [
                {
                    **{k: r[k] for k in ("case", "option")},
                    "support_1_5": "",
                    "constraints_1_5": "",
                    "actionability_1_5": "",
                    "uncertainty_1_5": "",
                    "notes": "",
                }
                for r in blind
            ],
        )
        (directory / "blind.json").write_text(
            json.dumps(blind, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    print(f"{len(blind) // 2} eligible pairs of {len(comparisons)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("replay", "report"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--batch", default="paired-v3")
    parser.add_argument("--delay", type=int, default=0)
    args = parser.parse_args()
    with httpx.Client(base_url=BASE, timeout=60, trust_env=False) as client:
        if args.action == "replay":
            replay(
                client,
                args.directory,
                load(args.directory / "baseline.json"),
                args.batch,
                args.delay,
            )
        else:
            report(client, args.directory, load(args.directory / "pairs.json"))


if __name__ == "__main__":
    main()
