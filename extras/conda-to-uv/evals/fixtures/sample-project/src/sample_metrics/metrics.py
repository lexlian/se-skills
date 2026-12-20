"""Deterministic summary metrics with no third-party dependencies."""

from __future__ import annotations


def moving_average(values: list[float], window: int) -> list[float]:
    if window <= 0:
        raise ValueError("window must be positive")
    if window > len(values):
        return []
    return [
        round(sum(values[index : index + window]) / window, 6)
        for index in range(len(values) - window + 1)
    ]


def summarize(values: list[float]) -> dict[str, float]:
    if not values:
        return {"count": 0, "min": 0.0, "max": 0.0, "mean": 0.0}
    return {
        "count": len(values),
        "min": round(min(values), 6),
        "max": round(max(values), 6),
        "mean": round(sum(values) / len(values), 6),
    }
