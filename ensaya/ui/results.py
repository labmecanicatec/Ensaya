"""Step 3: results per specimen, and the view for one material or several materials.

- Several materials (default): each specimen is a different material → the specimens are compared side by side.
- One material: all specimens are repetitions of the same material → mean, s, CV and average curve ± s.

Processing a curve (removing the toe) is optional: unprocessed curves are shown as measured.
"""

from __future__ import annotations

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from ensaya.i18n import format_calculated_value, t
from ensaya.pipeline import PreparedSpecimen
from ensaya.statistics import PROPERTY_KEYS, average_curve, property_statistics
from ensaya.ui.branding import CHART_PALETTE, UD_DARK, UD_RED
from ensaya.ui.charts import POINT_STYLES, axis_label, column_units, markers_layer, thin_for_display, view_only


MODE_SINGLE = "single"
MODE_MULTIPLE = "multiple"
PRESETS = (
    ("preset_load_elong", "Elong", "Load"),
    ("preset_stress_strain", "Strain", "Stress"),
    ("preset_true_stress_strain", "TrueStrain", "TrueStress"),
)
PROPERTY_UNITS = {"elastic_modulus": "MPa", "yield_stress": "MPa", "ultimate_stress": "MPa", "elongation_at_break": "%"}
PROPERTY_LABELS = {
    "elastic_modulus": "prop_elastic_modulus",
    "yield_stress": "prop_yield_stress",
    "ultimate_stress": "prop_ultimate_stress",
    "elongation_at_break": "prop_maximum_strain",
}
PROPERTY_SYMBOLS = {"elastic_modulus": "E", "yield_stress": "Rp0,2", "ultimate_stress": "Rm", "elongation_at_break": "A"}
PROPERTY_DECIMALS = {"elastic_modulus": 0, "yield_stress": 2, "ultimate_stress": 2, "elongation_at_break": 1}


def _fmt(value: float | None, decimals: int) -> str:
    if value is None or (isinstance(value, float) and not np.isfinite(value)):
        return "—"
    return format_calculated_value(value, decimals)


def _property_label(prop: str) -> str:
    return f"{t(PROPERTY_LABELS[prop])} ({PROPERTY_UNITS[prop]})"


def results_frame(specimens: list[PreparedSpecimen]) -> pd.DataFrame:
    """One row per specimen with the numeric properties."""
    return pd.DataFrame(
        [
            {"specimen": specimen.name, "group": "all", **{prop: getattr(specimen.tensile, prop) for prop in PROPERTY_KEYS}}
            for specimen in specimens
        ]
    )


def _results_table(specimens: list[PreparedSpecimen]) -> pd.DataFrame:
    rows = []
    for specimen in specimens:
        result = specimen.tensile
        fm_kn = result.maximum_load * specimen.setup.load_multiplier / 1000.0 if result.maximum_load is not None else None
        rows.append(
            {
                t("specimen"): specimen.name,
                t("col_processed"): "✓" if specimen.is_ready else "—",
                t("col_area"): _fmt(specimen.setup.area(), 2),
                "Fm (kN)": _fmt(fm_kn, 3),
                **{
                    f"{PROPERTY_SYMBOLS[prop]} ({PROPERTY_UNITS[prop]})": _fmt(getattr(result, prop), PROPERTY_DECIMALS[prop])
                    for prop in PROPERTY_KEYS
                },
                "W (J)": _fmt(result.absorbed_energy, 2),
            }
        )
    return pd.DataFrame(rows)


def _selected_axes() -> tuple[str, str]:
    preset_columns = st.columns(len(PRESETS))
    for column, (label_key, x_value, y_value) in zip(preset_columns, PRESETS, strict=True):
        with column:
            if st.button(t(label_key), width="stretch", key=f"preset::{label_key}"):
                st.session_state["results-axes"] = (x_value, y_value)
    return st.session_state.get("results-axes", ("Elong", "Load"))


def _curves_chart(specimens: list[PreparedSpecimen], x_axis: str, y_axis: str, title: str) -> alt.TopLevelMixin:
    units = column_units(specimens[0].setup)
    if y_axis == "Load":
        units["Load"] = "kN"
    x_title, y_title = axis_label(x_axis, units), axis_label(y_axis, units)
    x_enc, y_enc = alt.X(f"{x_axis}:Q", title=x_title), alt.Y(f"{y_axis}:Q", title=y_title)

    frames, markers = [], []
    for specimen in specimens:
        to_kn = specimen.setup.load_multiplier / 1000.0
        curve = thin_for_display(specimen.display_curve[[x_axis, y_axis]].dropna(), y_axis).copy()
        if y_axis == "Load":
            curve["Load"] = curve["Load"] * to_kn
        state = t("curve_processed") if specimen.is_ready else t("curve_measured")
        frames.append(curve.assign(Probeta=specimen.name, Estado=state))
        for name, (strain, stress) in specimen.points.items():
            if (x_axis, y_axis) == ("Strain", "Stress"):
                x_value, y_value = strain, stress
            elif (x_axis, y_axis) == ("Elong", "Load"):
                x_value, y_value = specimen.to_load_elongation(strain, stress)
                y_value *= to_kn
            else:
                continue
            markers.append({x_axis: x_value, y_axis: y_value, "Probeta": specimen.name, "name": name, "label": t(POINT_STYLES[name][0])})

    names = [specimen.name for specimen in specimens]
    # Highlighted zero axes (x = 0 and y = 0), drawn first so the curves stay on top.
    zero_axes = [
        alt.Chart(pd.DataFrame({x_axis: [0.0]})).mark_rule(color=UD_DARK, strokeWidth=1.8, opacity=0.8).encode(x=x_enc),
        alt.Chart(pd.DataFrame({y_axis: [0.0]})).mark_rule(color=UD_DARK, strokeWidth=1.8, opacity=0.8).encode(y=y_enc),
    ]
    layers: list[alt.Chart] = [
        *zero_axes,
        alt.Chart(pd.concat(frames, ignore_index=True))
        .mark_line(strokeWidth=2)
        .encode(
            x=x_enc,
            y=y_enc,
            color=alt.Color("Probeta:N", title=t("specimen"), scale=alt.Scale(domain=names, range=CHART_PALETTE)),
            strokeDash=alt.StrokeDash(
                "Estado:N",
                title=t("curve_state"),
                scale=alt.Scale(domain=[t("curve_processed"), t("curve_measured")], range=[[1, 0], [6, 3]]),
                legend=alt.Legend() if not all(specimen.is_ready for specimen in specimens) else None,
            ),
            tooltip=[
                alt.Tooltip("Probeta:N", title=t("specimen")),
                alt.Tooltip("Estado:N", title=t("curve_state")),
                alt.Tooltip(f"{x_axis}:Q", title=x_title, format=".4f"),
                alt.Tooltip(f"{y_axis}:Q", title=y_title, format=".3f"),
            ],
        )
        .interactive()
    ]
    if markers:
        layers.append(markers_layer(pd.DataFrame(markers), x_enc, y_enc, x_title, y_title))
    chart = alt.layer(*layers).resolve_scale(color="independent").properties(height=480, title=title)
    return view_only(chart)


def _statistics_table(stats: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for row in stats.itertuples(index=False):
        decimals = PROPERTY_DECIMALS[row.property]
        rows.append(
            {
                t("stat_property"): _property_label(row.property),
                "n": row.n,
                t("stat_mean"): _fmt(row.mean, decimals),
                t("stat_std"): _fmt(row.std, decimals),
                "CV (%)": _fmt(row.cv, 1),
                t("stat_min"): _fmt(row.min, decimals),
                t("stat_max"): _fmt(row.max, decimals),
            }
        )
    return pd.DataFrame(rows)


def _average_curve_chart(specimens: list[PreparedSpecimen]) -> alt.TopLevelMixin | None:
    average = average_curve([specimen.display_curve for specimen in specimens])
    if average is None:
        return None
    units = column_units(specimens[0].setup)
    x_title, y_title = axis_label("Strain", units), axis_label("Stress", units)
    individual = pd.concat(
        [
            thin_for_display(specimen.display_curve[["Strain", "Stress"]].dropna(), "Stress").assign(Probeta=specimen.name)
            for specimen in specimens
        ],
        ignore_index=True,
    )
    layers = [
        alt.Chart(individual)
        .mark_line(color="#9e9e9e", strokeWidth=1, opacity=0.6)
        .encode(
            x=alt.X("Strain:Q", title=x_title),
            y=alt.Y("Stress:Q", title=y_title),
            detail="Probeta:N",
            tooltip=alt.Tooltip("Probeta:N", title=t("specimen")),
        ),
        alt.Chart(average).mark_area(color=UD_RED, opacity=0.2).encode(x="Strain:Q", y="lower:Q", y2="upper:Q"),
        alt.Chart(average)
        .mark_line(color=UD_RED, strokeWidth=3)
        .encode(
            x="Strain:Q",
            y="mean:Q",
            tooltip=[
                alt.Tooltip("Strain:Q", title=x_title, format=".4f"),
                alt.Tooltip("mean:Q", title=t("stat_mean"), format=".2f"),
                alt.Tooltip("std:Q", title=t("stat_std"), format=".2f"),
            ],
        ),
    ]
    return view_only(alt.layer(*layers).properties(height=420, title=t("average_curve_title")).interactive())


def _property_bars(specimens: list[PreparedSpecimen], prop: str) -> alt.TopLevelMixin:
    names = [specimen.name for specimen in specimens]
    data = pd.DataFrame({"Probeta": names, "value": [getattr(specimen.tensile, prop) for specimen in specimens]})
    data = data.dropna()
    return view_only(
        alt.Chart(data)
        .mark_bar(opacity=0.9)
        .encode(
            x=alt.X("Probeta:N", title=None, sort=names, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("value:Q", title=_property_label(prop)),
            color=alt.Color("Probeta:N", scale=alt.Scale(domain=names, range=CHART_PALETTE), legend=None),
            tooltip=[
                alt.Tooltip("Probeta:N", title=t("specimen")),
                alt.Tooltip("value:Q", title=_property_label(prop), format=".2f"),
            ],
        )
        .properties(height=260, title=t(PROPERTY_LABELS[prop]))
    )


def _render_results_table(specimens: list[PreparedSpecimen]) -> None:
    st.subheader(t("results_header"))
    st.dataframe(_results_table(specimens), width="stretch", hide_index=True)


def _render_single_material(specimens: list[PreparedSpecimen], x_axis: str, y_axis: str) -> None:
    st.altair_chart(_curves_chart(specimens, x_axis, y_axis, t("curves_single_title")), width="stretch")
    _render_results_table(specimens)

    st.subheader(t("statistics_header"))
    stats = property_statistics(results_frame(specimens), group_column="group")
    st.dataframe(_statistics_table(stats), width="stretch", hide_index=True)

    chart = _average_curve_chart(specimens) if len(specimens) >= 2 else None
    if chart is not None:
        st.altair_chart(chart, width="stretch")


def _render_multiple_materials(specimens: list[PreparedSpecimen], x_axis: str, y_axis: str) -> None:
    st.altair_chart(_curves_chart(specimens, x_axis, y_axis, t("curves_multiple_title")), width="stretch")
    _render_results_table(specimens)

    st.subheader(t("comparison_header"))
    available = [prop for prop in PROPERTY_KEYS if any(getattr(specimen.tensile, prop) is not None for specimen in specimens)]
    for start in range(0, len(available), 2):
        for column, prop in zip(st.columns(2), available[start : start + 2]):
            with column:
                st.altair_chart(_property_bars(specimens, prop), width="stretch")


def render_results(specimens: list[PreparedSpecimen]) -> None:
    ready = [specimen for specimen in specimens if specimen.has_curve]
    pending = [specimen.file_name for specimen in specimens if not specimen.has_curve]
    if pending:
        st.warning(t("pending_specimens").format(files=", ".join(pending)))
    if not ready:
        st.info(t("no_ready_specimens"))
        return

    mode = st.segmented_control(
        t("mode_label"),
        options=[MODE_MULTIPLE, MODE_SINGLE],
        default=MODE_MULTIPLE,
        required=True,
        format_func=lambda value: t(f"mode_{value}"),
        key="results-mode",
    )
    x_axis, y_axis = _selected_axes()
    if mode == MODE_SINGLE:
        _render_single_material(ready, x_axis, y_axis)
    else:
        _render_multiple_materials(ready, x_axis, y_axis)
