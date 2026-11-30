"""Data layer for Pathfinder: SQLite schema, CSV seeding and loaders.

Overview
--------
Structured data lives in a single SQLite file, ``data/pathfinder.db``. It is
*generated*: the CSV files in ``data/`` are the source of truth, and the
database is rebuilt from them. That keeps the data reviewable in git while
the app gets fast SQL queries. (The .db file is git-ignored.)

Tables
------
sources        Where each record came from, and whether it has been verified.
fields         Career fields (AI/ML, Cybersecurity, ...): summary, salary
               range, demand trend, difficulty, roadmap link.
field_skills   The key skills for each field, in display order.
field_demand   A yearly demand index per field (2020 = 100), for trend charts.
career_paths   Routes into each field, marked ``job`` or ``higher_studies``.

Master's programmes are NOT in SQLite: ``data/programmes.json`` is their
single source of truth, read and validated by :mod:`core.programmes`.
:func:`build_database` validates it too (including its field slugs), so a
bad edit fails the rebuild. :func:`load_programs` returns it as a flat table.

Every row in fields and career_paths has a required ``source_id`` pointing
at ``sources``. ``verified = 1`` means the key figures were confirmed on the
publisher's own page on ``recorded_on``; the source's ``notes`` say exactly
what was checked and what wasn't. ``verified = 0`` means some figures are
estimates or missing; the UI labels them so students know.

What the field columns mean
---------------------------
Each field cites one source, normally its closest O*NET occupation. Columns
are left blank (NULL) when no source supports them; such a field's source is
marked ``verified = 0``.

``demand_trend``   O*NET's job outlook for the occupation (United States).
                   "Bright" / "grow rapidly" is stored as ``rising``.
``difficulty``     O*NET Job Zone, 1-5: how much preparation the occupation
                   needs (3 medium, 4 considerable, 5 extensive).
``key_skills``     Technologies O*NET lists for the occupation.
``roadmap_url``    The matching roadmap.sh roadmap, if one exists.

Units
-----
Pay is annual, in lakh rupees per annum (LPA). India fresher pay and outlook
per field live in data/field_india.json (core.india), not in this database;
career_paths keeps optional ``salary_min_lpa`` / ``salary_max_lpa``. Programme fees (in
programmes.json) are stored as published, in their own currency and per
year, semester or total; they are never converted.

Typical use
-----------
    from core import data

    data.ensure_database()                 # build from CSVs if missing
    fields = data.load_fields()            # pandas DataFrame
    ai = data.get_field("ai-ml")           # dict, with key_skills as a list
    progs = data.load_programs(field="ai-ml", country="Germany")   # from programmes.json

Rebuild after editing a CSV or programmes.json:

    python -m core.data
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from core import careers, india, programmes

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SEED_DIR = DATA_DIR                     # where the seed CSVs live
SQLITE_PATH = DATA_DIR / "pathfinder.db"
CHROMA_DIR = DATA_DIR / "chroma"

SCHEMA_VERSION = 6  # v3: field_demand; v4: optional field figures, roadmap_url; v5: programmes moved to JSON; v6: field salary columns removed (India data in field_india.json)

# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
    id            TEXT PRIMARY KEY,                 -- short slug, e.g. 'cmu'
    name          TEXT NOT NULL,
    publisher     TEXT NOT NULL,
    url           TEXT,                             -- NULL for internal estimates
    recorded_on   TEXT NOT NULL,                    -- ISO date the data was recorded
    verified      INTEGER NOT NULL DEFAULT 0 CHECK (verified IN (0, 1)),
    notes         TEXT
);

CREATE TABLE IF NOT EXISTS fields (
    id              INTEGER PRIMARY KEY,
    slug            TEXT NOT NULL UNIQUE,
    name            TEXT NOT NULL,
    summary         TEXT NOT NULL,
    demand_trend    TEXT CHECK (demand_trend IN ('rising', 'stable', 'declining')),
    difficulty      INTEGER CHECK (difficulty BETWEEN 1 AND 5),  -- O*NET Job Zone
    roadmap_url     TEXT,
    source_id       TEXT NOT NULL REFERENCES sources(id)
);

CREATE TABLE IF NOT EXISTS field_skills (
    field_id   INTEGER NOT NULL REFERENCES fields(id) ON DELETE CASCADE,
    skill      TEXT NOT NULL,
    position   INTEGER NOT NULL,                    -- display order, 1-based
    PRIMARY KEY (field_id, skill)
);

CREATE TABLE IF NOT EXISTS field_demand (
    field_id      INTEGER NOT NULL REFERENCES fields(id) ON DELETE CASCADE,
    year          INTEGER NOT NULL CHECK (year BETWEEN 1990 AND 2100),
    demand_index  REAL NOT NULL CHECK (demand_index >= 0),   -- 2020 = 100
    source_id     TEXT NOT NULL REFERENCES sources(id),
    PRIMARY KEY (field_id, year)
);

CREATE TABLE IF NOT EXISTS career_paths (
    id                  INTEGER PRIMARY KEY,
    slug                TEXT NOT NULL UNIQUE,
    field_id            INTEGER NOT NULL REFERENCES fields(id),
    title               TEXT NOT NULL,
    path_type           TEXT NOT NULL CHECK (path_type IN ('job', 'higher_studies')),
    summary             TEXT NOT NULL,
    entry_requirements  TEXT NOT NULL,
    progression         TEXT NOT NULL,              -- stages separated by ' > '
    years_to_senior     INTEGER CHECK (years_to_senior > 0),
    salary_min_lpa      REAL CHECK (salary_min_lpa >= 0),
    salary_max_lpa      REAL CHECK (salary_max_lpa >= salary_min_lpa),
    source_id           TEXT NOT NULL REFERENCES sources(id)
);

CREATE INDEX IF NOT EXISTS idx_paths_field      ON career_paths(field_id);
"""

# Child tables first, so deletes respect foreign keys.
_SEED_TABLES = ["career_paths", "field_demand", "field_skills", "fields", "sources"]


class SeedError(ValueError):
    """A seed CSV is missing, has the wrong columns, or holds an invalid value."""


# ---------------------------------------------------------------------------
# Connection
# ---------------------------------------------------------------------------

def connect(path: Path | str = SQLITE_PATH) -> sqlite3.Connection:
    """Open the SQLite database with foreign keys on and dict-like rows.

    Creates the parent folder if needed. The caller owns the connection and
    should close it (or use :func:`connection`).
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def connection(path: Path | str = SQLITE_PATH) -> Iterator[sqlite3.Connection]:
    """Context manager around :func:`connect` that always closes the connection."""
    conn = connect(path)
    try:
        yield conn
    finally:
        conn.close()


def init_schema(conn: sqlite3.Connection) -> None:
    """Create all tables and indexes if they don't exist yet. Safe to re-run."""
    conn.executescript(SCHEMA)
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


# ---------------------------------------------------------------------------
# CSV parsing and validation
# ---------------------------------------------------------------------------

def _text(v: str) -> str:
    if not v.strip():
        raise ValueError("is required")
    return v.strip()


def _opt_text(v: str) -> str | None:
    return v.strip() or None


def _int(v: str) -> int:
    return int(_text(v))


def _opt_int(v: str) -> int | None:
    return int(v) if v.strip() else None


def _float(v: str) -> float:
    return float(_text(v))


def _opt_float(v: str) -> float | None:
    return float(v) if v.strip() else None


def _flag(v: str) -> int:
    if v.strip() not in {"0", "1"}:
        raise ValueError("must be 0 or 1")
    return int(v)


def _iso_date(v: str) -> str:
    return date.fromisoformat(_text(v)).isoformat()


def _opt_choice(*allowed: str) -> Callable[[str], str | None]:
    check = _choice(*allowed)
    return lambda v: check(v) if v.strip() else None


def _choice(*allowed: str) -> Callable[[str], str]:
    def check(v: str) -> str:
        v = _text(v)
        if v not in allowed:
            raise ValueError(f"must be one of {', '.join(allowed)}")
        return v
    return check


def _skills(v: str) -> list[str]:
    skills = [s.strip() for s in _text(v).split("|") if s.strip()]
    if len(set(skills)) != len(skills):
        raise ValueError("contains a duplicate skill")
    return skills


# column -> converter, per seed file. Converters raise ValueError on bad input.
_CSV_SPECS: dict[str, dict[str, Callable[[str], Any]]] = {
    "sources.csv": {
        "id": _text, "name": _text, "publisher": _text, "url": _opt_text,
        "recorded_on": _iso_date, "verified": _flag, "notes": _opt_text,
    },
    "fields.csv": {
        "slug": _text, "name": _text, "summary": _text, "key_skills": _skills,
        "demand_trend": _opt_choice("rising", "stable", "declining"),
        "difficulty": _opt_int, "roadmap_url": _opt_text, "source_id": _text,
    },
    "field_demand.csv": {
        "field_slug": _text, "year": _int, "demand_index": _float, "source_id": _text,
    },
    "career_paths.csv": {
        "slug": _text, "field_slug": _text, "title": _text,
        "path_type": _choice("job", "higher_studies"), "summary": _text,
        "entry_requirements": _text, "progression": _text,
        "years_to_senior": _opt_int, "salary_min_lpa": _opt_float,
        "salary_max_lpa": _opt_float, "source_id": _text,
    },
}


def read_seed_csv(name: str, seed_dir: Path | str = SEED_DIR) -> list[dict[str, Any]]:
    """Read one seed CSV and return its rows as typed, validated dicts.

    Checks that the file exists, that its header matches the expected columns
    exactly, and converts every value. Raises :class:`SeedError` naming the
    file, row and column of the first problem found.
    """
    spec = _CSV_SPECS[name]
    path = Path(seed_dir) / name
    if not path.exists():
        raise SeedError(f"{path}: file not found")
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")
    missing = set(spec) - set(df.columns)
    extra = set(df.columns) - set(spec)
    if missing or extra:
        raise SeedError(
            f"{name}: columns don't match. Missing: {sorted(missing) or 'none'}; "
            f"unexpected: {sorted(extra) or 'none'}"
        )
    rows = []
    for i, raw in enumerate(df.to_dict("records"), start=2):  # row 1 is the header
        row = {}
        for col, convert in spec.items():
            try:
                row[col] = convert(raw[col])
            except ValueError as e:
                raise SeedError(f"{name} row {i}, column '{col}': {e} (got {raw[col]!r})") from None
        rows.append(row)
    return rows


# ---------------------------------------------------------------------------
# Seeding
# ---------------------------------------------------------------------------

def seed_from_csv(conn: sqlite3.Connection, seed_dir: Path | str = SEED_DIR) -> dict[str, int]:
    """Replace all seed tables with the contents of the CSVs in ``seed_dir``.

    Runs in one transaction: either every file loads, or the database is left
    unchanged. Validation errors (bad values, unknown ``field_slug`` or
    ``source_id``, duplicate slugs) raise :class:`SeedError`.

    Returns the number of rows loaded per table.
    """
    sources = read_seed_csv("sources.csv", seed_dir)
    fields = read_seed_csv("fields.csv", seed_dir)
    paths = read_seed_csv("career_paths.csv", seed_dir)
    demand = read_seed_csv("field_demand.csv", seed_dir)

    # Every record must cite a known source; name the offender rather than
    # relying on SQLite's generic "FOREIGN KEY constraint failed".
    source_ids = {s["id"] for s in sources}
    for file, rows in (("fields.csv", fields), ("career_paths.csv", paths),
                       ("field_demand.csv", demand)):
        for r in rows:
            if r["source_id"] not in source_ids:
                label = r.get("slug") or f"{r['field_slug']} {r['year']}"
                raise SeedError(f"{file}: '{label}' cites unknown source_id '{r['source_id']}'")

    init_schema(conn)
    try:
        with conn:  # one transaction; rolls back on any exception
            for table in _SEED_TABLES:
                conn.execute(f"DELETE FROM {table}")

            conn.executemany(
                "INSERT INTO sources (id, name, publisher, url, recorded_on, verified, notes) "
                "VALUES (:id, :name, :publisher, :url, :recorded_on, :verified, :notes)",
                sources,
            )

            field_ids: dict[str, int] = {}
            skill_count = 0
            for f in fields:
                cur = conn.execute(
                    "INSERT INTO fields (slug, name, summary, demand_trend, difficulty, roadmap_url, "
                    "source_id) VALUES (:slug, :name, :summary, :demand_trend, :difficulty, :roadmap_url, "
                    ":source_id)",
                    f,
                )
                field_ids[f["slug"]] = cur.lastrowid
                conn.executemany(
                    "INSERT INTO field_skills (field_id, skill, position) VALUES (?, ?, ?)",
                    [(cur.lastrowid, s, n) for n, s in enumerate(f["key_skills"], start=1)],
                )
                skill_count += len(f["key_skills"])

            def with_field_id(rows: list[dict], file: str) -> list[dict]:
                out = []
                for r in rows:
                    if r["field_slug"] not in field_ids:
                        label = r.get("slug") or f"{r['field_slug']} {r.get('year', '')}".strip()
                        raise SeedError(f"{file}: '{label}' has unknown field_slug '{r['field_slug']}'")
                    out.append({**r, "field_id": field_ids[r["field_slug"]]})
                return out

            conn.executemany(
                "INSERT INTO field_demand (field_id, year, demand_index, source_id) "
                "VALUES (:field_id, :year, :demand_index, :source_id)",
                with_field_id(demand, "field_demand.csv"),
            )

            conn.executemany(
                "INSERT INTO career_paths (slug, field_id, title, path_type, summary, "
                "entry_requirements, progression, years_to_senior, salary_min_lpa, "
                "salary_max_lpa, source_id) VALUES (:slug, :field_id, :title, :path_type, "
                ":summary, :entry_requirements, :progression, :years_to_senior, "
                ":salary_min_lpa, :salary_max_lpa, :source_id)",
                with_field_id(paths, "career_paths.csv"),
            )
    except sqlite3.IntegrityError as e:
        # e.g. unknown source_id (foreign key), duplicate slug (unique), bad range (check)
        raise SeedError(f"Seed data violates a database rule: {e}") from None

    return {
        "sources": len(sources), "fields": len(fields), "field_skills": skill_count,
        "field_demand": len(demand), "career_paths": len(paths),
    }


def build_database(path: Path | str = SQLITE_PATH, seed_dir: Path | str = SEED_DIR) -> dict[str, int]:
    """Create (or rebuild) the database at ``path`` from the seed CSVs.

    Builds into a temporary file next to ``path`` and swaps it in only when
    seeding succeeds, so a bad CSV never leaves a half-built or empty
    database, and schema changes (new columns) apply cleanly.

    Also validates ``data/programmes.json`` against the fields, so a bad edit
    there fails the rebuild too. Returns row counts per table (plus
    programme counts). Use this after editing any CSV or programmes.json.
    """
    path = Path(path)
    tmp = path.with_name(path.name + ".building")
    tmp.unlink(missing_ok=True)
    try:
        with connection(tmp) as conn:
            counts = seed_from_csv(conn, seed_dir)
        slugs = {r["slug"] for r in read_seed_csv("fields.csv", seed_dir)}
        try:
            doc = programmes.load(Path(seed_dir) / "programmes.json", field_slugs=slugs)
        except programmes.ProgrammeDataError as e:
            raise SeedError(str(e)) from None
        try:
            careers_doc = careers.load(Path(seed_dir) / "careers.json", field_slugs=slugs)
        except careers.CareerDataError as e:
            raise SeedError(str(e)) from None
        try:
            india_doc = india.load(Path(seed_dir) / "field_india.json", field_slugs=slugs)
        except india.IndiaDataError as e:
            raise SeedError(str(e)) from None
        tmp.replace(path)  # atomic on the same filesystem
    finally:
        tmp.unlink(missing_ok=True)
    counts["universities"] = len(doc["universities"])
    counts["programmes"] = sum(len(u["programmes"]) for u in doc["universities"])
    counts["career_roles"] = len(careers_doc["roles"])
    counts["india_pay"] = sum(r["pay"]["min"] is not None for r in india_doc["fields"].values())
    counts["india_outlook"] = sum(r["outlook"]["level"] is not None for r in india_doc["fields"].values())
    return counts


def ensure_database(path: Path | str = SQLITE_PATH, seed_dir: Path | str = SEED_DIR) -> Path:
    """Build the database only if it's missing, empty, or on an old schema.

    Cheap to call at app start-up. Returns the database path.
    """
    path = Path(path)
    needs_build = not path.exists()
    if not needs_build:
        with connection(path) as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            has_fields = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'fields'"
            ).fetchone()
            needs_build = version != SCHEMA_VERSION or not has_fields or not conn.execute(
                "SELECT 1 FROM fields LIMIT 1"
            ).fetchone()
    if needs_build:
        build_database(path, seed_dir)
    return path


# ---------------------------------------------------------------------------
# Loaders (read API used by pages and the agent)
# ---------------------------------------------------------------------------

_SOURCE_COLS = ("s.name AS source_name, s.url AS source_url, s.verified AS source_verified, "
                "s.recorded_on AS source_recorded_on")


def _query(sql: str, params: dict | tuple = (), path: Path | str = SQLITE_PATH) -> pd.DataFrame:
    with connection(path) as conn:
        return pd.read_sql_query(sql, conn, params=params)


def _skills_by_field(path: Path | str = SQLITE_PATH) -> dict[int, list[str]]:
    with connection(path) as conn:
        rows = conn.execute(
            "SELECT field_id, skill FROM field_skills ORDER BY field_id, position"
        ).fetchall()
    out: dict[int, list[str]] = {}
    for r in rows:
        out.setdefault(r["field_id"], []).append(r["skill"])
    return out


def load_fields(path: Path | str = SQLITE_PATH) -> pd.DataFrame:
    """All career fields, one row each, sorted by name.

    Columns: id, slug, name, summary, key_skills (list of str, in order),
    demand_trend, difficulty (O*NET Job Zone, 1-5), roadmap_url, source_id,
    source_name, source_url, source_verified (0/1), source_recorded_on,
    source_notes. Trend, difficulty and roadmap_url may be missing (NaN/None)
    when unsourced. India pay and outlook: core.india / data/field_india.json.
    """
    df = _query(
        f"SELECT f.*, {_SOURCE_COLS}, s.notes AS source_notes FROM fields f "
        "JOIN sources s ON s.id = f.source_id ORDER BY f.name",
        path=path,
    )
    skills = _skills_by_field(path)
    df.insert(4, "key_skills", df["id"].map(lambda i: skills.get(i, [])))
    # Optional text columns: None (not NaN) when blank, so `if f["roadmap_url"]:` works.
    for col in ("roadmap_url", "demand_trend", "source_url", "source_notes"):
        df[col] = df[col].astype(object).where(df[col].notna(), None)
    return df


def get_field(slug: str, path: Path | str = SQLITE_PATH) -> dict[str, Any] | None:
    """One field as a dict (same keys as :func:`load_fields`), or None if unknown."""
    df = load_fields(path)
    match = df[df["slug"] == slug]
    return None if match.empty else match.iloc[0].to_dict()


def load_programs(
    field: str | None = None,
    country: str | None = None,
    path: Path | str = SQLITE_PATH,
) -> pd.DataFrame:
    """Master's programmes from programmes.json as a flat table, optionally filtered.

    One row per (programme, field), so counting rows per ``field_slug`` gives
    programmes per field. Columns are those of :func:`core.programmes.flat_table`.
    ``path`` is the SQLite file used for field names.
    """
    names = dict(_query("SELECT slug, name FROM fields", path=path).itertuples(index=False))
    df = programmes.flat_table(programmes.load(field_slugs=set(names)), names)
    if field:
        df = df[df["field_slug"] == field]
    if country:
        df = df[df["country"] == country]
    return df.sort_values(["field_name", "country", "university"]).reset_index(drop=True)


def load_career_paths(
    field: str | None = None,
    path_type: str | None = None,
    path: Path | str = SQLITE_PATH,
) -> pd.DataFrame:
    """Career paths, optionally filtered by field slug and/or path_type.

    ``path_type`` is ``"job"`` or ``"higher_studies"``. Columns: id, slug,
    field_slug, field_name, title, path_type, summary, entry_requirements,
    progression (str), stages (list of str, split from progression),
    years_to_senior, salary_min_lpa, salary_max_lpa, source_id,
    source_name, source_url, source_verified.
    """
    if path_type not in (None, "job", "higher_studies"):
        raise ValueError("path_type must be None, 'job' or 'higher_studies'")
    sql = (
        "SELECT c.id, c.slug, f.slug AS field_slug, f.name AS field_name, c.title, "
        "c.path_type, c.summary, c.entry_requirements, c.progression, c.years_to_senior, "
        f"c.salary_min_lpa, c.salary_max_lpa, c.source_id, {_SOURCE_COLS} "
        "FROM career_paths c JOIN fields f ON f.id = c.field_id "
        "JOIN sources s ON s.id = c.source_id "
        "WHERE (:field IS NULL OR f.slug = :field) AND (:ptype IS NULL OR c.path_type = :ptype) "
        "ORDER BY f.name, c.path_type, c.title"
    )
    df = _query(sql, {"field": field, "ptype": path_type}, path)
    df.insert(df.columns.get_loc("progression") + 1, "stages",
              df["progression"].map(lambda p: [s.strip() for s in p.split(">")]))
    return df


def load_demand(field: str | None = None, path: Path | str = SQLITE_PATH) -> pd.DataFrame:
    """Yearly demand index per field (2020 = 100), optionally for one field slug.

    Columns: field_slug, field_name, year, demand_index, source_id,
    source_name, source_url, source_verified. Sorted by field, then year.
    """
    sql = (
        "SELECT f.slug AS field_slug, f.name AS field_name, d.year, d.demand_index, "
        f"d.source_id, {_SOURCE_COLS} FROM field_demand d "
        "JOIN fields f ON f.id = d.field_id JOIN sources s ON s.id = d.source_id "
        "WHERE (:field IS NULL OR f.slug = :field) ORDER BY f.name, d.year"
    )
    return _query(sql, {"field": field}, path)


def load_sources(path: Path | str = SQLITE_PATH) -> pd.DataFrame:
    """All sources, with how many records cite each one.

    Columns: id, name, publisher, url, recorded_on, verified, notes,
    record_count.
    """
    return _query(
        "SELECT s.*, "
        "(SELECT COUNT(*) FROM fields WHERE source_id = s.id) + "
        "(SELECT COUNT(*) FROM career_paths WHERE source_id = s.id) + "
        "(SELECT COUNT(*) FROM field_demand WHERE source_id = s.id) AS record_count "
        "FROM sources s ORDER BY s.verified DESC, s.name",
        path=path,
    )


# ---------------------------------------------------------------------------
# CLI: python -m core.data
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    counts = build_database()
    print(f"Built {SQLITE_PATH}")
    for table, n in counts.items():
        print(f"  {table:<13} {n:>3} rows")
    with connection() as c:
        unverified = c.execute("SELECT COUNT(*) FROM sources WHERE verified = 0").fetchone()[0]
    if unverified:
        print(f"  note: {unverified} source(s) are unverified (estimates, or sourced with figures missing)")
    # India figures: say what still needs research or a re-check (python -m core.india for details).
    rows = india.status(india.load())
    todo = {k: [r["field"] for r in rows if r[k] != "ok"] for k in ("pay", "outlook")}
    for kind, names in todo.items():
        if names:
            print(f"  note: India {kind} missing or stale for {len(names)} field(s): {', '.join(names)}")
    secondary = [r["field"] for r in rows if r["outlook_secondary"]]
    if secondary:
        print(f"  note: India outlook from a secondary report for: {', '.join(secondary)} (confirm on the publisher's page)")
