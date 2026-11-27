"""Step 2: the student selects two points on the straight part of each curve to remove the toe."""

from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from ensaya.i18n import format_calculated_value, t
from ensaya.pipeline import (
    STATUS_INVALID_POINTS,
    STATUS_MISSING_DATA,
    STATUS_NEEDS_POINTS,
    PreparedSpecimen,
)
from ensaya.state import (
    chart_key,
    extract_selected_points,
    reset_selected_points,
    selected_points_key,
    selection_name,
    update_selected_points,
)
from ensaya.ui.branding import UD_DARK, UD_GOLD, UD_RED
from ensaya.ui.charts import POINT_STYLES, axis_label, column_units, markers_layer, thin_for_display, view_only

STATUS_ICONS = {
    "ready": "✅",
    STATUS_NEEDS_POINTS: "◻️",
    STATUS_INVALID_POINTS: "⚠️",
    STATUS_MISSING_DATA: "⚠️",
}


def read_selected_points(key: str) -> list[tuple[float, float]]:
    """Points clicked on the previous run of the chart, accumulated in session state (last two kept)."""
    clicked = extract_selected_points(st.session_state.get(chart_key(key)), selection_name(key), "Elong", "Load")
    return update_selected_points(selected_points_key(key), clicked)


def _review_chart(specimen: PreparedSpecimen) -> alt.TopLevelMixin:
    units = column_units(specimen.setup)
    x_title, y_title = axis_label("Elong", units), axis_label("Load", units)
    x_enc = alt.X("Elong:Q", title=x_title)
    y_enc = alt.Y("Load:Q", title=y_title)
    data = thin_for_display(specimen.curve[["Elong", "Load"]].dropna(), "Load")

    layers: list[alt.Chart] = []
    if specimen.suggested_zone is not None:
        start, end = specimen.suggested_zone
        layers.append(
            alt.Chart(pd.DataFrame({"x1": [start], "x2": [end], "label": [t("suggested_zone")]}))
            .mark_rect(color=UD_GOLD, opacity=0.18)
            .encode(x="x1:Q", x2="x2:Q", tooltip=alt.Tooltip("label:N", title=""))
        )

    if specimen.smoothed:
        measured = thin_for_display(
            specimen.curve[["Elong", "LoadMeasured"]].dropna().rename(columns={"LoadMeasured": "Load"}), "Load"
        )
        layers.append(
            alt.Chart(measured.assign(label=t("curve_measured_raw")))
            .mark_line(color="#9e9e9e", strokeWidth=1.2, interpolate="step-after")
            .encode(x=x_enc, y=y_enc, tooltip=alt.Tooltip("label:N", title=""))
        )

    point_selector = alt.selection_point(
        name=selection_name(specimen.key), encodings=["x", "y"], on="click", empty="none"
    )
    base = alt.Chart(data).encode(
        x=x_enc,
        y=y_enc,
        tooltip=[alt.Tooltip("Elong:Q", title=x_title, format=".4f"), alt.Tooltip("Load:Q", title=y_title, format=".4f")],
    )
    layers.append(
        alt.layer(
            base.mark_line(color=UD_RED, strokeWidth=2),
            base.mark_circle(color=UD_RED, opacity=0.35).encode(
                size=alt.condition(point_selector, alt.value(140), alt.value(30))
            ),
        ).add_params(point_selector, alt.selection_interval(bind="scales"))
    )

    if specimen.selected_points:
        chosen = pd.DataFrame(specimen.selected_points, columns=["Elong", "Load"])
        layers.append(alt.Chart(chosen).mark_point(shape="diamond", size=200, filled=True, color=UD_DARK).encode(x=x_enc, y=y_enc))

    elastic = specimen.elastic_line(measured=True)
    if elastic is not None:
        line = pd.DataFrame([specimen.to_load_elongation(*row) for row in elastic.itertuples(index=False)], columns=["Elong", "Load"])
        layers.append(alt.Chart(line).mark_line(color=UD_DARK, strokeDash=[6, 4], strokeWidth=2).encode(x=x_enc, y=y_enc))

    markers = [
        {"Elong": x_value, "Load": y_value, "name": name, "label": t(POINT_STYLES[name][0])}
        for name, (x_value, y_value) in specimen.measured_points().items()
    ]
    if markers:
        layers.append(markers_layer(pd.DataFrame(markers), x_enc, y_enc, x_title, y_title))

    return view_only(alt.layer(*layers).properties(height=430, title=t("review_chart_title")))


def _corrected_chart(specimen: PreparedSpecimen) -> alt.TopLevelMixin:
    units = column_units(specimen.setup)
    x_title, y_title = axis_label("Strain", units), axis_label("Stress", units)
    x_enc = alt.X("Strain:Q", title=x_title)
    y_enc = alt.Y("Stress:Q", title=y_title)
    layers: list[alt.Chart] = [
        alt.Chart(thin_for_display(specimen.corrected_curve[["Strain", "Stress"]].dropna(), "Stress"))
        .mark_line(color=UD_RED, strokeWidth=2)
        .encode(x=x_enc, y=y_enc)
    ]
    elastic = specimen.elastic_line()
    if elastic is not None:
        layers.append(alt.Chart(elastic).mark_line(color=UD_DARK, strokeDash=[6, 4], strokeWidth=1.5).encode(x=x_enc, y=y_enc))
    markers = [
        {"Strain": strain, "Stress": stress, "name": name, "label": t(POINT_STYLES[name][0])}
        for name, (strain, stress) in specimen.points.items()
    ]
    if markers:
        layers.append(markers_layer(pd.DataFrame(markers), x_enc, y_enc, x_title, y_title))
    return view_only(alt.layer(*layers).properties(height=300, title=t("corrected_chart_title")).interactive())


def properties_table(specimen: PreparedSpecimen) -> pd.DataFrame:
    result = specimen.tensile
    rows_spec = [
        ("prop_elastic_modulus", result.elastic_modulus, "MPa", 0),
        ("prop_yield_stress", result.yield_stress, "MPa", 2),
        ("prop_ultimate_stress", result.ultimate_stress, "MPa", 2),
        ("prop_maximum_strain", result.elongation_at_break, "%", 1),
        ("prop_absorbed_energy", result.absorbed_energy, "J", 2),
    ]
    return pd.DataFrame(
        [
            {t("metadata_field"): t(key), t("metadata_value"): f"{format_calculated_value(value, decimals)} {unit}"}
            for key, value, unit, decimals in rows_spec
            if value is not None
        ]
    )


def _status_message(specimen: PreparedSpecimen) -> None:
    if specimen.status == STATUS_MISSING_DATA:
        st.warning(t("status_missing_data"))
    elif specimen.status == STATUS_INVALID_POINTS:
        st.warning(t("status_invalid_points"))
    elif specimen.is_ready:
        fit = specimen.tensile.fit
        st.success(t("status_ready").format(r2=format_calculated_value(fit.r_squared, 4)))


def render_cleaning(specimens: list[PreparedSpecimen]) -> None:
    ready = sum(specimen.is_ready for specimen in specimens)
    st.progress(ready / len(specimens), text=t("step2_progress").format(ready=ready, total=len(specimens)))

    for specimen in specimens:
        title = f"{STATUS_ICONS.get(specimen.status, '')} {specimen.file_name}"
        with st.expander(title, expanded=len(specimens) == 1):
            chart_column, side_column = st.columns([2, 1])
            with chart_column:
                st.altair_chart(
                    _review_chart(specimen),
                    width="stretch",
                    on_select="rerun",
                    selection_mode=[selection_name(specimen.key)],
                    key=chart_key(specimen.key),
                )
            with side_column:
                _status_message(specimen)
                if st.button(
                    t("reset_points"),
                    key=f"reset::{specimen.key}",
                    disabled=not specimen.selected_points,
                    width="stretch",
                ):
                    reset_selected_points(specimen.key)
                    st.rerun()
                if specimen.is_ready:
                    st.dataframe(properties_table(specimen), width="stretch", hide_index=True)
            if specimen.is_ready and specimen.corrected_curve is not None:
                st.altair_chart(_corrected_chart(specimen), width="stretch")
