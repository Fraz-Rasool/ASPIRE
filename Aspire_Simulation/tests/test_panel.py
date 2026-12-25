from uuid import uuid4

import pytest

from Aspire_Simulation.panel import CASES, select


def test_pilot():
    rows = [
        dict(
            case=c,
            group="pilot",
            agent=str(uuid4()),
            rag=str(uuid4()),
            debate=str(uuid4()),
        )
        for c in CASES
    ]
    assert len(select(rows + [{"group": "holdout"}])) == 17
    with pytest.raises(ValueError):
        select(rows[:-1])
    with pytest.raises(ValueError):
        select(rows + [rows[0]])
    rows[1]["rag"] = rows[0]["rag"]
    with pytest.raises(ValueError):
        select(rows)
