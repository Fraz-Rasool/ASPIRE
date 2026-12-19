"""Deterministic calculations. Currency, volume basis and time basis must agree."""

import csv
from decimal import ROUND_CEILING, Decimal, InvalidOperation

from .library import ROOT

DOMAINS = {
    "food and beverages": "Food",
    "cosmetics": "Cosmetics",
    "technology": "Technology",
}


def lookup(domain, geography, metric, period=None, *, path=ROOT / "benchmarks.csv"):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        matches = []
        for i, r in enumerate(csv.DictReader(stream), 2):
            if (r["Domain"], r["Geography"], r["Metric"]) != (
                domain,
                geography,
                metric,
            ):
                continue
            if period and r["Period"] != period:
                continue
            if not Decimal(r["Value"]).is_finite():
                raise ValueError("Nonfinite value")
            matches.append(dict(r, id=f"benchmark-{i}"))
        return matches


def benchmarks(packet, cutoff):
    domain = DOMAINS.get(packet.domain.lower())
    if not domain or packet.geography not in ("", "Pakistan"):
        return []
    # Never introduce a current benchmark into a frozen evaluation.
    if not cutoff:
        return []
    places = (
        ["Pakistan", "Emerging markets", "Global"] if packet.geography else ["Global"]
    )
    values = []
    for place in places:
        for name in ["Gross margin", "Net margin"]:
            rows = lookup(domain, place, name)
            candidates = [
                r
                for r in rows
                if r["Unit"] == "%"
                and r["Status"] in ("Historical", "Comparator")
                and (r["Period"] + "-12-31" if len(r["Period"]) == 4 else r["Period"])
                <= cutoff[:10]
            ]
            if candidates:
                values.append(max(candidates, key=lambda r: r["Period"]))
    return values


def calculate(packet):
    data = {}
    for r in packet.scenario.assumptions:
        if r.custom:
            continue
        if r.label in data:
            packet.missing.append("Resolve duplicate " + r.label)
            return
        data[r.label] = r

    def number(row):
        value = Decimal(str(row.value))
        if (
            not value.is_finite()
            or value < 0
            or value > Decimal("1e15")
            or value.as_tuple().exponent < -8
        ):
            raise ValueError()
        return value

    def add(name, formula, value, unit, *rows):
        packet.calculations.append(
            {
                "id": "calc-" + name,
                "formula": formula,
                "value": str(value),
                "unit": unit,
                "input_ids": [r.id for r in rows],
                "basis": "Scenario assumptions",
            }
        )

    p = data.get("Selling Price")
    c = data.get("Cost per Unit")
    f = data.get("Monthly Operating Costs")
    if (
        not p
        and not c
        and not any(k in data for k in ("Expected Sales Volume", "Expected Revenue"))
    ):
        return
    if not p or not c:
        packet.missing.extend(
            label for label in ("Selling Price", "Cost per Unit") if label not in data
        )
        return
    if (
        not p.unit
        or not p.currency
        or (p.currency, p.unit, p.period) != (c.currency, c.unit, c.period)
    ):
        packet.missing.append("Match price and variable cost currency, unit and period")
        return
    price = number(p)
    margin = price - number(c)
    add(
        "contribution",
        "Selling price minus cost per unit",
        margin,
        p.currency + " per " + p.unit,
        p,
        c,
    )
    if price:
        add(
            "margin",
            "100 x contribution / price",
            (100 * margin / price).quantize(Decimal(".0001")),
            "%",
            p,
            c,
        )
    packet.limitations.append(
        "Conditional on cost per unit being variable and monthly overhead excluding those costs."
    )
    if margin <= 0:
        packet.missing.append("No positive contribution to cover fixed costs")
        return
    if (
        not f
        or f.currency != p.currency
        or (f.period or "monthly").lower() not in ("monthly", "month", "per month")
        or p.period not in (None, "month", "monthly", "per month")
    ):
        packet.missing.append("Monthly fixed costs in " + p.currency)
        return
    fixed = number(f)
    add(
        "break_even",
        "ceil(monthly fixed cost / contribution)",
        (fixed / margin).to_integral_value(rounding=ROUND_CEILING),
        p.unit + " per month",
        p,
        c,
        f,
    )
    sales = data.get("Expected Sales Volume")
    if (
        sales
        and sales.unit == p.unit
        and (sales.period or "").lower() in ("monthly", "month", "per month")
    ):
        add(
            "operating_result",
            "Volume x contribution minus fixed costs",
            number(sales) * margin - fixed,
            p.currency + " per month",
            sales,
            p,
            c,
            f,
        )
    elif sales:
        packet.missing.append("Monthly volume in " + p.unit)


def prepare(packet, output):
    try:
        calculate(packet)
    except (ArithmeticError, ValueError):
        packet.missing.append("Check numeric inputs and precision")
    try:
        packet.benchmarks = benchmarks(
            packet, output.get("cutoff") if output.get("data_mode") == "live" else None
        )
    except (OSError, ValueError, KeyError, InvalidOperation, csv.Error):
        packet.limitations.append("Comparable benchmark table unavailable")


TASK = """Own cash exposure, affordability and downside risk.
1. Choose the correct financial question. For internal adoption compare implementation and recurring costs with time saved. For a safety issue compare remediation costs and exposure. Use unit economics only for sales and production decisions.
2. Use C for calculated results, cite the corresponding keys and preserve currency, denominator and period. When available, interpret contribution and break-even, including whether verified demand or capacity can cover fixed costs. Never reconstruct unsupported arithmetic or assume margin equals cash flow.
3. Test one adverse driver such as slower payment, weaker demand or higher costs. Describe its direction and the input required for a numeric stress test. Treat the stated investment cap as a limit. Require a cost estimate before asserting feasibility.
4. Distinguish external benchmark geographies, sector proxies and periods from the owner's results. Name the most important missing quote or cash input and a specific stop or proceed condition. Avoid requesting selling prices for an internal cost-saving decision."""
