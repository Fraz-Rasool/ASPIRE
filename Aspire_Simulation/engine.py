"""Bounded vectorized trials with separate random streams for inputs and shocks."""

import numpy as np


def sample(prepared):
    if prepared.status != "ready":
        raise ValueError("Check missing inputs before sampling")
    req = prepared.request
    streams = np.random.SeedSequence(req.seed).spawn(2)
    rng = np.random.default_rng(streams[0])
    draws = {}
    for name, v in sorted(prepared.drivers.items()):
        if v.low == v.high:
            draws[name] = np.full(req.trials, v.mode)
        else:
            draws[name] = rng.triangular(v.low, v.mode, v.high, req.trials)
    return draws, np.random.default_rng(streams[1])
