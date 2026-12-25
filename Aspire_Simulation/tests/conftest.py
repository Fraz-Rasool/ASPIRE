from uuid import uuid4

import pytest


@pytest.fixture
def row():
    rag = uuid4()
    scenario = dict(
        scenario_id="fixture",
        title="Pilot",
        description="Try selling one product in one shop for a month and measure profit.",
    )
    return dict(
        status="complete",
        agent_run_id=uuid4(),
        rag_run_id=rag,
        agent_rag=rag,
        agent_status="partial",
        rag_status="complete",
        snapshot=scenario,
        scenario=scenario,
        debate=dict(
            proposal="Pilot",
            partial=True,
            positions={
                "finance": {"stance": "investigate"},
                "ceo": {"stance": "pilot"},
            },
        ),
        recovered=None,
        finance=dict(role="finance", scenario=scenario, calculations=[]),
        observations=[],
    )


def value(mode, unit="money", **kwargs):
    return dict(
        mode=mode,
        unit=unit,
        currency="PKR" if unit.startswith("money") else None,
        period="month",
        source="fixture",
        illustrative=True,
        **kwargs,
    )


@pytest.fixture
def data():
    return dict(
        debate_run_id=uuid4(),
        model="sales_profit",
        option="Sell a trial batch",
        currency="PKR",
        target=value(100),
        overrides=dict(
            price=value(10, "money/unit"),
            unit_cost=value(4, "money/unit"),
            volume=value(20, "units"),
            fixed_cost=value(50),
        ),
    )
