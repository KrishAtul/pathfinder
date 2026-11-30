"""India figures for each field: load, validate, report on and edit ``data/field_india.json``.

One record per field slug with two blocks, both shown on the Explore field page:

- ``pay``: fresher pay as an INR range in lakh per year for one named ``role``
  (salary sites list job titles, not fields, so the role says what the range
  is for). ``min`` / ``max`` are null until sourced; once set, ``role``,
  ``experience`` (e.g. "0-1 years"), ``year``, ``source_name``, an https
  ``source_url`` and ``last_checked`` are all required.
- ``outlook``: India hiring demand, ``level`` one of Rising / Steady /
  Declining, or null. Once set, ``reason`` (one line), ``period``,
  ``source_name``, ``source_url``, ``source_kind`` ("primary": the
  publisher's own page; "secondary": a report quoting it) and
  ``last_checked`` are required.

null always means "Not verified" in the UI; nothing is estimated. A figure is
"stale" once ``last_checked`` is older than STALE_DAYS for its kind; the page
then asks to check it again. The US outlook stays in fields.csv.

Command line (run from the project root):

    python -m core.india                      status of every field: missing, stale, secondary
    python -m core.india set-pay ai-ml --role "Machine Learning Engineer" \\
        --min 6 --max 12 --experience "0-1 years" --year 2026 \\
        --source-name AmbitionBox --url https://www.ambitionbox.com/...
    python -m core.india set-outlook ai-ml --level Rising --reason "..." \\
        --period "November 2026" --source-name "Naukri JobSpeak" --url https://... --kind primary
    python -m core.india clear-pay ai-ml      (or clear-outlook)

set-* writes today's date as last_checked, validates the whole file and only
saves if it is valid. Rebuild afterwards: python -m core.data
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

INDIA_PATH = Path(__file__).resolve().parent.parent / "data" / "field_india.json"
SCHEMA_VERSION = 2  # v2: pay.role, outlook.source_kind
LEVELS = ("Rising", "Steady", "Declining")
SOURCE_KINDS = ("primary", "secondary")
STALE_DAYS = {"pay": 365, "outlook": 120}  # outlook reports are monthly; pay surveys yearly
PAY_KEYS = {"role", "min", "max", "currency", "unit", "experience", "year", "source_name", "source_url",
            "last_checked"}
OUTLOOK_KEYS = {"level", "reason", "period", "source_name", "source_url", "source_kind", "last_checked"}


class IndiaDataError(ValueError):
    """field_india.json is malformed. The message names the exact path."""


def _need(cond: bool, path: str, msg: str) -> None:
    if not cond:
        raise IndiaDataError(f"field_india.json: {path}: {msg}")


def _text(v) -> bool:
    return isinstance(v, str) and v.strip() != ""


def _provenance(block: dict, path: str) -> None:
    """A set figure needs a named source, an https URL and an ISO last_checked date."""
    _need(_text(block["source_name"]), f"{path}.source_name", "required once a figure is set")
    _need(str(block["source_url"]).startswith("https://"), f"{path}.source_url", "an https URL is required")
    try:
        date.fromisoformat(block["last_checked"])
    except (TypeError, ValueError):
        _need(False, f"{path}.last_checked", "must be an ISO date (YYYY-MM-DD)")


def validate(doc: dict, field_slugs: set[str] | None = None) -> None:
    """Raise IndiaDataError on the first problem."""
    _need(isinstance(doc, dict) and set(doc) == {"schema_version", "about", "fields"}, "(root)",
          "must have exactly schema_version, about and fields")
    _need(doc["schema_version"] == SCHEMA_VERSION, "schema_version", f"must be {SCHEMA_VERSION}")
    _need(isinstance(doc["fields"], dict), "fields", "must map field slug -> record")
    if field_slugs is not None:
        unknown = sorted(set(doc["fields"]) - field_slugs)
        _need(not unknown, "fields", f"unknown field slug(s) {unknown}")
    for slug, rec in doc["fields"].items():
        p = f"fields.{slug}"
        _need(isinstance(rec, dict) and set(rec) == {"pay", "outlook"}, p, "must have exactly pay and outlook")

        pay, pp = rec["pay"], f"{p}.pay"
        _need(isinstance(pay, dict) and set(pay) == PAY_KEYS, pp, f"keys must be {sorted(PAY_KEYS)}")
        _need(pay["currency"] == "INR" and pay["unit"] == "lakh per year", pp,
              "must be INR, lakh per year (one currency per tile)")
        if pay["min"] is not None or pay["max"] is not None:
            _need(all(isinstance(pay[k], (int, float)) for k in ("min", "max")) and 0 < pay["min"] <= pay["max"],
                  pp, "min and max must both be set, with 0 < min <= max")
            _need(_text(pay["role"]), f"{pp}.role", "name the job title the range is for")
            _need(_text(pay["experience"]), f"{pp}.experience", "say which experience band the range covers")
            _need(_text(pay["year"]), f"{pp}.year", "required once a figure is set")
            _provenance(pay, pp)

        out, op = rec["outlook"], f"{p}.outlook"
        _need(isinstance(out, dict) and set(out) == OUTLOOK_KEYS, op, f"keys must be {sorted(OUTLOOK_KEYS)}")
        _need(out["level"] is None or out["level"] in LEVELS, f"{op}.level", f"must be one of {list(LEVELS)} or null")
        if out["level"] is not None:
            _need(_text(out["reason"]), f"{op}.reason", "a one-line reason is required")
            _need(_text(out["period"]), f"{op}.period", "say which period the figure covers")
            _need(out["source_kind"] in SOURCE_KINDS, f"{op}.source_kind", f"must be one of {list(SOURCE_KINDS)}")
            _provenance(out, op)


def load(path: Path | str = INDIA_PATH, field_slugs: set[str] | None = None) -> dict:
    """Read and validate field_india.json."""
    path = Path(path)
    if not path.exists():
        raise IndiaDataError(f"{path}: file not found")
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise IndiaDataError(f"field_india.json: invalid JSON at line {e.lineno}: {e.msg}") from None
    validate(doc, field_slugs)
    return doc


def save(doc: dict, path: Path | str = INDIA_PATH) -> None:
    """Validate, then write. Nothing is written if the document is invalid."""
    validate(doc)
    Path(path).write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def for_field(doc: dict, slug: str) -> dict | None:
    """The India record for one field, or None if the field has none."""
    return doc["fields"].get(slug)


def missing(rec: dict | None) -> dict[str, bool]:
    """Which tiles still lack India data: {'pay': bool, 'outlook': bool}."""
    if rec is None:
        return {"pay": True, "outlook": True}
    return {"pay": rec["pay"]["min"] is None, "outlook": rec["outlook"]["level"] is None}


def age_days(block: dict, today: date | None = None) -> int | None:
    """Days since ``last_checked``, or None when the block has no figure."""
    if not block.get("last_checked"):
        return None
    return ((today or date.today()) - date.fromisoformat(block["last_checked"])).days


def is_stale(block: dict, kind: str, today: date | None = None) -> bool:
    """True when a set figure was last checked more than STALE_DAYS[kind] days ago."""
    age = age_days(block, today)
    return age is not None and age > STALE_DAYS[kind]


def status(doc: dict, today: date | None = None) -> list[dict]:
    """One row per field: what's missing, stale or second-hand. Used by the CLI and the rebuild."""
    rows = []
    for slug, rec in doc["fields"].items():
        pay, out = rec["pay"], rec["outlook"]
        rows.append({
            "field": slug,
            "pay": "missing" if pay["min"] is None else ("stale" if is_stale(pay, "pay", today) else "ok"),
            "pay_role": pay["role"],
            "outlook": "missing" if out["level"] is None else ("stale" if is_stale(out, "outlook", today) else "ok"),
            "outlook_secondary": out["level"] is not None and out["source_kind"] == "secondary",
        })
    return rows


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def _print_status(doc: dict) -> None:
    print(f"{'field':22} {'pay':9} {'outlook':9} notes")
    for r in status(doc):
        notes = []
        if r["pay_role"]:
            notes.append(f"pay is for: {r['pay_role']}")
        if r["outlook_secondary"]:
            notes.append("outlook from a secondary report: confirm on the publisher's page")
        print(f"{r['field']:22} {r['pay']:9} {r['outlook']:9} {'; '.join(notes)}")
    print(f"\nstale = last checked more than {STALE_DAYS['pay']} days ago (pay) "
          f"or {STALE_DAYS['outlook']} days ago (outlook). Rebuild after edits: python -m core.data")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m core.india", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    sp = sub.add_parser("set-pay", help="set a field's fresher pay range")
    sp.add_argument("field")
    sp.add_argument("--role", required=True)
    sp.add_argument("--min", type=float, required=True)
    sp.add_argument("--max", type=float, required=True)
    sp.add_argument("--experience", required=True)
    sp.add_argument("--year", required=True)
    sp.add_argument("--source-name", required=True)
    sp.add_argument("--url", required=True)
    so = sub.add_parser("set-outlook", help="set a field's India outlook")
    so.add_argument("field")
    so.add_argument("--level", required=True, choices=LEVELS)
    so.add_argument("--reason", required=True)
    so.add_argument("--period", required=True)
    so.add_argument("--source-name", required=True)
    so.add_argument("--url", required=True)
    so.add_argument("--kind", required=True, choices=SOURCE_KINDS)
    for name in ("clear-pay", "clear-outlook"):
        sub.add_parser(name, help=f"{name.replace('-', ' ')} (back to Not verified)").add_argument("field")
    a = ap.parse_args(argv)

    doc = load()
    if a.cmd is None:
        _print_status(doc)
        return 0
    if a.field not in doc["fields"]:
        print(f"unknown field '{a.field}'. Known: {', '.join(doc['fields'])}", file=sys.stderr)
        return 2
    rec = doc["fields"][a.field]
    today = date.today().isoformat()
    if a.cmd == "set-pay":
        rec["pay"].update(role=a.role, min=a.min, max=a.max, experience=a.experience, year=a.year,
                          source_name=a.source_name, source_url=a.url, last_checked=today)
    elif a.cmd == "set-outlook":
        rec["outlook"].update(level=a.level, reason=a.reason, period=a.period, source_name=a.source_name,
                              source_url=a.url, source_kind=a.kind, last_checked=today)
    else:
        block = "pay" if a.cmd == "clear-pay" else "outlook"
        for k in rec[block]:
            if k not in ("currency", "unit"):
                rec[block][k] = None
    try:
        save(doc)
    except IndiaDataError as e:
        print(f"not saved: {e}", file=sys.stderr)
        return 1
    print(f"saved {a.cmd} for {a.field}. Rebuild: python -m core.data")
    _print_status(doc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
