"""Load one immutable chain. Never pick a newer run by title or scenario."""

from Aspire_Global_RAG.scenario import Scenario

from .contracts import Context, Prepared, Value

SQL = """
SELECT d.agent_run_id,d.rag_run_id,d.status,d.output AS debate,
 d.inputs->'scenario' AS snapshot,d.inputs->'recovered'->'finance'->'packet' AS recovered,
 a.status AS agent_status,a.rag_run_id AS agent_rag,r.status AS rag_status,
 r.output->'scenario' AS scenario,r.output->'numeric_observations' AS observations,
 f.packet AS finance
FROM agents.debate_runs d
LEFT JOIN agents.runs a ON a.id=d.agent_run_id
LEFT JOIN rag.runs r ON r.id=d.rag_run_id
LEFT JOIN agents.outputs f ON f.run_id=a.id AND f.role='finance'
WHERE d.id=%s
"""


class MissingDebate(LookupError):
    pass


class InvalidParent(ValueError):
    pass


def resolve(row):
    if not row:
        raise MissingDebate("Unknown debate run")
    if row["status"] != "complete" or not row["debate"]:
        raise InvalidParent("A completed M7 debate is required")
    if (
        row["agent_status"] not in ("partial", "complete")
        or row["agent_rag"] != row["rag_run_id"]
        or row["rag_status"] != "complete"
    ):
        raise InvalidParent("Incomplete or inconsistent M6/M4 links")
    scenario = Scenario.model_validate(row["scenario"])
    if row["snapshot"] and Scenario.model_validate(row["snapshot"]) != scenario:
        raise InvalidParent("The saved M7 and M4 scenarios differ")
    debate = row["debate"]
    warnings = []
    if not row["snapshot"]:
        warnings.append("Legacy debate without scenario snapshot")
    if not debate.get("proposal") or not debate.get("positions"):
        raise InvalidParent("Missing M7 proposal or positions")
    for field in (
        "partial",
        "limited_evidence",
        "review_required",
        "carried",
        "conflicts",
        "detection_error",
        "gaps",
    ):
        if debate.get(field):
            warnings.append("M7: " + field)
    if "review_required" not in debate:
        warnings.append("Legacy debate requires review")
    if any(
        p.get("stance") in {"defer", "investigate", "reject"}
        for p in debate["positions"].values()
    ):
        warnings.append("Conditional only: at least one role advises caution")
    if any(s != "satisfied" for s in debate.get("constraints", {}).values()):
        warnings.append("Outstanding M7 constraints")
    source = "M7" if row["recovered"] else "M6"
    packet = row["recovered"] or row["finance"]
    if not packet or "finance" not in debate["positions"]:
        source = "missing"
        warnings.append("No participating Finance result")
        packet = {}
    elif (
        packet.get("role") != "finance"
        or Scenario.model_validate(packet.get("scenario")) != scenario
    ):
        raise InvalidParent("Incompatible Finance packet")
    return Context(
        agent_run_id=row["agent_run_id"],
        rag_run_id=row["rag_run_id"],
        scenario=scenario.model_dump(),
        debate=debate,
        finance_source=source,
        calculations=packet.get("calculations", []),
        observations=row["observations"] or [],
        warnings=warnings,
    )


async def load_context(conn, debate_id):
    row = await (await conn.execute(SQL, (debate_id,))).fetchone()
    return resolve(row)


SPECS = {
    "sales_profit": {
        "volume": ("Expected Sales Volume", "units"),
        "price": ("Selling Price", "money/unit"),
        "unit_cost": ("Cost per Unit", "money/unit"),
        "fixed_cost": ("Monthly Operating Costs", "money"),
    },
    "adoption_savings": {
        "hours_saved": ("Hours Saved", "hours"),
        "hourly_value": ("Hourly Value", "money/hour"),
        "monthly_cost": ("Monthly Adoption Cost", "money"),
    },
}


def saved_value(rows, label, unit, currency, sales_unit):
    matches = [r for r in rows if r["label"] == label]
    if len(matches) != 1:
        return None
    row = matches[0]
    if (
        row.get("period") not in ("month", "monthly", "per month")
        or row.get("currency") != currency
    ):
        return None
    allowed = {unit}
    if unit == "money" and currency:
        allowed.add(currency)
    if sales_unit and unit in {"money/unit", "units"}:
        allowed = {sales_unit}
    if row.get("unit") not in allowed:
        return None
    try:
        return Value(
            mode=row["value"],
            unit=unit,
            currency=currency,
            period="month",
            source="M4:" + row["id"],
        )
    except ValueError:
        return None


def prepare(request, context):
    missing = []
    drivers = {}
    spec = SPECS.get(request.model, {})
    unsupported = bool(request.model and not spec)
    if unsupported:
        missing.append(
            f"No model for {request.model}. Supported KPIs are monthly sales profit and adoption savings."
        )
    elif not spec:
        missing.append("Choose sales_profit or adoption_savings")
    if request.sales_unit and request.model != "sales_profit":
        missing.append("Use sales_unit only for sales_profit")
    if not request.option:
        missing.append("Describe one concrete action")
    if not request.currency:
        missing.append("Specify currency")
    target = request.target
    if (
        not target
        or target.unit != "money"
        or target.mode <= 0
        or target.low is not None
        or target.currency != request.currency
    ):
        missing.append(
            "Supply a positive fixed monthly money target in the run currency"
        )
    for key in sorted(request.overrides.keys() - spec.keys()):
        missing.append("Remove unrelated override: " + key)
    for key, (label, unit) in spec.items():
        currency = request.currency if unit.startswith("money") else None
        value = request.overrides.get(key) or saved_value(
            context.scenario["assumptions"], label, unit, currency, request.sales_unit
        )
        if not value or value.unit != unit or value.currency != currency:
            missing.append(
                f"Provide {key} in {currency or ''} {unit} for the same month"
            )
        else:
            drivers[key] = value
    if any(r.currency != request.currency for r in request.risks):
        missing.append("Risk currency must match the KPI")
    illustrative = (
        any(v.illustrative for v in request.overrides.values())
        or bool(target and target.illustrative)
        or any(r.fixture for r in request.risks)
    )
    return Prepared(
        request=request,
        context=context,
        drivers=drivers,
        missing=missing,
        illustrative=illustrative,
        status="unsupported" if unsupported else "needs_inputs" if missing else "ready",
    )
