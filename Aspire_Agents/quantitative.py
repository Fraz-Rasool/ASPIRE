"""Produce role numbers from authorized inputs, independently of generated prose."""

from Aspire_Common.quantities import FIELDS, Quantity

LABELS = {label: key for key, (label, *_) in FIELDS.items()}
PERIODS = {"month", "monthly", "per month"}


def scenario_quantities(scenario, role, geography):
    out = []
    for kind, rows in [
        ("assumption", scenario.assumptions),
        ("constraint", scenario.constraints),
    ]:
        for row in rows:
            key = LABELS.get(row.label)
            if key is None or role not in FIELDS[key][2].split():
                continue
            if type(row.value) not in (int, float) or not 0 <= row.value <= 1e12:
                continue
            unit = FIELDS[key][1]
            period = "month" if row.period in PERIODS else row.period or ""
            if row.label == "Monthly Operating Costs" and not period:
                period = "month"
            if unit == "%" and row.value > 100:
                continue
            if unit.startswith("money") != bool(row.currency):
                continue
            subject = ""
            if unit in ("units", "money/unit") and row.unit != unit:
                if not row.unit:
                    continue
                subject = row.unit
            elif row.unit != unit and not (
                unit == "money" and row.unit in (None, row.currency)
            ):
                continue
            out.append(
                Quantity(
                    id="row:" + row.id,
                    metric=key,
                    value=row.value,
                    unit=unit,
                    currency=row.currency,
                    period=period,
                    geography=geography,
                    source="scenario",
                    refs=[row.id],
                    kind=kind,
                    role=role,
                    subject=subject,
                )
            )
    return out


def quantities(packet):
    role = packet.role
    out = scenario_quantities(packet.scenario, role, packet.geography)
    refs = {r["id"] for r in packet.evidence + packet.observations}
    for item in packet.numeric_candidates:
        if (
            item.metric in FIELDS
            and role in FIELDS[item.metric][2].split()
            and item.refs[0] in refs
            and item.kind in {"quote", "observation"}
        ):
            out.append(item.model_copy(update={"role": role}))
    return out
