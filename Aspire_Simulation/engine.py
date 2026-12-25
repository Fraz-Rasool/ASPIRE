"""Bounded vectorized trials with separate random streams for inputs and shocks."""

import numpy as np


def sample(prepared):
    if prepared.status != "ready":
        raise ValueError("Check missing inputs before sampling")
    req = prepared.request
    streams = np.random.SeedSequence(req.seed).spawn(2)
    rng = np.random.default_rng(streams[0])
    draws = {}
    for name, v in sorted(prepared.drivers.items()):
        if v.low == v.high:
            draws[name] = np.full(req.trials, v.mode)
        else:
            draws[name] = rng.triangular(v.low, v.mode, v.high, req.trials)
    return draws, np.random.default_rng(streams[1])


def apply_risks(request, base, rng):
    result = base.copy()
    effects = []
    for risk in sorted(request.risks, key=lambda r: r.id):
        hits = 0
        if not risk.already_included:
            mask = rng.random(request.trials) < risk.likelihood
            result[mask] -= risk.loss
            hits = int(mask.sum())
        effects.append(
            dict(
                id=risk.id,
                applied=not risk.already_included,
                hits=hits,
                mean_loss=hits * risk.loss / request.trials,
            )
        )
    return result, effects


def check_constraints(prepared, draws, kpi):
    req = prepared.request
    checks = []
    for row in prepared.context.scenario["constraints"]:
        check = dict(id=row["id"], label=row["label"], status="unverified")
        checks.append(check)
        limit = row["value"]
        if (
            row.get("custom")
            or type(limit) not in (float, int)
            or not 0 <= limit <= 1e12
            or row.get("period") not in ("month", "monthly")
        ):
            continue
        unit = row.get("unit")
        currency = row.get("currency")
        label = row["label"]
        if (
            label == "Maximum Acceptable Loss"
            and currency == req.currency
            and unit in ("money", currency)
        ):
            violated = kpi < -limit
        elif (
            req.model == "sales_profit"
            and label == "Production Capacity Limit"
            and unit == "units"
            and currency is None
        ):
            violated = draws["volume"] > limit
        elif (
            req.model == "sales_profit"
            and label == "Minimum Acceptable Profit Margin"
            and unit == "%"
            and currency is None
        ):
            revenue = draws["price"] * draws["volume"]
            if (revenue <= 0).any():
                continue
            violated = kpi < revenue * limit / 100
        else:
            continue
        count = int(violated.sum())
        check.update(
            status="violated" if count else "satisfied",
            violations=count,
            probability=count / req.trials,
        )
    return checks
