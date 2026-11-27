"""Descriptive statistics of the specimens."""

from __future__ import annotations

import numpy as np
import pandas as pd


PROPERTY_KEYS = ("elastic_modulus", "yield_stress", "ultimate_stress", "elongation_at_break")


def property_statistics(results: pd.DataFrame, group_column: str = "group") -> pd.DataFrame:
    """n, mean, sample standard deviation (n − 1), CV (%), min and max of each property per group.

    ``results`` has one row per specimen with ``group_column`` and the columns in ``PROPERTY_KEYS``.
    """
    rows = []
    for group, group_rows in results.groupby(group_column, sort=False):
        for prop in PROPERTY_KEYS:
            if prop not in group_rows.columns:
                continue
            values = pd.to_numeric(group_rows[prop], errors="coerce").dropna().to_numpy(dtype=float)
            if len(values) == 0:
                continue
            mean = float(values.mean())
            std = float(values.std(ddof=1)) if len(values) >= 2 else float("nan")
            rows.append(
                {
                    group_column: group,
                    "property": prop,
                    "n": len(values),
                    "mean": mean,
                    "std": std,
                    "cv": std / mean * 100.0 if mean != 0.0 and np.isfinite(std) else float("nan"),
                    "min": float(values.min()),
                    "max": float(values.max()),
                }
            )
    return pd.DataFrame(rows, columns=[group_column, "property", "n", "mean", "std", "cv", "min", "max"])


def average_curve(curves: list[pd.DataFrame], x: str = "Strain", y: str = "Stress", points: int = 200) -> pd.DataFrame | None:
    """Mean ± sample standard deviation of several curves on a common x grid.

    The grid goes from 0 to the smallest final x of the curves, so every point averages all specimens.
    """
    prepared = []
    for curve in curves:
        if x not in curve.columns or y not in curve.columns:
            continue
        data = curve[[x, y]].apply(pd.to_numeric, errors="coerce").dropna().sort_values(x)
        data = data.drop_duplicates(subset=x)
        if len(data) >= 2:
            prepared.append(data)
    if len(prepared) < 2:
        return None

    x_end = min(float(data[x].iloc[-1]) for data in prepared)
    if x_end <= 0.0:
        return None
    grid = np.linspace(0.0, x_end, points)
    values = np.vstack([np.interp(grid, data[x].to_numpy(), data[y].to_numpy()) for data in prepared])
    mean = values.mean(axis=0)
    std = values.std(axis=0, ddof=1)
    return pd.DataFrame({x: grid, "mean": mean, "std": std, "lower": mean - std, "upper": mean + std})
