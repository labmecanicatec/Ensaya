"""Institutional identity: Universidad Distrital Francisco José de Caldas, Facultad Tecnológica."""

from __future__ import annotations

import base64
import html
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

import streamlit as st

from ensaya.i18n import t


ASSETS_DIR = Path(__file__).resolve().parents[2] / "assets"
LOGO_PATH = ASSETS_DIR / "logo_ud.png"
SHIELD_PATH = ASSETS_DIR / "escudo_ud.png"

UNIVERSITY_NAME = "Universidad Distrital Francisco José de Caldas"
FACULTY_NAME = "Facultad Tecnológica"
LABORATORY_NAME = "Laboratorios y Talleres de Mecánica"

UD_RED = "#8c1919"
UD_GOLD = "#fdb400"
UD_DARK = "#252525"
UD_LIGHT = "#f6f6f4"
UD_LINE_GRAY = "#dcdbdb"

# Categorical palette for charts with several specimens; starts with the institutional red.
CHART_PALETTE = ["#8c1919", "#2196f3", "#252525", "#e08e00", "#2a9d8f", "#7c3aed", "#b5651d", "#6c757d"]

_STYLE = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Raleway:wght@500;700;800&family=Open+Sans:wght@400;600&display=swap');

html, body, [class*="css"], .stMarkdown, .stText, .stDataFrame, button, input, select, textarea {{
    font-family: 'Open Sans', 'Segoe UI', Roboto, sans-serif;
}}
h1, h2, h3, h4 {{
    font-family: 'Raleway', 'Segoe UI', sans-serif !important;
    color: {UD_RED} !important;
    letter-spacing: 0.01em;
}}
.block-container {{ padding-top: 3.5rem; }}

.ud-header {{
    display: flex;
    align-items: center;
    gap: 1.5rem;
    flex-wrap: wrap;
    background: #ffffff;
    border: 1px solid {UD_LINE_GRAY};
    border-bottom: 4px solid {UD_RED};
    border-radius: 6px;
    padding: 1rem 1.5rem;
    margin-bottom: 1.25rem;
}}
.ud-header img {{ height: 72px; width: auto; }}
.ud-header .ud-divider {{ width: 3px; align-self: stretch; background: {UD_GOLD}; border-radius: 2px; }}
.ud-header .ud-titles {{ display: flex; flex-direction: column; gap: 0.15rem; }}
.ud-header .ud-app {{
    font-family: 'Raleway', sans-serif; font-weight: 800; font-size: 2rem; line-height: 1.1; color: {UD_RED};
}}
.ud-header .ud-faculty {{
    font-family: 'Raleway', sans-serif; font-weight: 700; font-size: 1.05rem; color: {UD_DARK};
}}
.ud-header .ud-caption {{ font-size: 0.9rem; color: #606060; }}

.stTabs [data-baseweb="tab"][aria-selected="true"] {{ color: {UD_RED}; }}
.stTabs [data-baseweb="tab-highlight"] {{ background-color: {UD_RED}; }}

/* Demonstration app: no export from tables or charts. */
[data-testid="stElementToolbar"] {{ display: none !important; }}
.vega-embed details, .vega-embed .vega-actions {{ display: none !important; }}

.ud-footer {{
    margin-top: 2.5rem;
    padding: 0.9rem 0 0.4rem;
    border-top: 3px solid {UD_GOLD};
    font-size: 0.85rem;
    color: #606060;
    text-align: center;
}}
.ud-footer strong {{ color: {UD_RED}; font-family: 'Raleway', sans-serif; }}

@media (max-width: 640px) {{
    .ud-header {{ padding: 0.75rem 1rem; gap: 0.75rem; }}
    .ud-header img {{ height: 52px; }}
    .ud-header .ud-divider {{ display: none; }}
    .ud-header .ud-app {{ font-size: 1.5rem; }}
}}
</style>
"""


@lru_cache(maxsize=1)
def _logo_data_uri() -> str | None:
    if not LOGO_PATH.exists():
        return None
    encoded = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def _watermark_css(text: str) -> str:
    """Tiled, rotated "do not use in reports" text laid over every chart.

    It is a CSS overlay (not part of the chart), so it does not change scales, axes or grid, does not move when
    zooming, does not block clicks or tooltips, and shows up in any photo or screenshot of the chart.
    """
    safe_text = html.escape(text)
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' width='340' height='170'>"
        "<text x='170' y='95' text-anchor='middle' transform='rotate(-22 170 85)' "
        "font-family='Open Sans, Segoe UI, sans-serif' font-size='20' font-weight='700' "
        f"fill='#6f6f6f' fill-opacity='0.28'>{safe_text}</text></svg>"
    )
    data_uri = "data:image/svg+xml;charset=utf-8," + quote(svg)
    return f"""
<style>
[data-testid="stVegaLiteChart"] {{ position: relative; }}
[data-testid="stVegaLiteChart"]::after {{
    content: "";
    position: absolute;
    inset: 0;
    pointer-events: none;
    z-index: 5;
    background-image: url("{data_uri}");
    background-repeat: repeat;
}}
</style>
"""


def apply_theme() -> None:
    st.markdown(_STYLE + _watermark_css(t("watermark_text")), unsafe_allow_html=True)


def render_header() -> None:
    logo_uri = _logo_data_uri()
    logo_html = (
        f'<img src="{logo_uri}" alt="Escudo {UNIVERSITY_NAME}"><div class="ud-divider"></div>' if logo_uri else ""
    )
    st.markdown(
        f"""
        <div class="ud-header">
            {logo_html}
            <div class="ud-titles">
                <div class="ud-app">Ensaya</div>
                <div class="ud-faculty">{FACULTY_NAME}</div>
                <div class="ud-faculty">{LABORATORY_NAME}</div>
                <div class="ud-caption">{t("app_caption")}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_footer() -> None:
    st.markdown(
        f'<div class="ud-footer"><strong>{UNIVERSITY_NAME}</strong> · {FACULTY_NAME}</div>',
        unsafe_allow_html=True,
    )
