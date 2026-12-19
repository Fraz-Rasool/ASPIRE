"""Mechanical checks over paired saved decisions. Run separately from human grading."""

import csv
import json
import sys

from .evaluate import audit
from .holdouts import REVIEW
from .worker import TASKS


def compare(tag):
    if not tag.isascii() or not tag.isalnum():
        raise ValueError("Use an alphanumeric evaluation tag")
    groups = {}
    for path in REVIEW.glob(f"paired-{tag}-*.json"):
        row = json.loads(path.read_bytes())
        pair = groups.setdefault(row["case"], {})
        if row["enabled"] in pair:
            raise ValueError("Duplicate arm")
        pair[row["enabled"]] = row
    records = []
    for case, pair in sorted(groups.items()):
        if len(pair) != 2:
            raise ValueError("Missing arm for " + case)
        off, on = pair[False], pair[True]
        if off["parent"] != on["parent"] or on["model"] != off["model"]:
            raise ValueError("Unmatched inputs")
        for role in TASKS:
            a, b = off["roles"][role], on["roles"][role]
            first = audit(role, a, False)
            second = audit(role, b, True)
            x, y = a["packet"], b["packet"]
            for field in (
                "evidence",
                "scenario",
                "observations",
                "context",
                "benchmarks",
                "calculations",
                "cap",
                "needs",
                "domain",
                "geography",
                "focus_rows",
                "limited",
                "missing",
            ):
                if x[field] != y[field]:
                    raise ValueError("Unmatched " + field)

            def count(v):
                return (
                    len(
                        {
                            ref
                            for claim in v["decision"]["claims"]
                            for ref in claim["refs"]
                        }
                    )
                    if v["decision"]
                    else None
                )

            def url(r):
                return "http://127.0.0.1:8001/?analysis=" + r["run"] + "#" + r["parent"]

            records.append(
                {
                    "case": case,
                    "role": role,
                    "without": a["status"],
                    "with_methods": b["status"],
                    "matched": first and second,
                    "error_without": a.get("error"),
                    "error_with": b.get("error"),
                    "cap": x["cap"],
                    "limited": x["limited"],
                    "model": on["model"],
                    "refs_without": count(a),
                    "refs_with": count(b),
                    "retrieved": len(y["methods"]),
                    "methods_cited": len(b["decision"]["method_ids"])
                    if second
                    else None,
                    "without_url": url(off),
                    "with_url": url(on),
                }
            )
    if not records:
        raise ValueError("No complete pairs")
    with (REVIEW / (tag + "-comparison.csv")).open(
        "w", encoding="utf-8-sig", newline=""
    ) as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    for label, subset in [
        ("pilot", [r for r in records if not r["case"].startswith("holdout")]),
        ("holdout", [r for r in records if r["case"].startswith("holdout")]),
        ("all", records),
    ]:
        matched = [r for r in subset if r["matched"]]
        print(
            label,
            len(subset),
            "roles. Returned without / with:",
            sum(r["without"] != "failed" for r in subset),
            sum(r["with_methods"] != "failed" for r in subset),
            "matched",
            len(matched),
            "method citations in",
            sum(bool(r["methods_cited"]) for r in matched),
            "matched responses",
        )
    return records


if __name__ == "__main__":
    compare(sys.argv[1])
