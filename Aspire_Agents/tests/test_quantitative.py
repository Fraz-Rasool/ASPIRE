from Aspire_Agents.adapter import packets
from Aspire_Agents.quantitative import quantities
from Aspire_Agents.tests.test_tools import fixture


def test_roles_and_units():
    output = fixture()
    rows = output["scenario"]["assumptions"]
    for key, (label, unit, n) in enumerate(
        [
            ("Monthly Tasks", "tasks", 300),
            ("Minutes Saved per Task", "minutes/task", 4),
            ("Monthly Leads", "leads", 100),
            ("Conversion Rate", "%", 10),
            ("Units per Order", "units/order", 2),
            ("Monthly Profit Target", "money", 500),
        ]
    ):
        rows.append(
            dict(
                id=str(key),
                custom=True,
                label=label,
                value=n,
                unit=unit,
                period="month",
                currency="PKR" if unit == "money" else None,
            )
        )
    ps = packets(output)
    q = {r: {v.metric: v for v in quantities(p)} for r, p in ps.items()}
    assert q["ceo"]["target"].value == 500
    assert q["finance"]["unit_cost"].subject == "box"
    assert q["marketing"]["orders"].value == 20
    assert q["product"]["hours_saved"].value == 20
    assert q["product"]["hours_saved"].refs == ["0", "1"]
    assert "orders" not in q["finance"]
    rows[-3]["value"] = 110
    assert not any(
        v.metric == "orders" for v in quantities(packets(output)["marketing"])
    )
    rows.append(dict(rows[3], id="dup"))
    assert not any(
        v.metric == "hours_saved" for v in quantities(packets(output)["product"])
    )
