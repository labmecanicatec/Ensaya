from __future__ import annotations

import streamlit as st

from ensaya.i18n import t
from ensaya.ui import (
    parse_uploaded_files,
    render_file_uploader,
    render_language_selector,
    render_workflow,
)
from ensaya.ui.branding import SHIELD_PATH, apply_theme, render_footer, render_header


def main() -> None:
    st.set_page_config(
        page_title="Ensaya · UD Facultad Tecnológica",
        page_icon=str(SHIELD_PATH) if SHIELD_PATH.exists() else None,
        layout="wide",
    )
    apply_theme()
    render_language_selector()
    render_header()

    uploaded_files = render_file_uploader()
    if uploaded_files:
        render_workflow(parse_uploaded_files(uploaded_files))
    else:
        st.info(t("upload_empty"))

    render_footer()


if __name__ == "__main__":
    main()
