"""Load one immutable chain. Never pick a newer run by title or scenario."""

from Aspire_Global_RAG.scenario import Scenario

from .contracts import Context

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
