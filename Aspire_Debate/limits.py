"""Compare explicit scenario values only when their bases match."""

from datetime import date
from decimal import Decimal

# Generic Budget and Timeline assumptions are ambiguous. Cost estimates
# and dates must be identified by the scenario owner.
RULES = {
    "Maximum Investment Budget": ("investment cost", "money"),
    "Marketing Budget Limit": ("marketing spend", "money"),
    "Maximum Operating Expenses": ("monthly operating costs", "monthly"),
    "Minimum Acceptable Profit Margin": ("expected profit margin", "percent"),
    "Launch Deadline": ("planned launch date", "date"),
    "Break-even Deadline": ("expected break-even date", "date"),
    "Production Capacity Limit": ("production capacity", "quantity"),
}


def unit(row, field):
    return str(row.get(field) or "").strip().casefold()


def comparable(row, kind):
    if kind == "date":
        return date.fromisoformat(str(row["value"]))
    value = Decimal(str(row["value"]))
    if not value.is_finite() or (kind != "percent" and value < 0):
        raise ValueError("Invalid amount")
    return value


def evaluate_limits(scenario):
    details = {}
    for limit in scenario["constraints"]:
        rule = RULES.get(limit["label"])
        if not rule or limit.get("custom"):
            continue
        label, kind = rule
        matches = [a for a in scenario["assumptions"] if unit(a, "label") == label]
        detail = {"status": "unverified", "required": label, "limit": limit}
        details[limit["id"]] = detail
        if len(matches) != 1:
            continue
        actual = matches[0]
        detail["assumption"] = actual
        if kind in ("money", "monthly") and not unit(limit, "currency"):
            continue
        if kind == "quantity" and not unit(limit, "unit"):
            continue
        if kind == "percent" and unit(limit, "unit") != "%":
            continue
        if any(unit(actual, k) != unit(limit, k) for k in ("currency", "unit")):
            continue
        if kind == "monthly":
            months = {"month", "monthly", "per month"}
            if unit(limit, "period") not in months or unit(
                actual, "period"
            ) not in months | {""}:
                continue
        elif unit(limit, "period") != unit(actual, "period"):
            continue
        try:
            observed = comparable(actual, kind)
            threshold = comparable(limit, kind)
        except (ValueError, ArithmeticError):
            continue
        passed = observed >= threshold if kind == "percent" else observed <= threshold
        detail.update(
            status="satisfied" if passed else "violated",
            operator=">=" if kind == "percent" else "<=",
        )
    return details
