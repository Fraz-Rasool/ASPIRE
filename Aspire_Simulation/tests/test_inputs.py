import pytest

from Aspire_Simulation.adapter import InvalidParent, MissingDebate, prepare, resolve
from Aspire_Simulation.contracts import Request

from .conftest import value


def test_inputs(row, data):
    context = resolve(row)
    assert context.warnings and context.finance_source == "M6"
    assert prepare(Request(**data), context).status == "ready"
    assert (
        prepare(Request(debate_run_id=data["debate_run_id"]), context).status
        == "needs_inputs"
    )
    data["model"] = "legal_compliance"
    assert prepare(Request(**data), context).status == "unsupported"


def test_parent(row):
    with pytest.raises(MissingDebate):
        resolve(None)
    for changes in [
        dict(status="running"),
        dict(agent_rag=None),
        dict(snapshot={**row["scenario"], "title": "Different"}),
    ]:
        with pytest.raises(InvalidParent):
            resolve({**row, **changes})
    row["recovered"] = {**row["finance"], "calculations": [{"id": "new"}]}
    assert resolve(row).calculations == [{"id": "new"}]
    assert resolve(row).finance_source == "M7"


@pytest.mark.parametrize(
    "bad",
    [
        dict(low=10, high=2),
        dict(low=0),
        dict(high=20),
        dict(mode=True),
        dict(mode=float("nan")),
        dict(period="year"),
    ],
)
def test_invalid(data, bad):
    data["overrides"]["price"].update(bad)
    with pytest.raises(ValueError):
        Request(**data)


def test_source(row, data):
    del data["overrides"]["volume"]
    item = dict(
        id="qty", label="Expected Sales Volume", value=42, unit="units", period="month"
    )
    row["scenario"]["assumptions"] = [item]
    req = Request(**data)
    assert prepare(req, resolve(row)).drivers["volume"].source == "M4:qty"
    item["value"] = "about forty"
    assert prepare(req, resolve(row)).status == "needs_inputs"
    data["overrides"]["volume"] = value(7, "hours")
    assert prepare(Request(**data), resolve(row)).status == "needs_inputs"
    data["overrides"]["volume"] = value(7, "units")
    data["target"]["currency"] = "USD"
    assert prepare(Request(**data), resolve(row)).status == "needs_inputs"
