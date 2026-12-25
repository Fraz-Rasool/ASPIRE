"""Summarize measured frequencies, retaining boundaries even for empty cases."""

import numpy as np

from .contracts import Case, Projection
from .models import calculate


def projection(values):
    return Projection(
        minimum=values.min(), median=np.median(values), maximum=values.max()
    )


def partition(values, target):
    groups = [
        ("pessimistic", None, 0, values < 0),
        ("expected", 0, target, (values >= 0) & (values < target)),
        ("optimistic", target, None, values >= target),
    ]
    result = []
    for name, low, high, mask in groups:
        size = int(mask.sum())
        result.append(
            Case(
                name=name,
                lower_inclusive=low,
                upper_exclusive=high,
                count=size,
                probability=size / len(values),
                projection=projection(values[mask]) if size else None,
            )
        )
    return result


def sensitivity(prepared):
    base = {k: v.mode for k, v in prepared.drivers.items()}
    model = prepared.request.model
    rows = []
    for key, value in sorted(prepared.drivers.items()):
        if value.low == value.high:
            continue
        low = calculate(model, {**base, key: value.low})
        high = calculate(model, {**base, key: value.high})
        rows.append(
            dict(
                driver=key,
                at_low=low,
                at_mode=calculate(model, base),
                at_high=high,
                swing=abs(high - low),
            )
        )
    return sorted(rows, key=lambda r: -r["swing"])
