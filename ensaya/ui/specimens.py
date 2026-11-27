"""Step 1: specimen data (shape, dimensions, gauge length, load unit)."""

from __future__ import annotations

import hashlib
import math

import pandas as pd
import streamlit as st

from ensaya.i18n import format_calculated_value, t
from ensaya.parser import ParsedTestFile
from ensaya.pipeline import STATUS_MISSING_DATA, PreparedSpecimen
from ensaya.specimen import LOAD_UNIT_MULTIPLIERS, SHAPES, SpecimenSetup, default_setup

NUMBER_FIELDS = ("width", "thickness", "diameter", "inner_diameter", "gauge_length")


def _editor_key(files: list[tuple[str, str, ParsedTestFile]]) -> str:
    digest = hashlib.sha1("|".join(key for key, _, _ in files).encode("utf-8")).hexdigest()[:12]
    return f"specimen_editor::{digest}"


def _initial_table(files: list[tuple[str, str, ParsedTestFile]]) -> pd.DataFrame:
    rows = []
    for _, file_name, parsed in files:
        setup = default_setup(parsed)
        rows.append(
            {
                "file": file_name,
                "shape": setup.shape,
                **{name: getattr(setup, name) for name in NUMBER_FIELDS},
                "load_unit": setup.load_unit,
            }
        )
    table = pd.DataFrame(rows)
    for name in NUMBER_FIELDS:
        table[name] = pd.to_numeric(table[name], errors="coerce").astype(float)
    return table


def _number(value: object) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def render_specimen_inputs(files: list[tuple[str, str, ParsedTestFile]]) -> list[SpecimenSetup]:
    """Editable table with one row per specimen; returns the specimen setups."""

    number_column = lambda label_key: st.column_config.NumberColumn(  # noqa: E731
        t(label_key), min_value=0.0, step=0.01, format="%.2f"
    )
    edited = st.data_editor(
        _initial_table(files),
        key=_editor_key(files),
        hide_index=True,
        width="stretch",
        num_rows="fixed",
        placeholder="—",
        disabled=["file"],
        column_config={
            "file": st.column_config.TextColumn(t("col_file")),
            "shape": st.column_config.SelectboxColumn(
                t("col_shape"), options=list(SHAPES), required=True, format_func=lambda value: t(f"shape_{value}")
            ),
            "width": number_column("col_width"),
            "thickness": number_column("col_thickness"),
            "diameter": number_column("col_diameter"),
            "inner_diameter": number_column("col_inner_diameter"),
            "gauge_length": number_column("col_gauge_length"),
            "load_unit": st.column_config.SelectboxColumn(
                t("col_load_unit"), options=list(LOAD_UNIT_MULTIPLIERS), required=True
            ),
        },
    )

    return [
        SpecimenSetup(
            shape=row["shape"] if row["shape"] in SHAPES else "flat",
            **{name: _number(row[name]) for name in NUMBER_FIELDS},
            load_unit=row["load_unit"] if row["load_unit"] in LOAD_UNIT_MULTIPLIERS else "kN",
        )
        for _, row in edited.iterrows()
    ]


def _to_kilonewtons(load: float | None, setup: SpecimenSetup) -> float | None:
    return load * setup.load_multiplier / 1000.0 if load is not None else None


def render_specimen_calculations(specimens: list[PreparedSpecimen]) -> None:
    """Computed basic data: area, maximum load, maximum elongation and test speed."""
    st.subheader(t("step1_calculated"))

    def fmt(value: float | None, decimals: int) -> str:
        return format_calculated_value(value, decimals) if value is not None else "—"

    rows = []
    for specimen in specimens:
        setup = specimen.setup
        rows.append(
            {
                t("col_file"): specimen.file_name,
                t("col_shape"): t(f"shape_{setup.shape}"),
                t("col_area"): fmt(setup.area(), 2),
                t("col_gauge_length"): fmt(setup.gauge_length, 2),
                "Fm (kN)": fmt(_to_kilonewtons(specimen.tensile.maximum_load, setup), 3),
                t("col_max_elongation"): fmt(specimen.maximum_elongation, 3),
                t("col_speed"): fmt(specimen.test_speed, 2),
            }
        )
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    missing = [specimen for specimen in specimens if specimen.status == STATUS_MISSING_DATA]
    for specimen in missing:
        fields = ", ".join(t(f"col_{name}") for name in specimen.setup.missing_fields())
        st.warning(t("missing_inputs_warning").format(file=specimen.file_name, fields=fields))
