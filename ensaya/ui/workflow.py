"""Main view: the chart with every curve overlaid; curve processing and specimen data are secondary tabs."""

from __future__ import annotations

import streamlit as st

from ensaya.i18n import format_calculated_value, t
from ensaya.parser import ParsedTestFile
from ensaya.pipeline import prepare_specimen
from ensaya.specimen import default_setup, is_stepped, load_resolution, recommended_smoothing
from ensaya.state import specimen_key
from ensaya.ui.cleaning import read_selected_points, render_cleaning
from ensaya.ui.results import render_results
from ensaya.ui.specimens import render_specimen_calculations, render_specimen_inputs


def render_smoothing_control(files: list[tuple[str, str, ParsedTestFile]]) -> bool:
    """Explain why the curves look stepped (coarse load resolution) and let the user smooth them.

    Shown only when at least one file needs it. Returns whether smoothing is on.
    """
    stepped = [
        (name, load_resolution(parsed.curve), default_setup(parsed).load_unit, recommended_smoothing(parsed.curve))
        for _, name, parsed in files
        if is_stepped(parsed.curve)
    ]
    if not stepped:
        return False

    _, (worst_step, worst_relative), unit, _ = max(stepped, key=lambda item: item[1][1])
    windows = []
    for name, _, _, recommendation in stepped:
        if recommendation is None:
            continue
        window, seconds = recommendation
        windows.append(
            t("stepped_window_item").format(
                file=name,
                points=window,
                seconds=format_calculated_value(seconds, 0) if seconds is not None else "—",
            )
        )
    st.warning(
        t("stepped_warning").format(
            files=", ".join(item[0] for item in stepped),
            unit=unit,
            step=format_calculated_value(worst_step, 3),
            percent=format_calculated_value(worst_relative * 100.0, 1),
        )
    )
    with st.expander(t("stepped_howto_title")):
        st.markdown(t("stepped_howto").format(windows="\n".join(windows)))
    smooth = st.toggle(t("smooth_toggle"), key="smooth-stepped-curves", help=t("smooth_help"))
    if smooth:
        st.caption(t("smoothed_caption"))
    return smooth


def render_workflow(parsed_files: list[tuple[str, ParsedTestFile]]) -> None:
    if not parsed_files:
        st.info(t("no_valid_files"))
        return

    files = [(specimen_key(index, name), name, parsed) for index, (name, parsed) in enumerate(parsed_files)]
    smooth = render_smoothing_control(files)
    results_tab, cleaning_tab, specimens_tab = st.tabs([t("tab_results"), t("tab_cleaning"), t("tab_specimens")])

    with specimens_tab:
        setups = render_specimen_inputs(files)

    specimens = [
        prepare_specimen(key, name, parsed, setup, read_selected_points(key), smooth=smooth)
        for (key, name, parsed), setup in zip(files, setups, strict=True)
    ]

    with specimens_tab:
        render_specimen_calculations(specimens)
    with cleaning_tab:
        render_cleaning(specimens)
    with results_tab:
        render_results(specimens)
