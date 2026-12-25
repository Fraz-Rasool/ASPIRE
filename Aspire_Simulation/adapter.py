"""Load one immutable chain. Never pick a newer run by title or scenario."""

from Aspire_Global_RAG.numerical import signals
from Aspire_Global_RAG.scenario import Scenario

from .contracts import Context, Prepared
from .models import PERCENT, SPECS
from .resolver import diagnostics, enrich, resolve_inputs

SQL = """
SELECT d.agent_run_id,d.rag_run_id,d.status,d.output AS debate,
 d.inputs->'scenario' AS snapshot,d.inputs->'recovered'->'finance'->'packet' AS recovered,
 a.status AS agent_status,a.rag_run_id AS agent_rag,r.status AS rag_status,
 r.output->'scenario' AS scenario,r.output->'numeric_observations' AS observations,
 f.packet AS finance,r.output->'evidence' AS evidence,r.output->>'cutoff' AS cutoff,
 r.output->>'geography' AS geography,r.output->>'domain' AS domain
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
    geo = row.get("geography") or scenario.geography
    cutoff = row.get("cutoff") or ""
    candidates = signals(
        row.get("evidence") or [], row["observations"] or [], cutoff, geo
    )
    context = Context(
        candidates=candidates,
        cutoff=cutoff,
        geography=geo,
        agent_run_id=row["agent_run_id"],
        rag_run_id=row["rag_run_id"],
        scenario=scenario.model_dump(),
        debate=debate,
        finance_source=source,
        calculations=packet.get("calculations", []),
        observations=row["observations"] or [],
        warnings=warnings,
    )
    return enrich(context, scenario, packet, row.get("domain") or scenario.domain)


async def load_context(conn, debate_id):
    row = await (await conn.execute(SQL, (debate_id,))).fetchone()
    return resolve(row)


def prepare(request, context):
    missing = []
    spec = SPECS.get(request.model, {})
    unsupported = bool(request.model and not spec)
    if unsupported:
        missing.append(
            f"No model for {request.model}. Choose one of " + ", ".join(SPECS)
        )
    elif not spec:
        missing.append("Choose one of " + ", ".join(SPECS))
    if request.sales_unit and "price" not in spec:
        missing.append("Use sales_unit only for models with per-unit prices")
    if not request.option:
        missing.append("Describe one concrete action")
    if not request.currency:
        missing.append("Specify currency")
    drivers, target, origins, notes = resolve_inputs(request, context, spec, missing)
    pct = request.model in PERCENT
    expected_unit = "%" if pct else "money"
    if (
        not target
        or target.unit != expected_unit
        or target.mode <= 0
        or target.low is not None
        or target.currency != (None if pct else request.currency)
    ):
        missing.append(
            "Supply a positive fixed monthly target in "
            + ("percent (%) without currency" if pct else "the run currency")
        )
    for key, v in drivers.items():
        if (
            key in {"ad_spend", "investment"}
            and (v.low if v.low is not None else v.mode) < 0.01
        ):
            missing.append(
                f"Provide a strictly positive {key} of at least 0.01 across the range"
            )
        if v.unit == "%" and max(v.mode, v.high or 0) > 100:
            missing.append("Probability cannot exceed 100%: " + key)
    if request.model == "prevention_savings" and any(
        not r.already_included for r in request.risks
    ):
        missing.append(
            "Exclude additional shocks from the expected-loss comparison to avoid double counting"
        )
    for key in sorted(request.overrides.keys() - spec.keys()):
        missing.append("Remove unrelated override: " + key)
    for key, (label, unit) in spec.items():
        currency = request.currency if unit.startswith("money") else None
        if key not in drivers:
            missing.append(
                f"Provide {label} ({key}) in {currency + ' ' if currency else ''}{unit} for the same month"
            )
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
        resolved_target=target,
        sources=origins,
        diagnostics=diagnostics(request.model, drivers, request),
        conditional=notes,
        missing=missing,
        illustrative=illustrative,
        status="unsupported" if unsupported else "needs_inputs" if missing else "ready",
    )
