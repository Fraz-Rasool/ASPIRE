"""Numeric agreement uses comparable claims. Never turn vote share into a KPI."""

from collections import defaultdict

from Aspire_Common.quantities import Quantity

PRIORITY = {
    "assumption": 0,
    "observation": 1,
    "calculation": 2,
    "benchmark": 3,
    "quote": 4,
    "constraint": 5,
}


def reconcile(by_role, participants):
    buckets = defaultdict(list)
    for role, items in sorted(by_role.items()):
        if role not in participants:
            continue
        for raw in items:
            q = Quantity.model_validate(raw)
            if q.role != role:
                continue
            # Limits stay separate from estimates. A quote is never an owner's price.
            group = (
                q.kind if q.kind in {"quote", "benchmark", "constraint"} else "driver"
            )
            buckets[
                (q.metric, q.unit, q.currency, q.period, q.geography, q.subject, group)
            ].append(q)
    groups = []
    for key, items in sorted(buckets.items(), key=lambda kv: str(kv[0])):
        unique = {}
        for q in items:
            record = unique.setdefault(
                (q.kind, q.source, tuple(q.refs), q.value, q.date),
                dict(quantity=q.model_dump(), roles=[]),
            )
            if q.role not in record["roles"]:
                record["roles"].append(q.role)
        ranked = sorted(
            unique.values(),
            key=lambda x: (PRIORITY[x["quantity"]["kind"]], x["quantity"]["id"]),
        )
        high = ranked[0]["quantity"]
        eligible = [
            r["quantity"] for r in ranked if r["quantity"]["kind"] == high["kind"]
        ]
        newest = max(x["date"] for x in eligible)
        top = [x for x in eligible if x["date"] == newest]
        disagreement = len({x["value"] for x in top}) > 1
        review = key[-1] != "driver" or not high["period"]
        groups.append(
            dict(
                metric=key[0],
                status="conflict"
                if disagreement
                else "review"
                if review
                else "selected",
                selected=None if disagreement or review else top[0],
                candidates=ranked,
                dissent=len({r["quantity"]["value"] for r in ranked}) > 1,
            )
        )
    # Do not silently translate excess demand to fulfilled sales.
    limits = []
    for a in groups:
        need = a["selected"]
        if not need or need["metric"] not in {"demand", "volume"}:
            continue
        for b in groups:
            cap = b["selected"]
            if not cap or cap["metric"] != "capacity":
                continue
            if not all(
                need[k] == cap[k] for k in ("subject", "unit", "period", "geography")
            ):
                continue
            limits.append(
                dict(
                    requested=need["id"],
                    capacity=cap["id"],
                    feasible=min(need["value"], cap["value"]),
                    shortfall=max(0, need["value"] - cap["value"]),
                )
            )
    return dict(
        groups=groups,
        capacity_checks=limits,
        review_required=any(g["status"] == "conflict" or g["dissent"] for g in groups)
        or any(r["shortfall"] for r in limits),
    )
