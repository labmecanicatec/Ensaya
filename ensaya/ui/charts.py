"""Chart helpers shared by the views."""

from __future__ import annotations

import altair as alt
import numpy as np
import pandas as pd

from ensaya.i18n import t
from ensaya.specimen import SpecimenSetup
from ensaya.ui.branding import UD_DARK, UD_GOLD, UD_RED


POINT_STYLES = {
    "yield": ("point_yield", UD_GOLD),
    "ultimate": ("point_ultimate", UD_RED),
    "fracture": ("point_fracture", UD_DARK),
}


def column_units(setup: SpecimenSetup) -> dict[str, str]:
    return {
        "Time": "s",
        "Load": setup.load_unit,
        "Elong": "mm",
        "Stress": "MPa",
        "Strain": "mm/mm",
        "TrueStress": "MPa",
        "TrueStrain": "mm/mm",
    }


def axis_label(column_name: str, units: dict[str, str]) -> str:
    label = t(f"axis_{column_name}") if t(f"axis_{column_name}") != f"axis_{column_name}" else column_name
    unit = units.get(column_name)
    return f"{label} ({unit})" if unit else label


MAX_DISPLAY_POINTS = 1500


def thin_for_display(data: pd.DataFrame, y_column: str, max_points: int = MAX_DISPLAY_POINTS) -> pd.DataFrame:
    """Evenly spaced subset of rows for drawing, always keeping the first, last and maximum-``y`` rows.

    Only for display: calculations always use the full curve.
    """
    if len(data) <= max_points:
        return data
    positions = set(np.linspace(0, len(data) - 1, max_points).round().astype(int).tolist())
    values = pd.to_numeric(data[y_column], errors="coerce").to_numpy(dtype=float)
    if np.isfinite(values).any():
        positions.add(int(np.nanargmax(values)))
    return data.iloc[sorted(positions)]


def view_only(chart: alt.TopLevelMixin) -> alt.TopLevelMixin:
    """Charts are for demonstration: no export menu. The "do not use in reports" mark is a CSS overlay
    applied to every chart (see ``branding.apply_theme``)."""
    return chart.properties(usermeta={"embedOptions": {"actions": False}})


def markers_layer(data: pd.DataFrame, x_enc: alt.X, y_enc: alt.Y, x_title: str, y_title: str) -> alt.Chart:
    """Characteristic points; ``data`` has the x/y columns, ``name`` (style key) and ``label``."""
    names = list(POINT_STYLES)
    tooltip = [alt.Tooltip("label:N", title=t("tooltip_point"))]
    if "Probeta" in data.columns:
        tooltip.insert(0, alt.Tooltip("Probeta:N", title=t("specimen")))
    tooltip += [
        alt.Tooltip(f"{x_enc.shorthand}", title=x_title, format=".4f"),
        alt.Tooltip(f"{y_enc.shorthand}", title=y_title, format=".3f"),
    ]
    return (
        alt.Chart(data)
        .mark_point(size=160, filled=True, stroke="white", strokeWidth=1.5, opacity=1)
        .encode(
            x=x_enc,
            y=y_enc,
            color=alt.Color(
                "name:N",
                scale=alt.Scale(domain=names, range=[POINT_STYLES[name][1] for name in names]),
                legend=None,
            ),
            tooltip=tooltip,
        )
    )
