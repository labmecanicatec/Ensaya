"""Session-state keys and helpers. Every key is scoped by the specimen key (upload position + file name),
so two uploaded files with the same name do not share state."""

from __future__ import annotations

import pandas as pd
import streamlit as st


def specimen_key(file_index: int, file_name: str) -> str:
    safe_name = "".join(character if character.isalnum() else "_" for character in file_name)
    return f"{file_index}_{safe_name}"


def metadata_widget_key(key: str, field_name: str) -> str:
    return f"metadata::{key}::{field_name}"


def chart_key(key: str) -> str:
    return f"review_chart::{key}"


def selection_name(key: str) -> str:
    # Vega-Lite parameter names must be valid identifiers.
    return f"point_select_{key}"


def selected_points_key(key: str) -> str:
    return f"selected_points::{key}"


def update_selected_points(points_key: str, clicked_points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Append the latest clicked point and keep only the last two."""
    stored_points = list(st.session_state.get(points_key, []))
    if not clicked_points:
        return stored_points

    latest_point = clicked_points[-1]
    if not stored_points or stored_points[-1] != latest_point:
        stored_points.append(latest_point)
        stored_points = stored_points[-2:]
        st.session_state[points_key] = stored_points

    return stored_points


def reset_selected_points(key: str) -> None:
    st.session_state.pop(selected_points_key(key), None)
    st.session_state.pop(chart_key(key), None)


def extract_selected_points(
    selection_state: object | None,
    selection_name: str,
    x_axis: str,
    y_axis: str,
) -> list[tuple[float, float]]:
    if selection_state is None or not hasattr(selection_state, "selection"):
        return []

    selection = getattr(selection_state, "selection", {})
    point_selection = selection.get(selection_name) if isinstance(selection, dict) else None
    if not point_selection:
        return []

    points: list[dict[str, object]] = []
    if isinstance(point_selection, list):
        points = [point for point in point_selection if isinstance(point, dict)]
    elif "points" in point_selection and isinstance(point_selection["points"], list):
        points = [point for point in point_selection["points"] if isinstance(point, dict)]
    elif "values" in point_selection and "fields" in point_selection:
        fields = point_selection.get("fields", [])
        values = point_selection.get("values", [])
        if values and isinstance(values[0], dict):
            points = values
        else:
            if values and not isinstance(values[0], (list, tuple)):
                values = [values]
            points = [dict(zip(fields, row)) for row in values if isinstance(row, (list, tuple))]

    cleaned_points: list[tuple[float, float]] = []
    for point in points:
        if x_axis in point and y_axis in point:
            raw_x = point[x_axis]
            raw_y = point[y_axis]
        elif "x" in point and "y" in point:
            raw_x = point["x"]
            raw_y = point["y"]
        else:
            continue
        try:
            x_value = float(raw_x)
            y_value = float(raw_y)
        except (TypeError, ValueError):
            continue
        if pd.isna(x_value) or pd.isna(y_value):
            continue
        cleaned_points.append((x_value, y_value))

    return cleaned_points
