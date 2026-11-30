"""Careers page content: load and validate ``data/careers.json``.

Each role belongs to one or more fields and carries:
- ``what_you_do`` and ``day`` (3 tasks): plain-language paraphrase of the
  occupation's official My Next Move profile (``sources.profile``).
- ``skills``: ``core`` / ``tools`` / ``soft`` name lists copied from its
  O*NET OnLine page (``sources.skills``).
- ``companies``: ``product`` / ``service`` / ``startup`` / ``government``
  lists, or null when unsourced.
- ``pay``: INR in lakh per year for ``entry`` / ``mid`` / ``senior``, each a
  range ``{"min", "max"}``, a published average ``{"avg", "basis"}`` (basis
  says what the average covers), or null. ``year``, ``source`` and
  ``last_checked`` are required once any figure is set.

null always means "Not verified" in the UI. ``python -m core.data``
validates this file, so a bad edit fails the rebuild.
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

CAREERS_PATH = Path(__file__).resolve().parent.parent / "data" / "careers.json"
SCHEMA_VERSION = 1
SKILL_GROUPS = ("core", "tools", "soft")
COMPANY_TYPES = ("product", "service", "startup", "government")
PAY_LEVELS = ("entry", "mid", "senior")
_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class CareerDataError(ValueError):
    """careers.json is malformed. The message names the exact path."""


def _need(cond: bool, path: str, msg: str) -> None:
    if not cond:
        raise CareerDataError(f"careers.json: {path}: {msg}")


def _names(v, path: str) -> None:
    _need(v is None or (isinstance(v, list) and v and all(isinstance(x, str) and x.strip() for x in v)),
          path, "must be a non-empty list of names, or null")


def _iso(v, path: str) -> None:
    try:
        date.fromisoformat(v)
    except (TypeError, ValueError):
        _need(False, path, "must be an ISO date (YYYY-MM-DD)")


def validate(doc: dict, field_slugs: set[str] | None = None) -> None:
    """Raise CareerDataError on the first problem. ``field_slugs`` checks field tags."""
    _need(isinstance(doc, dict) and set(doc) == {"schema_version", "about", "roles"}, "(root)",
          "must have exactly schema_version, about and roles")
    _need(doc["schema_version"] == SCHEMA_VERSION, "schema_version", f"must be {SCHEMA_VERSION}")
    keys = {"id", "title", "fields", "icon", "what_you_do", "day", "skills", "companies", "pay", "sources", "last_checked"}
    seen: set[str] = set()
    for i, r in enumerate(doc["roles"]):
        p = f"roles[{i}]"
        _need(isinstance(r, dict) and set(r) == keys, p, f"keys must be {sorted(keys)}")
        _need(isinstance(r["id"], str) and bool(_SLUG.match(r["id"])) and r["id"] not in seen, f"{p}.id",
              "must be a unique kebab-case slug")
        seen.add(r["id"])
        for k in ("title", "icon", "what_you_do"):
            _need(isinstance(r[k], str) and r[k].strip() != "", f"{p}.{k}", "must be non-empty text")
        _names(r["fields"], f"{p}.fields")
        _need(r["fields"] is not None, f"{p}.fields", "must list at least one field slug")
        if field_slugs is not None:
            unknown = [f for f in r["fields"] if f not in field_slugs]
            _need(not unknown, f"{p}.fields", f"unknown field slug(s) {unknown}")
        _need(isinstance(r["day"], list) and len(r["day"]) == 3 and all(isinstance(d, str) and d for d in r["day"]),
              f"{p}.day", "must be exactly 3 short tasks")
        _need(isinstance(r["skills"], dict) and set(r["skills"]) == set(SKILL_GROUPS), f"{p}.skills",
              f"must have exactly {list(SKILL_GROUPS)}")
        for g in SKILL_GROUPS:
            _names(r["skills"][g], f"{p}.skills.{g}")
        _need(isinstance(r["companies"], dict) and set(r["companies"]) == set(COMPANY_TYPES), f"{p}.companies",
              f"must have exactly {list(COMPANY_TYPES)}")
        for g in COMPANY_TYPES:
            _names(r["companies"][g], f"{p}.companies.{g}")
        pay, pp = r["pay"], f"{p}.pay"
        _need(isinstance(pay, dict) and set(pay) == {"currency", "unit", "year", "source", "last_checked", *PAY_LEVELS},
              pp, "must have currency, unit, entry, mid, senior, year, source, last_checked")
        _need(pay["currency"] == "INR" and pay["unit"] == "lakh per year", pp, "must be INR, lakh per year")
        for lvl in PAY_LEVELS:
            v = pay[lvl]
            is_range = (isinstance(v, dict) and set(v) == {"min", "max"}
                        and all(isinstance(v[k], (int, float)) for k in ("min", "max")) and 0 <= v["min"] <= v["max"])
            is_avg = (isinstance(v, dict) and set(v) == {"avg", "basis"} and isinstance(v["avg"], (int, float))
                      and v["avg"] > 0 and isinstance(v["basis"], str) and v["basis"].strip() != "")
            _need(v is None or is_range or is_avg, f"{pp}.{lvl}",
                  "must be null, {min, max} with 0 <= min <= max, or {avg, basis}")
        if any(pay[lvl] is not None for lvl in PAY_LEVELS):  # a figure needs its provenance
            _need(isinstance(pay["year"], str) and pay["year"].strip() != "", f"{pp}.year", "required when any pay figure is set")
            _need(str(pay["source"]).startswith("https://"), f"{pp}.source", "an https source URL is required when any pay figure is set")
            _iso(pay["last_checked"], f"{pp}.last_checked")
        src = r["sources"]
        _need(isinstance(src, dict) and set(src) == {"profile", "skills"}, f"{p}.sources", "must have profile and skills")
        for k in ("profile", "skills"):
            _need(isinstance(src[k], dict) and str(src[k].get("url", "")).startswith("https://") and src[k].get("name"),
                  f"{p}.sources.{k}", "needs a name and an https url")
        _iso(r["last_checked"], f"{p}.last_checked")


def load(path: Path | str = CAREERS_PATH, field_slugs: set[str] | None = None) -> dict:
    """Read and validate careers.json."""
    path = Path(path)
    if not path.exists():
        raise CareerDataError(f"{path}: file not found")
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise CareerDataError(f"careers.json: invalid JSON at line {e.lineno}: {e.msg}") from None
    validate(doc, field_slugs)
    return doc


def roles_for(doc: dict, field: str) -> list[dict]:
    """Roles tagged with ``field``, in file order."""
    return [r for r in doc["roles"] if field in r["fields"]]
