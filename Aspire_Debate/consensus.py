"""SRS v2 Algorithm 2. Role weights apply only to the fused stance."""

from math import fsum, isfinite
from statistics import pstdev

from .configuration import SCORES


def score(positions, weights):
    if len(positions) < 2:
        raise ValueError("Two positions required")
    votes = {r: SCORES[p["stance"]] for r, p in positions.items()}
    used = {r: weights[r] for r in votes}
    if any(w <= 0 or not isfinite(w) for w in used.values()):
        raise ValueError("Invalid role weight")
    total = fsum(used.values())
    return {
        "stance": fsum(votes[r] * w for r, w in used.items()) / total,
        "agreement": 1 - pstdev(votes.values()),
        "scores": votes,
        "weights": used,
        "effective_weights": {r: w / total for r, w in used.items()},
    }
