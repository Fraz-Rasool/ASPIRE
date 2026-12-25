"""Resolve only traceable quantities. Never parse a recommendation as a number."""

import re
from datetime import date
from decimal import ROUND_CEILING, Decimal
from math import isfinite

from Aspire_Agents.quantitative import derived, scenario_quantities
from Aspire_Global_RAG.scenario import ROLES

from .contracts import Value

DOMAINS = {
    "Cosmetics": "Cosmetics",
    "Food and Beverages": "Food",
    "Technology": "Technology",
}


def enrich(context, scenario, packet, domain):
    # Rebuild for pre-quantity debates as well. Only participating roles can
    # contribute calculations. Scenario rows are available independently of votes.
    items = {q.id: q for q in context.candidates}
    consensus = context.debate.get("numeric_consensus")
    for role in ROLES:
        rows = scenario_quantities(scenario, role, context.geography)
        for q in rows:
            items.setdefault(q.id, q)
        if role not in context.debate["positions"]:
            continue
        for q in derived(rows):
            if consensus is None or any(
                g.get("selected") == q.model_dump() for g in consensus["groups"]
            ):
                items[q.id] = q
    context.candidates = list(items.values())
    for q in context.candidates:
        if q.kind != "quote":
            continue
        # Accept only an explicit same-package wholesale and retail pair.
        m = re.search(
            r"(?i)(?:Rs\.?|PKR)\s*(\d{1,3}(?:,\d{3})+|\d+) per (\d+\s*(?:kg|g|ml|litre) (bag|pack)) in the wholesale market, while the same \3 is being sold at (?:Rs\.?|PKR)\s*(\d{1,3}(?:,\d{3})+|\d+) at retail",
            q.note,
        )
        if m and float(m[4].replace(",", "")) == q.value:
            wholesale = float(m[1].replace(",", ""))
            if not 0 < wholesale <= 1e12:
                continue
            context.checks.append(
                dict(
                    metric="quoted_spread",
                    basis=m[2],
                    currency=q.currency,
                    wholesale=wholesale,
                    retail=q.value,
                    value=q.value - wholesale,
                    ref=q.id,
                    note="Reported retail minus wholesale. Excludes operating costs.",
                )
            )
    for b in packet.get("benchmarks", []):
        if (
            b.get("Metric") != "Gross margin"
            or b.get("Unit") != "%"
            or b.get("Domain") != DOMAINS.get(domain)
            or b.get("Status") not in {"Historical", "Comparator"}
            or not all(
                b.get(k)
                for k in ("id", "Sector", "Source", "Period", "Geography", "Locator")
            )
        ):
            continue
        period = str(b["Period"])
        end = period + "-12-31" if len(period) == 4 else period
        try:
            date.fromisoformat(end)
        except ValueError:
            continue
        if not context.cutoff or end > context.cutoff[:10]:
            continue
        try:
            margin = float(b["Value"])
        except (KeyError, TypeError, ValueError):
            continue
        if isfinite(margin) and 0 <= margin <= 100:
            context.benchmarks.append(b)
    return context


def fixed(n, unit, currency, source):
    return Value(mode=n, unit=unit, currency=currency, period="month", source=source)


def resolve_inputs(request, context, spec, missing):
    drivers = {}
    origins = {}
    notes = []
    rows = context.candidates

    def saved(key, unit, cur):
        matching = [q for q in rows if q.metric == key and q.kind == "assumption"]
        if len(matching) != 1:
            return None
        q = matching[0]
        if q.unit != unit or q.currency != cur:
            return None
        if unit in {"units", "money/unit"} and q.subject != (request.sales_unit or ""):
            return None
        if q.period != "month":
            if not (
                q.period == ""
                and unit == "money/unit"
                and q.subject
                and request.sales_unit == q.subject
            ):
                return None
            notes.append(
                "Undated per-unit scenario quote held constant for one month: " + key
            )
        return fixed(q.value, unit, cur, "M4:" + q.refs[0])

    target = request.target
    target_key = {
        "adoption_savings": "savings_target",
        "prevention_savings": "savings_target",
        "pricing_change": "increment_target",
        "inventory": "cash_target",
        "marketing_roi": "roi_target",
        "investment_return": "return_target",
    }.get(request.model, "target")
    pct = target_key in {"roi_target", "return_target"}
    if not target:
        target = saved(
            target_key, "%" if pct else "money", None if pct else request.currency
        )
    if target:
        origins["target"] = "override" if request.target else target.source
    for key in sorted(request.input_refs.keys() - spec.keys()):
        missing.append("Unused source reference: " + key)
    for key, (_, unit) in spec.items():
        cur = request.currency if unit.startswith("money") else None
        ref = request.input_refs.get(key)
        v = request.overrides.get(key) or saved(key, unit, cur)
        origin = "override" if key in request.overrides else v.source if v else ""
        if ref:
            pair = next(
                (
                    r
                    for r in context.checks
                    if r.get("ref") == ref and r.get("metric") == "quoted_spread"
                ),
                None,
            )
            if pair and pair["basis"] != request.sales_unit:
                missing.append(
                    "Use the exact package unit from the paired quote: " + pair["basis"]
                )
                continue
            if (
                pair
                and key == "unit_cost"
                and request.input_refs.get("price") == ref
                and origins.get("price") == "M4:" + ref
                and not v
                and not request.benchmark_id
                and not any(q.metric == key and q.kind == "assumption" for q in rows)
            ):
                origins[key] = "M4:wholesale:" + ref
                drivers[key] = fixed(pair["wholesale"], unit, cur, origins[key])
                notes.append(
                    "Selected wholesale price as variable cost. Confirm delivery, handling and other costs."
                )
                continue
            matches = [
                q
                for q in rows
                if q.id == ref
                and q.metric == key
                and q.currency == cur
                and q.geography == context.geography
                and q.geography
            ]
            if (
                v
                or len(matches) != 1
                or any(q.metric == key and q.kind == "assumption" for q in rows)
            ):
                missing.append(
                    "Ambiguous, out-of-scope or conflicting reference: " + key
                )
                continue
            q = matches[0]
            if q.kind == "quote" and key == "price" and request.sales_unit:
                notes.append(
                    "Selected market price proxy. Confirm product, unit and date: "
                    + q.id
                )
            elif q.kind != "observation" or q.period != "month" or q.unit != unit:
                missing.append("Check source unit and period for " + key)
                continue
            origin = "M4:" + q.id
            v = fixed(q.value, unit, cur, origin)
            notes.append("Market input selected for " + key + " as of " + q.date)
        if not v:
            # Neither a budget nor an unrelated historical observation is a cost.
            calc = [
                q
                for q in rows
                if q.kind == "calculation"
                and q.metric == key
                and q.period == "month"
                and q.unit == unit
                and q.currency == cur
            ]
            if len(calc) == 1 and not any(
                q.metric == key and q.kind == "assumption" for q in rows
            ):
                origin = "M6:" + calc[0].id
                v = fixed(calc[0].value, unit, cur, origin)
        if v and v.unit == unit and v.currency == cur:
            drivers[key] = v
            origins[key] = origin
    if request.benchmark_id:
        b = [
            b
            for b in context.benchmarks
            if b["id"] == request.benchmark_id and b["Geography"] == context.geography
        ]
        price = drivers.get("price")
        if (
            "unit_cost" not in spec
            or "unit_cost" in drivers
            or not price
            or price.low is not None
            or len(b) != 1
            or "unit_cost" in request.overrides
            or any(q.metric == "unit_cost" and q.kind == "assumption" for q in rows)
        ):
            missing.append(
                "Check benchmark scope. Use only for missing unit cost and fixed selling price."
            )
        else:
            cost = price.mode * (1 - float(b[0]["Value"]) / 100)
            origins["unit_cost"] = "benchmark:" + request.benchmark_id
            drivers["unit_cost"] = fixed(
                cost, "money/unit", request.currency, origins["unit_cost"]
            )
            notes.append(
                "Gross-margin proxy from "
                + b[0]["Sector"]
                + " "
                + str(b[0]["Period"])
                + ". Price x (1 - gross margin / 100). Check overhead overlap."
            )
    return drivers, target, origins, notes


def diagnostics(model, drivers, request):
    if (
        model != "sales_profit"
        or not {"price", "unit_cost", "fixed_cost"} <= drivers.keys()
    ):
        return []
    price, cost, fixed_cost = (
        Decimal(str(drivers[k].mode)) for k in ("price", "unit_cost", "fixed_cost")
    )
    margin = price - cost
    if margin <= 0:
        return [
            dict(
                metric="break_even",
                value=None,
                note="No positive contribution at the supplied modes.",
            )
        ]
    return [
        dict(
            metric="break_even",
            value=int((fixed_cost / margin).to_integral_value(rounding=ROUND_CEILING)),
            basis=request.sales_unit or "units",
            note="Monthly fixed cost / unit contribution, rounded up at mode before risk losses.",
        )
    ]
