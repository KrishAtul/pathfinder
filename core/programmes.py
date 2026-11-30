"""Master's programmes: load, validate and query ``data/programmes.json``.

``data/programmes.json`` is the single source of truth for universities and
their programmes. It is read directly (it is small), validated on every load,
and checked again by ``python -m core.data`` so a bad edit fails loudly with
the exact path, e.g. ``universities[3].programmes[1].tuition.currency``.

Shape
-----
    {"schema_version": 1, "countries": [...], "universities": [
      {"id", "name", "country", "city", "type", "website", "selection_basis",
       "access_notes", "programmes": [
         {"id", "name", "fields": [field slugs], "degree", "duration", "language",
          "tuition": {"amount", "currency", "period", "applies_to", "year", "notes", "source"},
          "intakes": [{"intake", "deadline", "applies_to", "source"}],
          "eligibility": {"degree", "min_grade", "ielts", "toefl", "entrance_exam", "notes", "source"},
          "programme_url", "source_url", "last_checked"}]}]}

``null`` means the value could not be confirmed on an official page; the UI
shows "Check official site" and a "Not verified" badge. Durations, deadlines
and grades are stored as the page words them, never converted.
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

PROGRAMMES_PATH = Path(__file__).resolve().parent.parent / "data" / "programmes.json"
SCHEMA_VERSION = 1

# The facts a card summarises; a programme missing any of them is "not verified".
KEY_FACTS = ("tuition", "duration", "deadline")


class ProgrammeDataError(ValueError):
    """programmes.json is malformed. The message names the exact path."""


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _need(cond: bool, path: str, msg: str) -> None:
    if not cond:
        raise ProgrammeDataError(f"programmes.json: {path}: {msg}")


def _str(v: Any, path: str, optional: bool = False) -> None:
    if optional and v is None:
        return
    _need(isinstance(v, str) and v.strip() != "", path, "must be non-empty text" + (" or null" if optional else ""))


def _url(v: Any, path: str, optional: bool = False) -> None:
    if optional and v is None:
        return
    _need(isinstance(v, str) and v.startswith(("https://", "http://")), path, "must be an http(s) URL")


def _keys(obj: Any, path: str, keys: set[str]) -> None:
    _need(isinstance(obj, dict), path, "must be an object")
    missing, extra = keys - obj.keys(), obj.keys() - keys
    _need(not missing and not extra, path,
          f"keys don't match (missing: {sorted(missing) or 'none'}; unexpected: {sorted(extra) or 'none'})")


def validate(doc: dict, field_slugs: set[str] | None = None) -> None:
    """Raise ProgrammeDataError on the first problem. ``field_slugs`` checks field tags."""
    _keys(doc, "(root)", {"schema_version", "about", "countries", "universities"})
    _need(doc["schema_version"] == SCHEMA_VERSION, "schema_version", f"must be {SCHEMA_VERSION}")
    countries = doc["countries"]
    _need(isinstance(countries, list) and countries and all(isinstance(c, str) for c in countries),
          "countries", "must be a non-empty list of names")
    uni_ids, prog_ids = set(), set()
    for i, u in enumerate(doc["universities"]):
        up = f"universities[{i}]"
        _keys(u, up, {"id", "name", "country", "city", "type", "website", "selection_basis", "access_notes", "programmes"})
        _need(isinstance(u["id"], str) and bool(_SLUG.match(u["id"])), f"{up}.id", "must be a kebab-case slug")
        _need(u["id"] not in uni_ids, f"{up}.id", f"duplicate id '{u['id']}'")
        uni_ids.add(u["id"])
        _str(u["name"], f"{up}.name")
        _need(u["country"] in countries, f"{up}.country", f"must be one of {countries}")
        _str(u["city"], f"{up}.city", optional=True)
        _need(u["type"] in (None, "public", "private"), f"{up}.type", "must be 'public', 'private' or null")
        _url(u["website"], f"{up}.website")
        _str(u["selection_basis"], f"{up}.selection_basis")
        _str(u["access_notes"], f"{up}.access_notes", optional=True)
        _need(isinstance(u["programmes"], list) and u["programmes"], f"{up}.programmes",
              "must list at least one programme (leave out universities with none)")
        for j, p in enumerate(u["programmes"]):
            pp = f"{up}.programmes[{j}]"
            _keys(p, pp, {"id", "name", "fields", "degree", "duration", "language", "tuition", "intakes",
                          "eligibility", "programme_url", "source_url", "last_checked"})
            _need(isinstance(p["id"], str) and bool(_SLUG.match(p["id"])), f"{pp}.id", "must be a kebab-case slug")
            _need(p["id"] not in prog_ids, f"{pp}.id", f"duplicate id '{p['id']}'")
            prog_ids.add(p["id"])
            _str(p["name"], f"{pp}.name")
            _need(isinstance(p["fields"], list) and p["fields"], f"{pp}.fields", "must list at least one field slug")
            if field_slugs is not None:
                unknown = [f for f in p["fields"] if f not in field_slugs]
                _need(not unknown, f"{pp}.fields", f"unknown field slug(s) {unknown}; known: {sorted(field_slugs)}")
            for k in ("degree", "duration", "language"):
                _str(p[k], f"{pp}.{k}", optional=k != "degree")
            t, tp = p["tuition"], f"{pp}.tuition"
            _keys(t, tp, {"amount", "currency", "period", "applies_to", "year", "notes", "source"})
            _need(t["amount"] is None or (isinstance(t["amount"], (int, float)) and t["amount"] >= 0),
                  f"{tp}.amount", "must be a number >= 0 or null")
            _need(t["currency"] is None or (isinstance(t["currency"], str) and re.fullmatch(r"[A-Z]{3}", t["currency"])),
                  f"{tp}.currency", "must be a 3-letter ISO code or null")
            _need(t["period"] in (None, "year", "semester", "total"), f"{tp}.period", "must be year, semester, total or null")
            if t["amount"]:  # a positive amount needs its currency and period
                _need(t["currency"] is not None and t["period"] is not None, tp, "an amount needs a currency and a period")
            _url(t["source"], f"{tp}.source", optional=True)
            _need(isinstance(p["intakes"], list), f"{pp}.intakes", "must be a list")
            for k, it in enumerate(p["intakes"]):
                ip = f"{pp}.intakes[{k}]"
                _keys(it, ip, {"intake", "deadline", "applies_to", "source"})
                _str(it["intake"], f"{ip}.intake")
                _str(it["deadline"], f"{ip}.deadline", optional=True)
                _url(it["source"], f"{ip}.source", optional=True)
            e, ep = p["eligibility"], f"{pp}.eligibility"
            _keys(e, ep, {"degree", "min_grade", "ielts", "toefl", "entrance_exam", "notes", "source"})
            _need(e["ielts"] is None or (isinstance(e["ielts"], (int, float)) and 0 < e["ielts"] <= 9),
                  f"{ep}.ielts", "must be a band score (0-9) or null")
            _url(e["source"], f"{ep}.source", optional=True)
            _url(p["programme_url"], f"{pp}.programme_url")
            _url(p["source_url"], f"{pp}.source_url")
            try:
                date.fromisoformat(p["last_checked"])
            except (TypeError, ValueError):
                _need(False, f"{pp}.last_checked", "must be an ISO date (YYYY-MM-DD)")


def load(path: Path | str = PROGRAMMES_PATH, field_slugs: set[str] | None = None) -> dict:
    """Read and validate programmes.json. Raises ProgrammeDataError if it is invalid."""
    path = Path(path)
    if not path.exists():
        raise ProgrammeDataError(f"{path}: file not found")
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ProgrammeDataError(f"programmes.json: invalid JSON at line {e.lineno}, column {e.colno}: {e.msg}") from None
    validate(doc, field_slugs)
    return doc


# ---------------------------------------------------------------------------
# Derived facts (used by the page, the advisor and the flat table)
# ---------------------------------------------------------------------------

def first_deadline(p: dict) -> str | None:
    """The first stated deadline across the programme's intakes, or None."""
    return next((i["deadline"] for i in p["intakes"] if i["deadline"]), None)


def missing_facts(p: dict) -> list[str]:
    """Which of the card's key facts (tuition, duration, deadline) are unconfirmed."""
    out = []
    if p["tuition"]["amount"] is None:
        out.append("tuition")
    if not p["duration"]:
        out.append("duration")
    if not first_deadline(p):
        out.append("deadline")
    return out


def is_verified(p: dict) -> bool:
    """True when tuition, duration and a deadline were all confirmed."""
    return not missing_facts(p)


def flat_table(doc: dict, field_names: dict[str, str] | None = None) -> pd.DataFrame:
    """One row per (programme, field), for counts and filters in other pages.

    Columns: slug, field_slug, field_name, university_id, university, city,
    country, program, degree, duration, language, fee_amount, fee_currency,
    fee_period, fee_year, deadline, programme_url, source_url, last_checked,
    verified (0/1).
    """
    names = field_names or {}
    rows = []
    for u in doc["universities"]:
        for p in u["programmes"]:
            for f in p["fields"]:
                t = p["tuition"]
                rows.append({
                    "slug": p["id"], "field_slug": f, "field_name": names.get(f, f),
                    "university_id": u["id"], "university": u["name"], "city": u["city"], "country": u["country"],
                    "program": p["name"], "degree": p["degree"], "duration": p["duration"], "language": p["language"],
                    "fee_amount": t["amount"], "fee_currency": t["currency"], "fee_period": t["period"], "fee_year": t["year"],
                    "deadline": first_deadline(p), "programme_url": p["programme_url"], "source_url": p["source_url"],
                    "last_checked": p["last_checked"], "verified": int(is_verified(p)),
                })
    return pd.DataFrame(rows, columns=[
        "slug", "field_slug", "field_name", "university_id", "university", "city", "country", "program", "degree",
        "duration", "language", "fee_amount", "fee_currency", "fee_period", "fee_year", "deadline",
        "programme_url", "source_url", "last_checked", "verified",
    ])


def universities_for(doc: dict, field: str, country: str) -> list[dict]:
    """Universities in ``country`` with at least one programme in ``field``.

    Each is a copy of the university with ``programmes`` narrowed to that field.
    """
    out = []
    for u in doc["universities"]:
        if u["country"] != country:
            continue
        progs = [p for p in u["programmes"] if field in p["fields"]]
        if progs:
            out.append({**u, "programmes": progs})
    return out
