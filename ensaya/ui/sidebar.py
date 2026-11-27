from __future__ import annotations

import streamlit as st

from ensaya.i18n import LANGUAGE_OPTIONS, get_locale, t


def render_language_selector() -> None:
    locale = get_locale()
    options = list(LANGUAGE_OPTIONS.keys())
    default_index = options.index(locale) if locale in options else 0
    st.sidebar.selectbox(
        t("language_label"),
        options=options,
        index=default_index,
        format_func=lambda value: LANGUAGE_OPTIONS[value],
        key="language",
    )
