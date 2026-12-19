"""Paired M7 review using immutable M6 parents. No new retrieval or agent runs."""

import argparse
import csv
import json
import math
import re
from collections import Counter
from pathlib import Path
from statistics import mean
from uuid import UUID

import httpx

from .consensus import score

BASE = "http://127.0.0.1:8001"


def load(path):
    cases = json.loads(path.read_text(encoding="utf-8-sig"))
    if not cases or len({c["case"] for c in cases}) != len(cases):
        raise ValueError("Supply uniquely named cases")
    for c in cases:
        if (
            not re.fullmatch(r"[A-Za-z0-9_-]+", c["case"])
            or c["group"] not in ("pilot", "holdout")
            or not c["pin"]
        ):
            raise ValueError("Invalid case, group or missing model pin")
        for field in ("rag", "agent", "debate", "candidate"):
            if field in c:
                UUID(c[field])
    return cases


def submit(client, directory, cases, batch):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,48}", batch):
        raise ValueError("Invalid batch name")
    catalog = client.get("/api/global-rag/catalog").raise_for_status().json()
    if catalog["debate_mode"] != "free":
        raise ValueError("Replay only supports free mode")
    for c in cases:
        parent = client.get("/api/agents/runs/" + c["agent"]).raise_for_status().json()
        if parent["rag_run_id"] != c["rag"] or parent["policy"].get("pin") != c["pin"]:
            raise ValueError("Mismatched parent or model for " + c["case"])
    for c in cases:
        response = client.post(
            "/api/debate/runs",
            json={"agent_run_id": c["agent"]},
            headers={"Idempotency-Key": batch + "-" + c["agent"]},
        )
        c["debate"] = response.raise_for_status().json()["debate_run_id"]
        (directory / "manifest.json").write_text(
            json.dumps(cases, indent=2), encoding="utf-8"
        )


def review(c, row):
    policy = row["policy"]
    if (
        row["agent_run_id"],
        row["rag_run_id"],
        row["id"],
        policy["pin"],
        policy["mode"],
    ) != (c["agent"], c["rag"], c["debate"], c["pin"], "free"):
        raise ValueError("Wrong parent, run or policy for " + c["case"])
    initial = row["initial"]
    weights = policy["weights"]
    baseline = (
        score(initial, weights)
        if len(initial) >= 2
        else {"stance": "", "agreement": ""}
    )
    result = row["output"]
    events = row["events"]
    revisions = [e for e in events if e["stage"] != "check"]
    checks = [e for e in events if e["stage"] == "check"]
    errors = []
    if any(
        u["model"] != c["pin"]
        or u["resource"] != "free"
        or float(u["actual"] or 0) != 0
        for u in row["usage"]
    ):
        errors.append("routing")
    if result:
        positions = result["positions"]
        final = score(positions, weights)
        n = result["rounds"]
        if (
            set(initial) != set(positions)
            or n > policy["max_rounds"]
            or len(revisions) != len(initial) * n
            or len(checks) != n + 1
        ):
            errors.append("timeline")
        if any(
            not math.isclose(final[k], result[k], abs_tol=1e-10)
            for k in ("stance", "agreement")
        ):
            errors.append("scores")
        if (
            final["scores"] != result["scores"]
            or final["effective_weights"] != result["effective_weights"]
        ):
            errors.append("weights")
        for check in checks:
            count = check["round"]
            previous = (
                {e["stage"]: e["payload"] for e in revisions if e["round"] == count}
                if count
                else initial
            )
            if any(
                conflict["left"] not in previous
                or conflict["right"] not in previous
                or set(conflict["refs"])
                - set(
                    previous[conflict["left"]]["refs"]
                    + previous[conflict["right"]]["refs"]
                )
                for conflict in check["payload"]["conflicts"].values()
            ):
                errors.append("conflict references")
        if result["confidence_cap"] > min(p["cap"] for p in initial.values()):
            errors.append("confidence")
        if result["stop_reason"] == "consensus" and (
            result["conflicts"] or result["detection_error"] or result["carried"]
        ):
            errors.append("unverified stop")
        for role, p in [(e["stage"], e["payload"]) for e in revisions] + list(
            positions.items()
        ):
            if set(p["refs"]) - set(initial[role]["refs"]):
                errors.append("citation")
    return {
        "case": c["case"],
        "group": c["group"],
        "status": row["status"],
        "roles": len(initial),
        "version": policy["prompt"],
        "final_retained": len(result["carried"]) if result else "",
        "failed_calls": sum(u["status"] == "failed" for u in row["usage"]),
        "legacy_roles": sum(p["source"] == "legacy" for p in initial.values()),
        "initial_stance": baseline["stance"],
        "initial_agreement": baseline["agreement"],
        "initial_conflicts": len(checks[0]["payload"]["conflicts"]) if checks else "",
        "rounds": row["round"],
        "stop": result["stop_reason"] if result else "",
        "final_stance": result["stance"] if result else "",
        "final_agreement": result["agreement"] if result else "",
        "final_conflicts": len(result["conflicts"]) if result else "",
        "check_failures": sum(bool(e["payload"]["detection_error"]) for e in checks),
        "carried": sum(e["payload"]["source"] == "carried" for e in revisions),
        "replies": sum(e["payload"]["source"] != "unchanged" for e in revisions),
        "skipped": sum(e["payload"]["source"] == "unchanged" for e in revisions),
        "calls": len(row["usage"]),
        "limited": result["limited_evidence"] if result else "",
        "errors": ",".join(sorted(set(errors))),
        "model": c["pin"],
        "link": f"{BASE}/?analysis={c['agent']}&debate={c['debate']}#{c['rag']}",
    }


def table(file, rows):
    with file.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def report(directory, rows):
    table(directory / "comparison.csv", rows)
    rubric = directory / "review.csv"
    if not rubric.exists():
        table(
            rubric,
            [
                {
                    "case": r["case"],
                    "link": r["link"],
                    "baseline_quality": "",
                    "final_quality": "",
                    "faithful_citations": "",
                    "constraint_handling": "",
                    "unresolved_objection": "",
                    "notes": "",
                }
                for r in rows
            ],
        )
    done = [r for r in rows if r["status"] == "complete"]
    lines = [
        "# M7 paired run review",
        "",
        f"Run states {dict(Counter(r['status'] for r in rows))}",
        "",
        "Each baseline uses the same saved positions, before any rebuttal. Agreement measures dispersion of stance scores. A higher value alone does not establish a better decision.",
        "",
        "Debate versions · " + str(dict(Counter(r["version"] for r in rows))),
        "Models used for replay · " + ", ".join(sorted({r["model"] for r in rows})),
        "",
    ]
    for name in ("all", "pilot", "holdout"):
        subset = [r for r in done if name == "all" or r["group"] == name]
        if not subset:
            continue

        verified = [
            r
            for r in subset
            if not r["check_failures"] and not r["errors"] and not r["final_retained"]
        ]

        def average(key, group=subset):
            return mean(r[key] for r in group)

        lines.extend(
            [
                f"## {name.title()} ({len(subset)} complete)",
                "",
                f"- {len(verified)} had successful checks, no integrity flags and no retained final replies.",
                f"- Mean agreement across all saved results, including degraded runs, was {average('initial_agreement'):.1%} before and {average('final_agreement'):.1%} after.",
                f"- {sum(r['roles'] == 4 for r in subset)} with four roles. {sum(r['legacy_roles'] > 0 for r in subset)} used legacy stance mapping.",
                f"- Stop reasons {dict(Counter(r['stop'] for r in subset))}.",
                f"- {sum(r['carried'] for r in subset)} carried responses out of {sum(r['replies'] for r in subset)} role turns. {sum(r['check_failures'] for r in subset)} failed checks.",
                f"- {sum(r['failed_calls'] for r in subset)} unsuccessful provider calls out of {sum(r['calls'] for r in subset)} attempts, including retries.",
                f"- {sum(bool(r['errors']) for r in subset)} runs with integrity errors.",
                "",
            ]
        )
    lines.extend(
        [
            "## Inspect the cases",
            "",
            "| Case | Roles | Rounds | Agreement before → after | Remaining conflicts | Outcome |",
            "|---|---:|---:|---|---:|---|",
        ]
    )
    for r in rows:
        before = (
            f"{r['initial_agreement']:.1%}" if r["initial_agreement"] != "" else "…"
        )
        after = f"{r['final_agreement']:.1%}" if r["status"] == "complete" else "…"
        outcome = r["errors"] or r["stop"] or r["status"]
        lines.append(
            f"| [{r['case']}]({r['link']}) | {r['roles']} | {r['rounds']} | {before} → {after} | {r['final_conflicts']} | {outcome} |"
        )
    (directory / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:15]))
    if any(r["errors"] or r["status"] == "failed" for r in rows):
        raise SystemExit("Inspect errors in comparison.csv")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("submit", "report"))
    parser.add_argument(
        "--directory", type=Path, default=Path("_dev/debate/evaluation")
    )
    parser.add_argument("--batch", default="m7-replay-v3")
    args = parser.parse_args()
    d = args.directory
    with httpx.Client(base_url=BASE, trust_env=False, timeout=60) as client:
        if args.action == "submit":
            submit(client, d, load(d / "inputs.json"), args.batch)
        else:
            rows = [
                review(
                    c,
                    client.get("/api/debate/runs/" + c["debate"])
                    .raise_for_status()
                    .json(),
                )
                for c in load(d / "manifest.json")
            ]
            report(d, rows)


if __name__ == "__main__":
    main()
