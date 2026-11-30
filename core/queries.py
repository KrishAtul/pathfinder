"""Cached data access and display formatting for pages.

Pages import from here rather than calling core.data directly, so each query
runs once per database version instead of on every Streamlit rerun. The
cache key includes the database file's modification time, so rebuilding
the database (``python -m core.data``) refreshes every page automatically.
"""

from __future__ import annotations

import math

import pandas as pd
import streamlit as st

from core import careers, data, india, programmes


def _db_version() -> float:
    """Changes when the database is rebuilt or a JSON source (programmes, careers, field_india) is edited."""
    data.ensure_database()
    return max(data.SQLITE_PATH.stat().st_mtime, programmes.PROGRAMMES_PATH.stat().st_mtime,
               careers.CAREERS_PATH.stat().st_mtime, india.INDIA_PATH.stat().st_mtime)


def db_version() -> float:
    """Changes whenever the database is rebuilt. Use as a cache key."""
    return _db_version()


@st.cache_data(show_spinner=False)
def _fields(version: float) -> pd.DataFrame:
    return data.load_fields()


@st.cache_data(show_spinner=False)
def _programs(version: float) -> pd.DataFrame:
    return data.load_programs()


@st.cache_data(show_spinner=False)
def _paths(version: float) -> pd.DataFrame:
    return data.load_career_paths()


@st.cache_data(show_spinner=False)
def _demand(version: float) -> pd.DataFrame:
    return data.load_demand()


def fields() -> pd.DataFrame:
    """All fields (see core.data.load_fields). Cached."""
    return _fields(_db_version())


def field(slug: str | None) -> dict | None:
    """One field as a dict, or None if the slug is missing or unknown."""
    if not slug:
        return None
    df = fields()
    match = df[df["slug"] == slug]
    return None if match.empty else match.iloc[0].to_dict()


def programs() -> pd.DataFrame:
    """All programmes, one row per (programme, field) (see core.data.load_programs). Cached."""
    return _programs(_db_version())


@st.cache_data(show_spinner=False)
def _programmes_doc(version: float) -> dict:
    return programmes.load(field_slugs=set(data.load_fields()["slug"]))


@st.cache_data(show_spinner=False)
def _careers_doc(version: float) -> dict:
    return careers.load(field_slugs=set(data.load_fields()["slug"]))


def careers_doc() -> dict:
    """The validated careers.json document (roles per field). Cached."""
    return _careers_doc(_db_version())


@st.cache_data(show_spinner=False)
def _india_doc(version: float) -> dict:
    return india.load(field_slugs=set(data.load_fields()["slug"]))


def india_for(slug: str) -> dict | None:
    """India pay and outlook for one field (data/field_india.json), or None. Cached."""
    return india.for_field(_india_doc(_db_version()), slug)


def programmes_doc() -> dict:
    """The validated programmes.json document (universities with their programmes). Cached."""
    return _programmes_doc(_db_version())


def career_paths() -> pd.DataFrame:
    """All career paths (see core.data.load_career_paths). Cached."""
    return _paths(_db_version())


def path_for(field_slug: str, path_type: str) -> dict | None:
    """The career path of a given type ('job' or 'higher_studies') for a field."""
    df = career_paths()
    match = df[(df["field_slug"] == field_slug) & (df["path_type"] == path_type)]
    return None if match.empty else match.iloc[0].to_dict()


def demand() -> pd.DataFrame:
    """Yearly demand index for every field (see core.data.load_demand). Cached."""
    return _demand(_db_version())


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------

_SYMBOLS = {"INR": "₹", "USD": "$", "GBP": "£", "EUR": "€"}
_PERIODS = {"year": "/ year", "semester": "/ semester", "total": "total"}


def _missing(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v))


# O*NET Job Zones (stored in fields.difficulty): how much preparation an occupation needs.
JOB_ZONES = {1: "Little or no", 2: "Some", 3: "Medium", 4: "Considerable", 5: "Extensive"}
TREND_LABEL = {"rising": "Rising", "stable": "Stable", "declining": "Declining"}


def job_zone_label(zone) -> str | None:
    """'Considerable' for Job Zone 4, or None when the zone is unknown."""
    return None if _missing(zone) else JOB_ZONES.get(int(zone))


def trend_label(trend) -> str | None:
    """'Rising' / 'Stable' / 'Declining', or None when the trend is unknown."""
    return None if _missing(trend) else TREND_LABEL.get(trend)


def format_lpa_range(lo, hi, missing: str = "Varies") -> str:
    """Salary range in lakh per annum, e.g. '₹8–25 L'; ``missing`` if unknown."""
    if _missing(lo) or _missing(hi):
        return missing
    fmt = lambda x: f"{x:g}"
    return f"₹{fmt(lo)}–{fmt(hi)} L"


def format_money(amount, currency: str) -> str:
    """Amount in its own currency. INR of 1 lakh or more is shown in lakh."""
    if _missing(amount):
        return "—"
    if currency == "INR" and amount >= 100_000:
        return f"₹{amount / 100_000:g} L"
    symbol = _SYMBOLS.get(currency)
    return f"{symbol}{amount:,.0f}" if symbol else f"{currency} {amount:,.0f}"


def format_fee(amount, currency: str, period: str) -> str:
    """A programme fee with its period, e.g. '$62,200 / year', '£25,500 total'."""
    if _missing(amount):
        return "—"
    return f"{format_money(amount, currency)} {_PERIODS.get(period, '')}".strip()


def format_tuition(t: dict, with_year: bool = True) -> str | None:
    """A programmes.json tuition object as text, or None when the amount is unconfirmed.

    'No tuition fee' for an explicit 0; otherwise e.g. '€6,000 / semester (2027-28)'.
    """
    amount = t.get("amount")
    if _missing(amount):
        return None
    if amount == 0:
        return "No tuition fee"
    text = format_fee(amount, t["currency"], t["period"])
    return f"{text} ({t['year']})" if with_year and t.get("year") else text


def format_duration(months) -> str:
    """'1 year', '2 years', '16 months', or '—' when unknown."""
    if _missing(months):
        return "—"
    months = int(months)
    if months % 12 == 0:
        years = months // 12
        return f"{years} year" + ("s" if years > 1 else "")
    return f"{months} months"
