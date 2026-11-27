from __future__ import annotations

import streamlit as st

from ensaya.i18n import t
from ensaya.parser import ParsedTestFile, parse_test_file


UPLOADER_GENERATION_KEY = "uploader-generation"
KEPT_STATE_KEYS = ("language", UPLOADER_GENERATION_KEY)


def _reset_uploads() -> None:
    """Start over: a new uploader key empties it, and all per-file state (points, edited data) is dropped."""
    generation = st.session_state.get(UPLOADER_GENERATION_KEY, 0) + 1
    for key in list(st.session_state.keys()):
        if key not in KEPT_STATE_KEYS:
            del st.session_state[key]
    st.session_state[UPLOADER_GENERATION_KEY] = generation


def render_file_uploader() -> list[object]:
    generation = st.session_state.get(UPLOADER_GENERATION_KEY, 0)
    uploaded_files = st.file_uploader(
        t("upload_label"),
        type=["txt"],
        accept_multiple_files=True,
        key=f"uploader::{generation}",
    )
    if uploaded_files:
        st.button(t("reset_uploads"), icon="🔄", on_click=_reset_uploads, key="reset-uploads")
    return list(uploaded_files or [])


@st.cache_data(show_spinner=False, max_entries=200)
def _parse_cached(content: bytes) -> ParsedTestFile:
    # Machine files are not always UTF-8 (Windows machines write cp1252/latin-1).
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        text = content.decode("cp1252", errors="replace")
    return parse_test_file(text)


def parse_uploaded_files(uploaded_files: list[object]) -> list[tuple[str, ParsedTestFile]]:
    parsed_files: list[tuple[str, ParsedTestFile]] = []
    for uploaded_file in uploaded_files:
        try:
            parsed = _parse_cached(uploaded_file.getvalue())
        except ValueError as exc:
            st.error(f"{uploaded_file.name}: {exc}")
            continue
        parsed_files.append((uploaded_file.name, parsed))
    return parsed_files
