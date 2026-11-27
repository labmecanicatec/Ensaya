import math

import numpy as np
import pandas as pd
import pytest

from ensaya.statistics import average_curve, property_statistics


def test_property_statistics_single_material() -> None:
    results = pd.DataFrame({"group": ["A", "A", "A"], "ultimate_stress": [10.0, 20.0, 30.0]})

    stats = property_statistics(results)

    row = stats.iloc[0]
    assert (row["property"], row["n"]) == ("ultimate_stress", 3)
    assert row["mean"] == pytest.approx(20.0)
    assert row["std"] == pytest.approx(10.0)  # sample standard deviation (n - 1)
    assert row["cv"] == pytest.approx(50.0)
    assert (row["min"], row["max"]) == (10.0, 30.0)


def test_property_statistics_by_material_and_single_specimen() -> None:
    results = pd.DataFrame(
        {"group": ["A", "A", "B"], "elastic_modulus": [900.0, 1100.0, 450.0], "yield_stress": [20.0, 22.0, None]}
    )

    stats = property_statistics(results)

    assert list(stats["group"]) == ["A", "A", "B"]
    b_row = stats[(stats["group"] == "B") & (stats["property"] == "elastic_modulus")].iloc[0]
    assert b_row["n"] == 1 and math.isnan(b_row["std"])
    assert stats[(stats["group"] == "B") & (stats["property"] == "yield_stress")].empty


def test_average_curve_on_common_range() -> None:
    x_short = np.linspace(0.0, 1.0, 11)
    x_long = np.linspace(0.0, 2.0, 21)
    curves = [
        pd.DataFrame({"Strain": x_short, "Stress": x_short}),
        pd.DataFrame({"Strain": x_long, "Stress": 3.0 * x_long}),
    ]

    average = average_curve(curves, points=5)

    assert average["Strain"].iloc[-1] == pytest.approx(1.0)
    assert average["mean"].to_numpy() == pytest.approx(2.0 * average["Strain"].to_numpy())
    assert average["std"].to_numpy() == pytest.approx(math.sqrt(2.0) * average["Strain"].to_numpy())


def test_average_curve_needs_two_curves() -> None:
    assert average_curve([pd.DataFrame({"Strain": [0.0, 1.0], "Stress": [0.0, 1.0]})]) is None
