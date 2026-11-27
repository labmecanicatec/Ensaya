from types import SimpleNamespace

import numpy as np
import pandas as pd

from ensaya.state import extract_selected_points
from ensaya.ui.charts import thin_for_display


def _state(selection: dict) -> SimpleNamespace:
    return SimpleNamespace(selection=selection)


def test_extract_selected_points_from_vega_point_selection() -> None:
    state = _state({"point_select_k": [{"Elong": 0.5, "Load": 0.1}, {"Elong": "1.0", "Load": 0.3}]})

    assert extract_selected_points(state, "point_select_k", "Elong", "Load") == [(0.5, 0.1), (1.0, 0.3)]


def test_extract_selected_points_ignores_other_selections_and_bad_values() -> None:
    state = _state({"point_select_k": [{"Elong": None, "Load": 0.1}, {"other": 1}], "zoom": [{"Elong": 2.0}]})

    assert extract_selected_points(state, "point_select_k", "Elong", "Load") == []
    assert extract_selected_points(None, "point_select_k", "Elong", "Load") == []


def test_thin_for_display_keeps_ends_and_maximum() -> None:
    load = np.sin(np.linspace(0.0, 3.0, 5000))
    data = pd.DataFrame({"Elong": np.linspace(0.0, 10.0, 5000), "Load": load})

    thinned = thin_for_display(data, "Load", max_points=300)

    assert len(thinned) <= 301
    assert thinned.index[0] == 0 and thinned.index[-1] == 4999
    assert thinned["Load"].max() == load.max()


def test_thin_for_display_leaves_short_curves_untouched() -> None:
    data = pd.DataFrame({"Elong": [0.0, 1.0], "Load": [0.0, 1.0]})

    assert thin_for_display(data, "Load") is data
