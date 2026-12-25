"""Bounded vectorized trials with separate random streams for inputs and shocks."""

import numpy as np

from .contracts import Outcome
from .models import NOTES, PERCENT, calculate
from .outcomes import partition, projection, sensitivity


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


def apply_risks(request, base, rng, denominator=None):
    result = base.copy()
    effects = []
    for risk in sorted(request.risks, key=lambda r: r.id):
        hits = 0
        if not risk.already_included:
            mask = rng.random(request.trials) < risk.likelihood
            result[mask] -= (
                risk.loss
                if denominator is None
                else 100 * risk.loss / denominator[mask]
            )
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
            or (
                row.get("period") not in ("month", "monthly", "per month")
                and not (
                    row["label"] == "Maximum Investment Budget"
                    and row.get("period") is None
                )
            )
        ):
            continue
        unit = row.get("unit")
        currency = row.get("currency")
        label = row["label"]
        if (
            label == "Maximum Acceptable Loss"
            and req.model not in PERCENT
            and currency == req.currency
            and unit in ("money", currency)
        ):
            violated = kpi < -limit
        elif (
            label == "Marketing Budget Limit"
            and req.model == "marketing_roi"
            and currency == req.currency
            and unit in ("money", currency)
        ):
            violated = draws["ad_spend"] > limit
        elif (
            label == "Maximum Investment Budget"
            and req.model == "investment_return"
            and currency == req.currency
            and unit in (None, "money", currency)
        ):
            violated = draws["investment"] > limit
        elif (
            req.model in {"sales_profit", "market_entry", "pricing_change"}
            and label == "Production Capacity Limit"
            and unit == (req.sales_unit or "units")
            and currency is None
        ):
            actual = (
                np.minimum(draws["capacity"], draws["demand"])
                if req.model == "market_entry"
                else draws["volume"]
            )
            violated = actual > limit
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


def simulate(prepared):
    req = prepared.request
    draws, rng = sample(prepared)
    denominator = draws.get("ad_spend", draws.get("investment"))
    kpi, effects = apply_risks(req, calculate(req.model, draws), rng, denominator)
    # Remove floating point dust at boundaries for supported monthly currencies.
    kpi = np.round(kpi, 8)
    return Outcome(
        kpi=req.model,
        unit="%" if req.model in PERCENT else "money",
        trials=req.trials,
        overall=projection(kpi),
        cases=partition(kpi, (prepared.resolved_target or req.target).mode),
        risk_effects=effects,
        constraints=check_constraints(prepared, draws, kpi),
        sensitivity=sensitivity(prepared),
        assumptions=[
            NOTES[req.model],
            "Independent triangular draws. Single values stay fixed.",
            "Independent risk losses in the same month. No unlisted shocks.",
            "Sensitivity varies one input at a time before risk losses.",
            "KPI rounded to eight decimal places before grouping. Constraints flag trials without changing them.",
        ],
    )
