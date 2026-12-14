import pytest
from pydantic import ValidationError

from Aspire_Global_RAG.scenario import ASSUMPTIONS, CONSTRAINTS, Scenario


@pytest.mark.parametrize(
    "length,valid", [(49, False), (50, True), (2000, True), (2001, False)]
)
def test_length(length, valid):
    inputs = dict(title="T", scenario_id="test", description="a" * length)
    if valid:
        assert Scenario(**inputs).assumptions == []
    else:
        with pytest.raises(ValidationError):
            Scenario(**inputs)


def test_catalog():
    base = dict(title="T", scenario_id="test", description="a" * 50)
    for field, catalog in [("assumptions", ASSUMPTIONS), ("constraints", CONSTRAINTS)]:
        rows = [
            dict(label=label, value=0, id=label)
            for group in catalog.values()
            for label in group
        ]
        assert len(rows) == 22
        Scenario(
            **base,
            **{
                field: rows
                + [dict(id="x", label="Other", value="uncertain", custom=True)]
            },
        )
        with pytest.raises(ValidationError):
            Scenario(**base, **{field: rows + rows})
    with pytest.raises(ValidationError):
        Scenario(**base, status="draft")
