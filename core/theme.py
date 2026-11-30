"""Pathfinder design system.

Strictly monochrome: black, white and soft greys, no accent colours.
Generous whitespace, 1px borders, no shadows, subtle radius, smooth hovers.

Fonts:  Roboto Mono everywhere (text, headings, numbers).
Modes:  light and dark; the dark tokens apply when the device prefers dark.
Icons:  Lucide line icons, inlined as SVG from assets/icons/.

app.py calls setup_page() once; it runs before every page, so pages
just import components:

    from core.theme import section_title, card, stat, icon, plotly_chart

    section_title("Fields", subtitle="Explore where each path leads.")
    stat("Median salary", "₹8.4L", delta="+12%")

The base theme (colours, fonts, radius) lives in .streamlit/config.toml.
This module adds what config can't: custom components, hiding Streamlit
chrome, hover transitions, and a matching Plotly template.
"""

from __future__ import annotations

import html
import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# ---------------------------------------------------------------------------
# Design tokens (keep in sync with .streamlit/config.toml)
# ---------------------------------------------------------------------------

COLORS = {
    "ink": "#0A0A0A",          # primary text, strong borders, primary buttons
    "ink_2": "#404040",        # secondary headings
    "muted": "#737373",        # captions, labels (4.7:1 on white)
    "subtle": "#A3A3A3",       # placeholders, disabled, decorative only
    "border_strong": "#D4D4D4",  # hover borders
    "border": "#E5E5E5",       # default 1px border
    "grid": "#F0F0F0",         # chart gridlines
    "surface_3": "#F5F5F5",    # wells, code, secondary background
    "surface_2": "#FAFAFA",    # hover fill, sidebar
    "surface": "#FFFFFF",      # page and cards
}

# Dark mode: the same greys, inverted. Used when the visitor's device prefers dark
# (CSS media query) and for charts when Streamlit reports a dark theme.
COLORS_DARK = {
    "ink": "#EDEDED",
    "ink_2": "#C4C4C4",
    "muted": "#A1A1A1",          # 7.4:1 on the dark page
    "subtle": "#6B6B6B",
    "border_strong": "#3F3F3F",
    "border": "#2A2A2A",
    "grid": "#1F1F1F",
    "surface_3": "#1C1C1C",
    "surface_2": "#161616",
    "surface": "#0E0E0E",
}

# Chart series greys, darkest first. Greys alone are hard to tell apart,
# so the Plotly template pairs each with a distinct dash and marker.
SERIES = ["#171717", "#737373", "#A3A3A3", "#D4D4D4"]
SERIES_DARK = ["#EDEDED", "#A1A1A1", "#6B6B6B", "#3F3F3F"]
SERIES_DASH = ["solid", "dash", "dot", "dashdot"]
SERIES_SYMBOL = ["circle", "square", "diamond", "triangle-up"]

_MONO_STACK = "'Roboto Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
FONTS = {"heading": _MONO_STACK, "body": _MONO_STACK, "mono": _MONO_STACK}

RADIUS = {"sm": "6px", "md": "8px", "lg": "12px"}
SPACE = {"1": "4px", "2": "8px", "3": "12px", "4": "16px", "5": "24px",
         "6": "32px", "7": "48px", "8": "64px"}
TRANSITION = "180ms cubic-bezier(0.2, 0, 0, 1)"

_ICON_DIR = Path(__file__).resolve().parent.parent / "assets" / "icons"
_GOOGLE_FONTS = (
    "https://fonts.googleapis.com/css2?"
    "family=Roboto+Mono:wght@300..700"
    "&display=swap"
)

# ---------------------------------------------------------------------------
# Icons
# ---------------------------------------------------------------------------

_SVG_INNER = re.compile(r"<svg\b[^>]*>(.*?)</svg>", re.S)
_ALLOWED_TAGS = re.compile(r"<(?!/?(?:path|circle|rect|line|polyline|polygon|ellipse)\b)[^>]*>")


@lru_cache(maxsize=None)
def _icon_body(name: str) -> str:
    if not re.fullmatch(r"[a-z0-9-]+", name):
        raise ValueError(f"Invalid icon name: {name!r}")
    path = _ICON_DIR / f"{name}.svg"
    if not path.exists():
        raise KeyError(
            f"Unknown icon {name!r}. Add {name}.svg from https://lucide.dev to "
            f"assets/icons/. Available: {', '.join(available_icons())}"
        )
    match = _SVG_INNER.search(path.read_text(encoding="utf-8"))
    body = match.group(1) if match else ""
    body = _ALLOWED_TAGS.sub("", body)  # keep basic shapes only
    return " ".join(body.split())


def available_icons() -> list[str]:
    """Names of every icon in assets/icons/."""
    return sorted(p.stem for p in _ICON_DIR.glob("*.svg"))


def icon(
    name: str,
    size: int = 18,
    stroke_width: float = 1.5,
    label: str | None = None,
    class_name: str = "",
) -> str:
    """Return a Lucide icon as an inline SVG string.

    Monochrome: it draws in `currentColor`, so it takes the surrounding text
    colour. Pass `label` for a meaningful icon (read by screen readers);
    without it the icon is decorative and hidden from assistive tech.
    """
    a11y = (
        f'role="img" aria-label="{html.escape(label)}"'
        if label
        else 'aria-hidden="true"'
    )
    return (
        f'<svg class="pf-icon {html.escape(class_name)}" xmlns="http://www.w3.org/2000/svg" '
        f'width="{int(size)}" height="{int(size)}" viewBox="0 0 24 24" fill="none" '
        f'stroke="currentColor" stroke-width="{float(stroke_width)}" '
        f'stroke-linecap="round" stroke-linejoin="round" {a11y}>{_icon_body(name)}</svg>'
    )


# ---------------------------------------------------------------------------
# Global CSS
# ---------------------------------------------------------------------------

def _css(mode: str | None = None) -> str:
    """Global CSS. ``mode`` is Streamlit's active theme ("light" / "dark"); when it isn't
    known yet, the dark tokens follow the device setting via a media query."""
    c, d, f, r = COLORS, COLORS_DARK, FONTS, RADIUS
    dark_vars = (
        f"--pf-ink: {d['ink']}; --pf-ink-2: {d['ink_2']}; --pf-muted: {d['muted']}; "
        f"--pf-subtle: {d['subtle']}; --pf-border: {d['border']}; "
        f"--pf-border-strong: {d['border_strong']}; --pf-surface: {d['surface']}; "
        f"--pf-surface-2: {d['surface_2']}; --pf-surface-3: {d['surface_3']}; color-scheme: dark;"
    )
    if mode == "dark":
        dark_block = ":root {{ " + dark_vars + " }}"
    elif mode == "light":
        dark_block = ""
    else:
        dark_block = "@media (prefers-color-scheme: dark) {{ :root {{ " + dark_vars + " }} }}"
    dark_block = dark_block.replace("{{", "{").replace("}}", "}")
    return f"""
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="{_GOOGLE_FONTS}" rel="stylesheet">
<style>
:root {{
  --pf-ink: {c['ink']}; --pf-ink-2: {c['ink_2']}; --pf-muted: {c['muted']};
  --pf-subtle: {c['subtle']}; --pf-border: {c['border']};
  --pf-border-strong: {c['border_strong']}; --pf-surface: {c['surface']};
  --pf-surface-2: {c['surface_2']}; --pf-surface-3: {c['surface_3']};
  --pf-heading: {f['heading']}; --pf-body: {f['body']}; --pf-mono: {f['mono']};
  --pf-radius-sm: {r['sm']}; --pf-radius: {r['md']}; --pf-radius-lg: {r['lg']};
  --pf-ease: {TRANSITION};
}}
{dark_block}

/* ---- Hide Streamlit chrome ---- */
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"], [data-testid="stAppDeployButton"] {{ display: none !important; }}
header[data-testid="stHeader"] {{ background: transparent; visibility: hidden; height: 0; }}
/* keep the sidebar re-open control usable even though the header is hidden */
[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"] {{ visibility: visible; }}

/* ---- No shadows, anywhere ---- */
*, *::before, *::after {{ box-shadow: none !important; text-shadow: none !important; }}

/* ---- Layout: generous whitespace ---- */
.block-container, [data-testid="stMainBlockContainer"] {{
  max-width: 1180px; padding: 4rem 2.5rem 6rem;
}}
[data-testid="stVerticalBlock"] {{ gap: 1.25rem; }}

/* ---- Typography ---- */
html, body, .stMarkdown, p, li, label {{ font-family: var(--pf-body); }}
p, li {{ line-height: 1.65; color: var(--pf-ink); }}
h1, h2, h3, h4, h5, h6, .pf-serif {{
  font-family: var(--pf-heading) !important; font-weight: 600 !important;
  letter-spacing: -0.02em; color: var(--pf-ink);
}}
/* Streamlit wraps heading text in a span: make it inherit the heading font */
h1 *, h2 *, h3 *, h4 *, h5 *, h6 * {{ font-family: inherit !important; font-weight: inherit !important; }}
.pf-section-title [data-testid="stHeaderActionElements"] {{ display: none; }}
h1 {{ font-size: 2.4rem !important; line-height: 1.1 !important; }}
h2 {{ font-size: 1.75rem !important; line-height: 1.15 !important; }}
h3 {{ font-size: 1.3rem !important; }}
code, pre, .pf-mono, [data-testid="stMetricValue"], [data-testid="stMetricDelta"] {{
  font-family: var(--pf-mono) !important; font-variant-numeric: tabular-nums;
}}
[data-testid="stCaptionContainer"], small {{ color: var(--pf-muted); }}
a {{ color: var(--pf-ink); text-underline-offset: 3px; transition: opacity var(--pf-ease); }}
a:hover {{ opacity: .6; }}
hr {{ border: 0; border-top: 1px solid var(--pf-border); margin: 2.5rem 0; }}

/* ---- Buttons ---- */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button,
[data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-primary"],
[data-testid="stBaseButton-secondaryFormSubmit"], [data-testid="stBaseButton-primaryFormSubmit"] {{
  border: 1px solid var(--pf-ink) !important; border-radius: var(--pf-radius) !important;
  background: var(--pf-surface); color: var(--pf-ink); font-weight: 500;
  padding: .5rem 1.1rem; transition: background var(--pf-ease), color var(--pf-ease), border-color var(--pf-ease);
}}
.stButton > button:hover, [data-testid="stBaseButton-secondary"]:hover, [data-testid="stBaseButton-secondaryFormSubmit"]:hover {{
  background: var(--pf-ink) !important; color: var(--pf-surface) !important;
}}
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {{ background: var(--pf-ink) !important; color: var(--pf-surface) !important; }}
[data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:hover {{ background: var(--pf-ink-2) !important; border-color: var(--pf-ink-2) !important; }}
button p {{ color: inherit !important; }}
button:focus-visible {{ outline: 2px solid var(--pf-ink) !important; outline-offset: 2px; }}

/* ---- Inputs: white field, 1px border (from config), darker on hover/focus ---- */
[data-testid="stTextInputRootElement"], [data-testid="stTextAreaRootElement"],
[data-testid="stNumberInputContainer"], [data-testid="stDateInputField"],
[data-testid="stSelectbox"] > div > div, [data-testid="stMultiSelect"] > div > div {{
  background: var(--pf-surface) !important; transition: border-color var(--pf-ease);
}}
[data-testid="stTextInputRootElement"]:hover, [data-testid="stTextAreaRootElement"]:hover,
[data-testid="stNumberInputContainer"]:hover,
[data-testid="stSelectbox"] > div > div:hover, [data-testid="stMultiSelect"] > div > div:hover {{
  border-color: var(--pf-border-strong) !important;
}}
[data-testid="stTextInputRootElement"]:focus-within, [data-testid="stTextAreaRootElement"]:focus-within,
[data-testid="stNumberInputContainer"]:focus-within,
[data-testid="stSelectbox"] > div > div:focus-within, [data-testid="stMultiSelect"] > div > div:focus-within {{
  border-color: var(--pf-ink) !important;
}}
/* dropdown menus: no shadow, so give them a border to lift them off the page */
[role="listbox"] {{
  border: 1px solid var(--pf-border) !important; border-radius: var(--pf-radius) !important;
  background: var(--pf-surface) !important;
}}

/* ---- Containers, tabs, expanders, alerts ---- */
[data-testid="stExpander"] details, [data-testid="stVerticalBlockBorderWrapper"] {{
  border: 1px solid var(--pf-border) !important; border-radius: var(--pf-radius-lg) !important;
  transition: border-color var(--pf-ease);
}}
[data-testid="stExpander"] details:hover {{ border-color: var(--pf-border-strong) !important; }}
[data-testid="stTabs"] [role="tablist"] {{ gap: 1.5rem; }}
[data-testid="stTab"] {{ color: var(--pf-muted); transition: color var(--pf-ease); }}
[data-testid="stTab"] p {{ color: inherit; }}
[data-testid="stTab"]:hover, [data-testid="stTab"][aria-selected="true"] {{ color: var(--pf-ink); }}
[data-testid="stAlert"] > div {{
  border: 1px solid var(--pf-border); border-radius: var(--pf-radius); background: var(--pf-surface-2);
}}
[data-testid="stSidebar"] {{ border-right: 1px solid var(--pf-border); }}

/* ---- Components ---- */
.pf-icon {{ display: inline-block; vertical-align: -0.2em; flex-shrink: 0; }}

.pf-section {{ margin: 1.5rem 0 1.75rem; }}
.pf-section.pf-divider {{ padding-top: 2.5rem; border-top: 1px solid var(--pf-border); }}
.pf-eyebrow {{
  display: flex; align-items: center; gap: .5rem; margin-bottom: .75rem;
  font: 500 .72rem/1 var(--pf-body); letter-spacing: .08em; text-transform: uppercase; color: var(--pf-muted);
}}
.pf-section-title {{
  margin: 0; font: 600 1.7rem/1.15 var(--pf-heading); letter-spacing: -0.02em; color: var(--pf-ink);
}}
.pf-section-subtitle {{ margin: .6rem 0 0; max-width: 62ch; color: var(--pf-muted); font-size: 1rem; }}

.pf-card {{
  display: flex; flex-direction: column; gap: .75rem; height: 100%;
  padding: 1.5rem; background: var(--pf-surface); color: var(--pf-ink);
  border: 1px solid var(--pf-border); border-radius: var(--pf-radius-lg);
  text-decoration: none !important;
  transition: border-color var(--pf-ease), background var(--pf-ease), transform var(--pf-ease);
}}
/* Hover only on cards that do something: link cards and click cards (choice_card). */
a.pf-card:hover {{ opacity: 1; border-color: var(--pf-ink); background: var(--pf-surface-2); transform: translateY(-2px); }}
.pf-card-icon {{
  display: inline-flex; align-items: center; justify-content: center; align-self: flex-start;
  width: 40px; height: 40px; border: 1px solid var(--pf-border); border-radius: var(--pf-radius);
  transition: border-color var(--pf-ease);
}}
a.pf-card:hover .pf-card-icon {{ border-color: var(--pf-ink); }}
.pf-card-eyebrow {{ display: block; font: 500 .7rem/1 var(--pf-body); letter-spacing: .08em; text-transform: uppercase; color: var(--pf-muted); }}
.pf-card-title {{ display: block; margin: 0; font: 600 1.2rem/1.25 var(--pf-heading); letter-spacing: -0.01em; color: var(--pf-ink); }}
.pf-card-body {{ display: block; margin: 0; color: var(--pf-ink-2); font-size: .95rem; line-height: 1.6; }}
.pf-card-footer {{
  display: flex; align-items: center; justify-content: space-between; gap: .5rem;
  margin-top: auto; padding-top: .9rem; border-top: 1px solid var(--pf-border);
  font-size: .85rem; color: var(--pf-muted);
}}
.pf-card-arrow {{ transition: transform var(--pf-ease); }}
.pf-card-body.pf-clamp {{
  display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; overflow: hidden;
}}
/* Card grid: a keyed st.container (card_grid) whose children are choice_card()s.
   3 equal columns, 2 when the grid is under 960px wide, 1 under 640px. Container queries
   measure the space the grid really has (the open sidebar counts); browsers without them
   fall back to window-width media queries. grid-auto-rows: 1fr gives every card the same
   height, and fixed columns keep a short last row left-aligned at the same width. */
[class*="st-key-pfgridwrap-"] {{ container-type: inline-size; }}
[class*="st-key-pfgrid-"] {{
  display: grid !important; grid-template-columns: repeat(3, minmax(0, 1fr)); grid-auto-rows: 1fr;
  gap: 1.5rem !important; align-items: stretch;
}}
@container (max-width: 960px) {{ [class*="st-key-pfgrid-"] {{ grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1.25rem !important; }} }}
@container (max-width: 640px) {{ [class*="st-key-pfgrid-"] {{ grid-template-columns: minmax(0, 1fr); gap: 1rem !important; }} }}
@supports not (container-type: inline-size) {{
  @media (max-width: 1200px) {{ [class*="st-key-pfgrid-"] {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
  @media (max-width: 640px) {{ [class*="st-key-pfgrid-"] {{ grid-template-columns: minmax(0, 1fr); }} }}
}}
[class*="st-key-pfgrid-"] > * {{ width: auto !important; min-width: 0; height: 100%; }}
[class*="st-key-pfgrid-"] [class*="st-key-pfpick-"] {{ height: 100%; }}
[class*="st-key-pfgrid-"] [class*="st-key-pfpick-"] > [data-testid="stElementContainer"]:first-child,
[class*="st-key-pfgrid-"] [class*="st-key-pfpick-"] > [data-testid="stElementContainer"]:first-child > *,
[class*="st-key-pfgrid-"] [class*="st-key-pfpick-"] [data-testid="stMarkdownContainer"],
[class*="st-key-pfgrid-"] [class*="st-key-pfpick-"] [data-testid="stMarkdownContainer"] > * {{ height: 100%; }}
[class*="st-key-pfgrid-"] .pf-card {{ padding: 1.75rem; gap: .85rem; }}
[class*="st-key-pfgrid-"] .pf-card-title {{ font-size: 1.15rem; }}
[class*="st-key-pfgrid-"] .pf-card-body.pf-clamp {{ min-height: calc(3 * 1.6em); }}  /* reserve 3 lines */
[class*="st-key-pfgrid-"] .pf-card-footer > span:first-child {{ min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.pf-grid-count {{ margin: 0 0 1rem; font: .85rem/1.4 var(--pf-body); color: var(--pf-muted); }}

/* ---- Light/dark toggle (theme_toggle): fixed top-right on every page ---- */
.st-key-pf-theme-toggle {{ position: fixed; top: .9rem; right: 1.25rem; z-index: 999990; width: auto !important; }}
.st-key-pf-theme-toggle button {{ min-height: 2.25rem; padding: .35rem .85rem !important; font-size: .8rem; }}
.st-key-pf-theme-toggle + div iframe, iframe[height="0"] {{ display: none; }}

/* ---- Page header: back controls + breadcrumb (page_header) ---- */
[class*="st-key-pfhead-"] {{ gap: .75rem !important; margin-bottom: .5rem; }}
[class*="st-key-pfhead-"] [data-testid="stHorizontalBlock"] {{ gap: .5rem !important; flex-wrap: wrap; }}
[class*="st-key-pfhead-"] [data-testid="stColumn"] {{ width: auto !important; flex: 0 0 auto !important; min-width: 0; }}
[class*="st-key-pfback"] button {{ min-height: 2.5rem; padding: .45rem 1rem !important; }}

/* ---- Clickable cards: a card with an invisible Streamlit button over it ---- */
[class*="st-key-pfpick-"] {{ position: relative; gap: 0 !important; }}
[class*="st-key-pfpick-"] [data-testid="stElementContainer"]:has([data-testid="stButton"]) {{
  position: absolute; inset: 0; z-index: 2; margin: 0;
}}
[class*="st-key-pfpick-"] [data-testid="stButton"],
[class*="st-key-pfpick-"] [data-testid="stButton"] button {{
  width: 100%; height: 100%; min-height: 100%; opacity: 0; cursor: pointer;
}}
[class*="st-key-pfpick-"] .pf-card {{ transition: border-color var(--pf-ease), background var(--pf-ease), transform var(--pf-ease); }}
[class*="st-key-pfpick-"]:hover .pf-card {{ border-color: var(--pf-ink); background: var(--pf-surface-2); transform: translateY(-2px); }}
@media (prefers-reduced-motion: reduce) {{ [class*="st-key-pfpick-"]:hover .pf-card, a.pf-card:hover {{ transform: none; }} }}
[class*="st-key-pfpick-"]:hover .pf-card-icon {{ border-color: var(--pf-ink); }}
[class*="st-key-pfpick-"]:hover .pf-card-arrow {{ transform: translateX(3px); color: var(--pf-ink); }}
[class*="st-key-pfpick-"]:has(button:focus-visible) .pf-card {{ outline: 2px solid var(--pf-ink); outline-offset: 2px; }}

/* ---- Facts: icon, label, value; unconfirmed values are muted ---- */
.pf-facts {{ display: flex; flex-direction: column; gap: .55rem; margin-top: .25rem; }}
.pf-fact {{ display: flex; align-items: baseline; gap: .6rem; font-size: .9rem; line-height: 1.45; }}
.pf-fact .pf-icon {{ flex: none; align-self: center; color: var(--pf-muted); }}
.pf-fact-label {{ flex: none; min-width: 7.5rem; color: var(--pf-muted); }}
.pf-fact-value {{ color: var(--pf-ink); }}
.pf-fact-value.pf-unknown {{ color: var(--pf-muted); }}
.pf-fact-value .pf-badge {{ margin-left: .4rem; vertical-align: 1px; }}

/* ---- Breadcrumb ---- */
.pf-crumbs {{ display: flex; flex-wrap: wrap; align-items: center; gap: .35rem; font-size: .9rem; color: var(--pf-muted); }}
.pf-crumbs .pf-crumb-current {{ color: var(--pf-ink); font-weight: 500; }}

/* ---- Role card: a short task list under a quiet label ---- */
.pf-day {{ display: flex; flex-direction: column; gap: .4rem; margin-top: .35rem; padding-top: .9rem;
  border-top: 1px solid var(--pf-border); }}
.pf-day-title {{ display: flex; align-items: center; gap: .45rem; font: 500 .7rem/1 var(--pf-body);
  letter-spacing: .08em; text-transform: uppercase; color: var(--pf-muted); margin-bottom: .2rem; }}
.pf-day-item {{ display: flex; gap: .6rem; font-size: .9rem; line-height: 1.5; color: var(--pf-ink-2); }}
/* ---- Chip groups: labelled clusters (Core / Tools / Soft ...) ---- */
.pf-groups {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1.5rem 2rem; }}
.pf-group-title {{ font: 500 .7rem/1 var(--pf-body); letter-spacing: .08em; text-transform: uppercase;
  color: var(--pf-muted); margin-bottom: .7rem; }}
.pf-group .pf-chips {{ gap: .4rem; }}
.pf-day-item::before {{ content: ""; flex: none; width: 5px; height: 5px; margin-top: .55em;
  border-radius: 50%; background: var(--pf-ink); }}
a.pf-card:hover .pf-card-arrow {{ transform: translateX(3px); color: var(--pf-ink); }}

.pf-stat {{
  padding: 1.25rem 1.5rem; background: var(--pf-surface);
  border: 1px solid var(--pf-border); border-radius: var(--pf-radius-lg);
}}
.pf-stat-label {{
  display: flex; align-items: center; gap: .45rem;
  font-size: .82rem; color: var(--pf-muted); font-weight: 500;
}}
.pf-stat-value {{
  margin-top: .6rem; font: 600 1.75rem/1.1 var(--pf-mono); letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums; color: var(--pf-ink);
}}
.pf-stat-meta {{ display: flex; align-items: center; gap: .6rem; margin-top: .6rem; font-size: .8rem; color: var(--pf-muted); }}
.pf-delta {{
  display: inline-flex; align-items: center; gap: .2rem; padding: .15rem .45rem;
  border: 1px solid var(--pf-border); border-radius: 999px;
  font: 500 .75rem/1.2 var(--pf-mono); color: var(--pf-ink);
}}
.pf-delta.pf-down {{ color: var(--pf-muted); border-style: dashed; }}

.pf-badge {{
  display: inline-flex; align-items: center; gap: .3rem; padding: .2rem .55rem;
  border: 1px solid var(--pf-ink); border-radius: 999px;
  font: 500 .72rem/1.2 var(--pf-body); color: var(--pf-ink); white-space: nowrap;
}}
.pf-badge.pf-solid {{ background: var(--pf-ink); color: var(--pf-surface); }}
.pf-badge.pf-muted {{ border-color: var(--pf-border-strong); border-style: dashed; color: var(--pf-muted); }}
.pf-badges {{ display: flex; flex-wrap: wrap; gap: .5rem; margin-bottom: .5rem; }}

.pf-chips {{ display: flex; flex-wrap: wrap; gap: .5rem; }}
.pf-chip {{
  padding: .4rem .85rem; border: 1px solid var(--pf-border); border-radius: 999px;
  font-size: .9rem; color: var(--pf-ink); background: var(--pf-surface);
}}

.pf-steps {{ list-style: none; margin: 0; padding: 0; }}
.pf-steps-title {{ display: flex; align-items: center; gap: .5rem; margin-bottom: 1rem;
  font: 500 .72rem/1 var(--pf-body); letter-spacing: .08em; text-transform: uppercase; color: var(--pf-muted); }}
.pf-step {{ position: relative; display: flex; gap: 1rem; padding-bottom: 1.25rem; }}
.pf-step:last-child {{ padding-bottom: 0; }}
.pf-step::before {{
  content: ""; position: absolute; left: 13px; top: 28px; bottom: 0; width: 1px; background: var(--pf-border);
}}
.pf-step:last-child::before {{ display: none; }}
.pf-step-num {{
  flex: 0 0 28px; height: 28px; display: inline-flex; align-items: center; justify-content: center;
  border: 1px solid var(--pf-ink); border-radius: 999px; background: var(--pf-surface);
  font: 500 .75rem/1 var(--pf-mono); color: var(--pf-ink);
}}
.pf-step:last-child .pf-step-num {{ background: var(--pf-ink); color: var(--pf-surface); }}
.pf-step-label {{ padding-top: .2rem; font-size: .95rem; color: var(--pf-ink); }}

/* ---- Info badge: dashed badge + (i) that opens a short note (info_badge_html) ---- */
.pf-info {{ margin-top: .75rem; }}
.pf-info summary {{ display: inline-flex; align-items: center; gap: .35rem; list-style: none; cursor: pointer;
  min-height: 2rem; border-radius: 999px; }}
.pf-info summary::-webkit-details-marker {{ display: none; }}
.pf-info-icon {{ display: inline-flex; color: var(--pf-muted); transition: color var(--pf-ease); }}
.pf-info summary:hover .pf-info-icon, .pf-info[open] .pf-info-icon {{ color: var(--pf-ink); }}
.pf-info summary:hover .pf-badge {{ border-color: var(--pf-ink); color: var(--pf-ink); }}
.pf-info summary:focus-visible {{ outline: 2px solid var(--pf-ink); outline-offset: 2px; }}
.pf-info-note {{ margin: .5rem 0 0; padding: .6rem .75rem; border: 1px solid var(--pf-border); border-radius: var(--pf-radius);
  background: var(--pf-surface-2); font-size: .8rem; line-height: 1.5; color: var(--pf-ink-2); }}
.pf-stat-line {{ margin-top: .45rem; font-size: .78rem; color: var(--pf-muted); }}

.pf-note {{ font-size: .82rem; color: var(--pf-muted); line-height: 1.6; }}
.pf-stat-word {{ font-family: var(--pf-heading) !important; font-weight: 600; font-size: 1.6rem; letter-spacing: -0.02em; }}

.pf-ranges {{ display: flex; flex-direction: column; gap: 1.25rem; margin-bottom: .75rem; }}
.pf-range-head {{ display: flex; justify-content: space-between; align-items: baseline; gap: 1rem; margin-bottom: .5rem; }}
.pf-range-label {{ font-size: .95rem; color: var(--pf-ink); }}
.pf-range-value {{ font: 500 .9rem/1.2 var(--pf-mono); color: var(--pf-ink); white-space: nowrap; }}
.pf-range-track {{ position: relative; height: 8px; border-radius: 4px; background: var(--pf-surface-3); }}
.pf-range-fill {{ position: absolute; top: 0; bottom: 0; border-radius: 4px; background: var(--pf-ink); }}
.pf-range.pf-secondary .pf-range-fill {{ background: var(--pf-subtle); }}
.pf-range-scale {{ display: flex; justify-content: space-between; margin-top: .35rem;
  font: .72rem/1 var(--pf-mono); color: var(--pf-muted); }}

/* ---- Phones ---- */
@media (max-width: 640px) {{
  .block-container, [data-testid="stMainBlockContainer"] {{ padding: 2.5rem 1.25rem 5rem; }}
  [data-testid="stVerticalBlock"] {{ gap: 1rem; }}
  h1 {{ font-size: 1.9rem !important; }}
  .pf-section {{ margin: 1rem 0 1.25rem; }}
  .pf-section.pf-divider {{ padding-top: 1.75rem; }}
  .pf-section-title {{ font-size: 1.4rem; }}
  .pf-card, .pf-stat {{ padding: 1.15rem 1.25rem; }}
  .pf-stat-value {{ font-size: 1.5rem; }}
}}

/* ---- Chat ---- */
[data-testid="stChatMessage"] {{ background: transparent !important; padding: 1rem 0; gap: 1rem; }}
[data-testid="stChatMessageAvatarUser"], [data-testid="stChatMessageAvatarAssistant"],
[data-testid="stChatMessageAvatarCustom"] {{
  background: var(--pf-surface) !important; color: var(--pf-ink) !important;
  border: 1px solid var(--pf-border); border-radius: 999px;
}}
[data-testid="stBottom"] > div, [data-testid="stBottomBlockContainer"] {{ background: var(--pf-surface) !important; }}
[data-testid="stChatInput"] {{
  border: 1px solid var(--pf-border) !important; border-radius: var(--pf-radius-lg) !important;
  background: var(--pf-surface) !important; transition: border-color var(--pf-ease);
}}
[data-testid="stChatInput"] > div {{ background: var(--pf-surface) !important; border: 0 !important; }}
[data-testid="stChatInput"]:hover {{ border-color: var(--pf-border-strong) !important; }}
[data-testid="stChatInput"]:focus-within {{ border-color: var(--pf-ink) !important; }}
[data-testid="stChatInputSubmitButton"] {{ color: var(--pf-ink) !important; }}

.pf-sources {{ margin-top: 1rem; padding-top: .9rem; border-top: 1px solid var(--pf-border); }}
.pf-sources-title {{ font: 500 .7rem/1 var(--pf-body); letter-spacing: .08em; text-transform: uppercase;
  color: var(--pf-muted); margin-bottom: .6rem; }}
.pf-source {{ display: flex; align-items: center; flex-wrap: wrap; gap: .5rem; padding: .3rem 0; font-size: .88rem; }}
.pf-source a {{ color: var(--pf-ink); }}
.pf-source-num {{ font: 500 .72rem/1 var(--pf-mono); color: var(--pf-muted); min-width: 1.2rem; }}
</style>
"""


def apply_theme() -> None:
    """Inject the global CSS. Call once near the top of every page."""
    st.html(_css(_theme_type()))


def _theme_type() -> str | None:
    """Streamlit's active theme for this visitor: "light", "dark", or None if not reported yet."""
    try:
        t = getattr(st.context.theme, "type", None)
    except Exception:  # outside a Streamlit run
        return None
    return t if t in ("light", "dark") else None


def theme_toggle(page_paths: list[str]) -> None:
    """A small fixed button that switches between light and dark mode.

    Streamlit can't change its theme from Python, but it remembers a visitor's
    choice in the browser (localStorage key ``stActiveTheme-<path>-v2``, one per
    URL path) and applies it on load. The button stores the opposite of the
    current mode for every page path and reloads, so Streamlit's own widgets
    switch too. The reload starts a fresh session, like opening the page anew.
    """
    dark = _theme_type() == "dark"
    target = "Light" if dark else "Dark"
    with st.container(key="pf-theme-toggle"):
        clicked = st.button("Light mode" if dark else "Dark mode", key="pf-theme-btn")
    if clicked:
        import json

        import streamlit.components.v1 as components
        paths = json.dumps(sorted({"/" + p.strip("/") for p in page_paths} | {"/"}))
        components.html(
            "<script>"
            "const w = window.parent;"
            f"const paths = new Set({paths}); paths.add(w.location.pathname);"
            f"for (const p of paths) w.localStorage.setItem('stActiveTheme-' + p + '-v2', JSON.stringify('{target}'));"
            "w.location.reload();"
            "</script>",
            height=0,
        )


def setup_page(
    title: str | None = None,
    icon_emoji: str = "🧭",
    layout: Literal["wide", "centered"] = "wide",
) -> None:
    """Page config + theme in one call. Called once, in app.py.

    Leave `title` unset there so each st.Page's own title names the browser tab.
    """
    config = {"page_icon": icon_emoji, "layout": layout}
    if title:
        config["page_title"] = title
    st.set_page_config(**config)
    apply_theme()


# ---------------------------------------------------------------------------
# Components
# ---------------------------------------------------------------------------

_MARKDOWN_CHARS = str.maketrans({"*": "&#42;", "_": "&#95;", "`": "&#96;", "~": "&#126;"})


def _esc(text: str, quote: bool = True) -> str:
    """HTML-escape text for _render(), and neutralise Markdown emphasis characters.

    Component HTML goes through st.markdown, so a plain "*" or "_" in text
    (e.g. "O*NET ... O*NET") would otherwise turn into italics and split the
    surrounding HTML. Entities render as the same characters.
    """
    return html.escape(text, quote=quote).translate(_MARKDOWN_CHARS)


def _render(markup: str) -> None:
    # Collapse whitespace so Markdown never treats indented HTML as a code block.
    st.markdown(" ".join(markup.split()), unsafe_allow_html=True)


def section_title_html(
    title: str,
    subtitle: str | None = None,
    eyebrow: str | None = None,
    icon_name: str | None = None,
    divider: bool = False,
) -> str:
    e = _esc
    eyebrow_html = ""
    if eyebrow or icon_name:
        eyebrow_html = (
            f'<div class="pf-eyebrow">{icon(icon_name, 14) if icon_name else ""}'
            f'{e(eyebrow or "")}</div>'
        )
    sub = f'<p class="pf-section-subtitle">{e(subtitle)}</p>' if subtitle else ""
    cls = "pf-section pf-divider" if divider else "pf-section"
    return f'<div class="{cls}">{eyebrow_html}<h2 class="pf-section-title">{e(title)}</h2>{sub}</div>'


def section_title(
    title: str,
    subtitle: str | None = None,
    eyebrow: str | None = None,
    icon_name: str | None = None,
    divider: bool = False,
) -> None:
    """Serif section heading with optional eyebrow label, icon and subtitle.

    `divider=True` adds a 1px rule and extra space above, to separate sections.
    """
    _render(section_title_html(title, subtitle, eyebrow, icon_name, divider))


def card_html(
    title: str,
    body: str = "",
    icon_name: str | None = None,
    eyebrow: str | None = None,
    footer: str | None = None,
    href: str | None = None,
    clamp: bool = False,
    arrow: bool = False,
    extra_html: str = "",
) -> str:
    # Only inline <span>s inside the card: Streamlit's Markdown parser splits
    # an <a> that contains block elements (div, h3, p) into several pieces.
    e = _esc
    parts = []
    if icon_name:
        parts.append(f'<span class="pf-card-icon">{icon(icon_name, 20)}</span>')
    if eyebrow:
        parts.append(f'<span class="pf-card-eyebrow">{e(eyebrow)}</span>')
    parts.append(f'<span class="pf-card-title" role="heading" aria-level="3">{e(title)}</span>')
    if body:
        cls = "pf-card-body pf-clamp" if clamp else "pf-card-body"
        parts.append(f'<span class="{cls}">{e(body)}</span>')
    if extra_html:  # trusted markup built from escaped parts, e.g. fact_html()
        parts.append(extra_html)
    if footer or href or arrow:
        arrow_html = f'<span class="pf-card-arrow">{icon("arrow-right", 16)}</span>' if href or arrow else ""
        parts.append(f'<span class="pf-card-footer"><span>{e(footer or "")}</span>{arrow_html}</span>')
    inner = "".join(parts)
    if href:
        # Other sites open in a new tab; in-app links replace the page.
        external = href.startswith(("http://", "https://"))
        target = 'target="_blank" rel="noopener noreferrer"' if external else 'target="_self"'
        return f'<a class="pf-card" href="{e(href, quote=True)}" {target}>{inner}</a>'
    return f'<span class="pf-card">{inner}</span>'


def card_grid(key: str):
    """A responsive grid for choice_card()s. Use as ``with card_grid("explore"): ...``.

    Three equal columns, two when the grid is under 960px wide and one under
    640px (container queries, so the open sidebar counts). Every card is the
    same height, and a short last row stays left-aligned at the same width.
    Pass ``clamp=True`` to choice_card() to cut bodies to three lines.
    """
    outer = st.container(key=f"pfgridwrap-{key}")
    return outer.container(key=f"pfgrid-{key}")


def page_header(trail: list[str], back: str | None = None, key: str = "page",
                actions: tuple[str, ...] = ()) -> str | None:
    """Back controls and a breadcrumb at the top of a sub-page.

    Always offers Home (switches to the Home page). ``back`` (e.g. "Back to
    Explore") and ``actions`` (e.g. "Start over") add in-page buttons; the
    function returns the label clicked on this run, or None, so the page
    decides what each one does. The breadcrumb is plain text, not links.
    """
    labels = ([back] if back else []) + list(actions)
    clicked = None
    with st.container(key=f"pfhead-{key}"):
        cols = st.columns(len(labels) + 1, gap="small")
        for i, (col, label) in enumerate(zip(cols, labels)):
            with col:
                arrow = "← " if i == 0 and back else ""
                if st.button(f"{arrow}{label}", key=f"pfback-{key}-{i}"):
                    clicked = label
        with cols[-1]:
            if st.button("← Back to Home" if not labels else "Home", key=f"pfbackhome-{key}",
                         type="tertiary" if labels else "secondary"):
                st.switch_page("views/home.py")
        breadcrumb(trail)
    return clicked


def choice_card(
    key: str,
    title: str,
    body: str = "",
    icon_name: str | None = None,
    footer: str | None = None,
    clamp: bool = False,
) -> bool:
    """A whole card that acts as a button. Returns True on the run it was clicked.

    The card is drawn as usual and an invisible Streamlit button is stretched
    over it, so a click reruns the script (keeping session state) instead of
    loading a new page the way a link does. Keyboard users can Tab to it;
    focus shows as an outline. ``key`` must be unique on the page.
    """
    with st.container(key=f"pfpick-{key}"):
        _render(card_html(title, body, icon_name=icon_name, footer=footer, arrow=True, clamp=clamp))
        return st.button(title, key=f"pfpick-btn-{key}", width="stretch")


def not_verified_badge_html() -> str:
    """The dashed 'Not verified' badge shown next to an unconfirmed value."""
    return badge_html("Not verified", "muted", "circle-alert")


def fact_html(icon_name: str, label: str, value: str | None, missing: str = "Check official site") -> str:
    """One fact row (icon, label, value). A None value shows ``missing`` plus a 'Not verified' badge."""
    if value is None:
        val = f'<span class="pf-fact-value pf-unknown">{_esc(missing)}{not_verified_badge_html()}</span>'
    else:
        val = f'<span class="pf-fact-value">{_esc(value)}</span>'
    return f'<span class="pf-fact">{icon(icon_name, 15)}<span class="pf-fact-label">{_esc(label)}</span>{val}</span>'


def facts(rows: list[str]) -> None:
    """Render fact_html() rows as one block."""
    _render(f'<span class="pf-facts">{"".join(rows)}</span>')


def day_list_html(title: str, items: list[str], icon_name: str = "clock") -> str:
    """A labelled short list (e.g. 'A day in this role'), for card_html(extra_html=...)."""
    rows = "".join(f'<span class="pf-day-item">{_esc(i)}</span>' for i in items)
    return f'<span class="pf-day"><span class="pf-day-title">{icon(icon_name, 13)}{_esc(title)}</span>{rows}</span>'


def chip_groups(groups: list[tuple[str, list[str] | None]], missing: str = "Not verified") -> None:
    """Labelled chip clusters side by side, e.g. [("Core", [...]), ("Tools", [...])].

    A group whose items are None shows a 'Not verified' badge instead of chips.
    """
    cells = []
    for label, items in groups:
        body = (f'<div class="pf-chips">{"".join(f"<span class=pf-chip>{_esc(str(i))}</span>" for i in items)}</div>'
                if items else badge_html(missing, "muted", "circle-alert"))
        cells.append(f'<div class="pf-group"><div class="pf-group-title">{_esc(label)}</div>{body}</div>')
    _render(f'<div class="pf-groups">{"".join(cells)}</div>')


def breadcrumb(items: list[str]) -> None:
    """A quiet trail like 'Programmes > AI/Machine Learning > Germany'. The last item is current."""
    sep = icon("chevron-right", 14)
    parts = [f'<span class="pf-crumb{" pf-crumb-current" if i == len(items) - 1 else ""}">{_esc(t)}</span>'
             for i, t in enumerate(items)]
    _render(f'<nav class="pf-crumbs" aria-label="Breadcrumb">{sep.join(parts)}</nav>')


def card(
    title: str,
    body: str = "",
    icon_name: str | None = None,
    eyebrow: str | None = None,
    footer: str | None = None,
    href: str | None = None,
) -> None:
    """A bordered content card. All text is escaped (plain text only).

    With `href` the whole card becomes a link and shows an arrow in the footer.
    Place several in `st.columns(...)` for a grid.
    """
    _render(card_html(title, body, icon_name, eyebrow, footer, href))


def stat_html(
    label: str,
    value: str | int | float,
    delta: str | None = None,
    caption: str | None = None,
    icon_name: str | None = None,
    direction: Literal["auto", "up", "down", "flat"] = "auto",
    extra_html: str = "",
) -> str:
    e = _esc
    if direction == "auto" and delta:
        d = delta.strip()
        direction = "down" if d.startswith(("-", "−")) else "flat" if d.lstrip("+").startswith("0") else "up"
    label_icon = icon(icon_name, 15) if icon_name else ""
    # A word value ("Rising") gets the word style: slightly smaller than a number.
    value_cls = "pf-stat-value" if any(ch.isdigit() for ch in str(value)) else "pf-stat-value pf-stat-word"
    meta = []
    if delta:
        arrow = {"up": "arrow-up-right", "down": "arrow-down-right", "flat": "minus"}[direction]
        cls = "pf-delta pf-down" if direction == "down" else "pf-delta"
        aria = {"up": "increase", "down": "decrease", "flat": "no change"}[direction]
        meta.append(f'<span class="{cls}">{icon(arrow, 12, 2, label=aria)}{e(delta)}</span>')
    if caption:
        meta.append(f"<span>{e(caption)}</span>")
    meta_html = f'<div class="pf-stat-meta">{"".join(meta)}</div>' if meta else ""
    return (
        f'<div class="pf-stat"><div class="pf-stat-label">{label_icon}{e(label)}</div>'
        f'<div class="{value_cls}">{e(str(value))}</div>{meta_html}{extra_html}</div>'
    )


def stat(
    label: str,
    value: str | int | float,
    delta: str | None = None,
    caption: str | None = None,
    icon_name: str | None = None,
    direction: Literal["auto", "up", "down", "flat"] = "auto",
    extra_html: str = "",
) -> None:
    """A KPI tile: label, big monospace value, optional delta pill and caption.

    ``extra_html`` (trusted markup built from escaped parts, e.g. info_badge_html())
    is added at the bottom of the tile.

    No red/green: direction is shown by the arrow icon (and a dashed pill for
    decreases), so it reads without colour. `direction="auto"` infers it from
    the delta's sign.
    """
    _render(stat_html(label, value, delta, caption, icon_name, direction, extra_html))


def badge_html(
    text: str,
    variant: Literal["outline", "solid", "muted"] = "outline",
    icon_name: str | None = None,
) -> str:
    """A small pill label. `solid` for emphasis, `muted` (dashed) for caveats."""
    cls = {"outline": "pf-badge", "solid": "pf-badge pf-solid", "muted": "pf-badge pf-muted"}[variant]
    ico = icon(icon_name, 12, 2) if icon_name else ""
    return f'<span class="{cls}">{ico}{_esc(text)}</span>'


def source_badge_html(verified: bool | int, unverified_label: str = "Estimate · unverified") -> str:
    """'Verified' (solid outline) or an unverified label (dashed) for a record's source.

    The default suits estimates; pass e.g. "Unverified · some figures missing"
    for a sourced record with gaps.
    """
    if verified:
        return badge_html("Verified source", "outline", "badge-check")
    return badge_html(unverified_label, "muted", "circle-alert")


def info_badge_html(label: str, note_text: str) -> str:
    """A dashed badge with an info icon; tapping it opens ``note_text`` below.

    Plain HTML <details>, so it opens without a page rerun and works by
    keyboard (Tab, then Enter). Use it for "what is missing and why".
    """
    return (f'<details class="pf-info"><summary>{badge_html(label, "muted", "circle-alert")}'
            f'<span class="pf-info-icon" aria-label="More about this">{icon("info", 14)}</span></summary>'
            f'<p class="pf-info-note">{_esc(note_text)}</p></details>')


def stat_line_html(text: str, url: str | None = None, suffix: str = "") -> str:
    """A small secondary line inside a stat tile, e.g. 'United States: Rising'.

    With ``url`` the text becomes an external link (new tab); ``suffix`` is plain text after it.
    """
    body = _esc(text)
    if url:
        body = (f'<a href="{_esc(url, quote=True)}" target="_blank" rel="noopener noreferrer">{body} '
                f'{icon("external-link", 11)}</a>')
    return f'<div class="pf-stat-line">{body}{_esc(suffix)}</div>'


def badges(*badge_markup: str) -> None:
    """Render several badge_html() strings in one wrapping row."""
    _render(f'<div class="pf-badges">{"".join(badge_markup)}</div>')


def chips(items: list[str]) -> None:
    """A wrapping row of plain-text chips, e.g. a list of skills."""
    inner = "".join(f'<span class="pf-chip">{_esc(str(i))}</span>' for i in items)
    _render(f'<div class="pf-chips">{inner}</div>')


def steps_html(stages: list[str], title: str | None = None, icon_name: str | None = None) -> str:
    head = ""
    if title:
        head = f'<div class="pf-steps-title">{icon(icon_name, 14) if icon_name else ""}{_esc(title)}</div>'
    items = "".join(
        f'<li class="pf-step"><span class="pf-step-num">{n}</span>'
        f'<span class="pf-step-label">{_esc(s)}</span></li>'
        for n, s in enumerate(stages, start=1)
    )
    return f'<div>{head}<ol class="pf-steps">{items}</ol></div>'


def steps(stages: list[str], title: str | None = None, icon_name: str | None = None) -> None:
    """A numbered vertical roadmap. The last stage (the goal) is filled in."""
    _render(steps_html(stages, title, icon_name))


def note(text: str) -> None:
    """Small muted footnote text, for sources and caveats."""
    _render(f'<p class="pf-note">{_esc(text)}</p>')


def range_bars(rows: list[tuple[str, float, float]], fmt=lambda v: f"{v:g}", scale_label=None) -> None:
    """Low-to-high ranges on one shared scale, e.g. pay ranges. Responsive HTML.

    ``rows`` is ``[(label, low, high), ...]``; the first row is drawn in ink,
    the rest in grey. ``fmt`` formats a number for display. The scale runs
    from 0 to the largest ``high``; ``scale_label`` (e.g. "lakh / year")
    is shown at its right end.
    """
    if not rows:
        return
    top = max(hi for _, _, hi in rows) or 1
    parts = []
    for i, (label, lo, hi) in enumerate(rows):
        left, width = 100 * lo / top, max(100 * (hi - lo) / top, 1.5)
        value = f"{fmt(lo)} – {fmt(hi)}"
        parts.append(
            f'<div class="pf-range{"" if i == 0 else " pf-secondary"}" role="img" '
            f'aria-label="{_esc(label, quote=True)}: {_esc(value, quote=True)}">'
            f'<div class="pf-range-head"><span class="pf-range-label">{_esc(label)}</span>'
            f'<span class="pf-range-value">{_esc(value)}</span></div>'
            f'<div class="pf-range-track"><span class="pf-range-fill" style="left:{left:.1f}%;width:{width:.1f}%"></span></div>'
            f'</div>'
        )
    scale = (f'<div class="pf-range-scale"><span>{_esc(fmt(0))}</span>'
             f'<span>{_esc(fmt(top))}{" " + _esc(scale_label) if scale_label else ""}</span></div>')
    _render(f'<div class="pf-ranges">{"".join(parts)}{scale}</div>')


# ---------------------------------------------------------------------------
# Plotly
# ---------------------------------------------------------------------------

def _plotly_template(c: dict = COLORS, series: list[str] = SERIES) -> go.layout.Template:
    # No gridlines: one baseline on x, unlined y with a few ticks. Values that
    # matter are labelled directly (end labels, text on bars) instead.
    axis = dict(
        showgrid=False, zeroline=False, automargin=True,
        showline=True, linecolor=c["border_strong"], linewidth=1, ticks="",
        tickfont=dict(family=FONTS["mono"], size=11, color=c["muted"]),
        title=dict(font=dict(family=FONTS["body"], size=12, color=c["muted"]), standoff=12),
    )
    t = go.layout.Template()
    t.layout = go.Layout(
        font=dict(family=FONTS["body"], size=13, color=c["ink"]),
        title=dict(font=dict(family=FONTS["heading"], size=22, color=c["ink"]),
                   x=0, xanchor="left", xref="paper", y=1, yanchor="top", yref="container", pad=dict(t=4)),
        paper_bgcolor=c["surface"], plot_bgcolor=c["surface"],
        colorway=series,
        xaxis=axis, yaxis={**axis, "showline": False, "nticks": 4},
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0,
                    font=dict(size=12, color=c["ink_2"]), bgcolor="rgba(0,0,0,0)"),
        hoverlabel=dict(bgcolor=c["surface"], bordercolor=c["ink"],
                        font=dict(family=FONTS["mono"], size=12, color=c["ink"])),
        hovermode="x unified",
        margin=dict(l=8, r=8, t=16, b=8),  # plotly_chart() adds room for a title/legend
        bargap=0.35,
        barcornerradius=4,
    )
    t.data.scatter = [
        go.Scatter(line=dict(width=2, dash=SERIES_DASH[i], color=series[i]),
                   marker=dict(size=8, symbol=SERIES_SYMBOL[i], color=series[i],
                               line=dict(width=2, color=c["surface"])))
        for i in range(len(series))
    ]
    t.data.bar = [
        go.Bar(marker=dict(color=series[i], line=dict(width=2, color=c["surface"])))
        for i in range(len(series))
    ]
    return t


pio.templates["pathfinder"] = _plotly_template()
pio.templates["pathfinder-dark"] = _plotly_template(COLORS_DARK, SERIES_DARK)
pio.templates.default = "pathfinder"


def is_dark() -> bool:
    """True when Streamlit reports a dark theme for this visitor (it follows the device setting)."""
    try:
        return getattr(st.context.theme, "type", None) == "dark"
    except Exception:  # outside a Streamlit run, e.g. in tests
        return False


def palette() -> dict:
    """The colour tokens for the current theme: COLORS or COLORS_DARK."""
    return COLORS_DARK if is_dark() else COLORS


MAX_SERIES = len(SERIES)
_log = logging.getLogger("pathfinder.theme")


def _series_traces(fig: go.Figure) -> list:
    return [t for t in fig.data if t.name and t.showlegend is not False]


def _apply_highlight(fig: go.Figure, name: str, c: dict = COLORS) -> None:
    """One series in full ink; every other series recedes to pale grey."""
    names = [t.name for t in _series_traces(fig)]
    if name not in names:
        raise ValueError(f"highlight={name!r} is not a series in this chart: {names}")
    for t in fig.data:
        focus = t.name == name
        color = c["ink"] if focus else c["border_strong"]
        if t.type == "scatter":
            t.update(line=dict(color=color, width=2.5 if focus else 1.5, dash="solid"),
                     marker=dict(color=color, symbol="circle", size=8 if focus else 6))
        elif t.type == "bar":
            t.update(marker_color=color)
    # draw the highlighted series on top
    fig.data = [t for t in fig.data if t.name != name] + [t for t in fig.data if t.name == name]


def _add_end_labels(fig: go.Figure, highlight: str | None, c: dict = COLORS) -> None:
    """Name each line just above its last point, inside the plot.

    Inside rather than in a right margin, so narrow (mobile) charts keep
    their full width for the data.
    """
    for t in _series_traces(fig):
        if t.type != "scatter" or "lines" not in (t.mode or "lines") or t.x is None or t.y is None:
            continue
        points = [(x, y) for x, y in zip(t.x, t.y) if y is not None]
        if not points:
            continue
        x, y = points[-1]
        muted = highlight is not None and t.name != highlight
        fig.add_annotation(
            x=x, y=y, text=html.escape(str(t.name)), showarrow=False,
            xanchor="right", yanchor="bottom", yshift=6, bgcolor=c["surface"], opacity=0.92,
            font=dict(size=12, color=c["muted"] if muted else c["ink_2"]),
        )


def plotly_chart(
    fig: go.Figure,
    height: int | None = 360,
    highlight: str | None = None,
    end_labels: bool = True,
    **kwargs,
) -> None:
    """Render a Plotly figure in the Pathfinder style.

    Use this instead of st.plotly_chart: Streamlit's own chart theme would
    otherwise override the template.

    Greys are harder to tell apart than colours, so:
    - `end_labels` (default on) names each line at its last point.
    - Up to 4 series get distinct grey + dash + marker from the template.
    - For more than 4, pass `highlight="Series name"`: that series is drawn
      in black and the rest recede to pale grey. Without it, a warning is
      logged, because 5+ grey series can't be told apart reliably.
    """
    n = len(_series_traces(fig))
    c = palette()
    if is_dark():
        fig.update_layout(template="pathfinder-dark")
    if highlight:
        _apply_highlight(fig, highlight, c)
        if end_labels or n > MAX_SERIES:
            fig.update_layout(showlegend=False)  # end labels name every line; a legend repeats them
    elif n > MAX_SERIES:
        _log.warning(
            "Chart has %d series but the monochrome palette distinguishes %d. "
            "Pass highlight=<name>, fold the rest into 'Other', or split into small multiples.",
            n, MAX_SERIES,
        )
    if end_labels:
        _add_end_labels(fig, highlight, c)
    # Top margin only as tall as what sits above the plot.
    has_title = bool(fig.layout.title.text)
    has_legend = fig.layout.showlegend is not False and n >= 2
    top = 16 + (44 if has_title else 0) + (28 if has_legend else 0)
    fig.update_layout(margin_t=max(fig.layout.margin.t or 0, top))
    if height:
        fig.update_layout(height=height)
    st.plotly_chart(
        fig, theme=None, width="stretch",
        config={"displayModeBar": False, "displaylogo": False}, **kwargs,
    )
