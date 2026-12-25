import numpy as np

from Aspire_Simulation.adapter import prepare, resolve
from Aspire_Simulation.contracts import Request
from Aspire_Simulation.engine import sample


def inputs(row, data):
    return prepare(Request(**data), resolve(row))


def test_draws(row, data):
    data["overrides"]["volume"].update(low=0, high=100)
    data["overrides"]["price"].update(low=10, high=10)
    draws, _ = sample(inputs(row, data))
    v = draws["volume"]
    assert len(v) == 1000 and 0 <= v.min() < v.max() <= 100
    assert np.all(draws["price"] == 10)
    assert np.array_equal(v, sample(inputs(row, data))[0]["volume"])
    data["seed"] = 44
    assert not np.array_equal(v, sample(inputs(row, data))[0]["volume"])
