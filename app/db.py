"""SQLite storage for accounts.

SQLite keeps the whole database in one file, so there's nothing extra to install.
The file location comes from the DB_PATH environment variable (default: health_score.db).
"""

from __future__ import annotations

import csv
import io
import os
import sqlite3
from pathlib import Path

DB_PATH = os.environ.get("DB_PATH", "health_score.db")
SEED_CSV = Path(__file__).resolve().parent.parent / "data" / "accounts.csv"

FIELDS = ["name", "activation", "trend", "logins", "tickets", "critical", "nps", "renewal", "sponsor", "onboarded"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL,
    activation INTEGER NOT NULL,
    trend      INTEGER NOT NULL,
    logins     INTEGER NOT NULL,
    tickets    INTEGER NOT NULL,
    critical   INTEGER NOT NULL,
    nps        INTEGER NOT NULL,
    renewal    INTEGER NOT NULL,
    sponsor    INTEGER NOT NULL,
    onboarded  INTEGER NOT NULL,
    updated_at TEXT    NOT NULL DEFAULT (datetime('now'))
);
"""


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def row_to_dict(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["sponsor"] = bool(d["sponsor"])
    d["onboarded"] = bool(d["onboarded"])
    d.pop("updated_at", None)
    return d


def init_db(seed: bool = True) -> None:
    """Create the table, and load the sample accounts if the table is empty."""
    with connect() as conn:
        conn.executescript(SCHEMA)
        empty = conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0] == 0
    if seed and empty and SEED_CSV.exists():
        from .models import AccountIn  # local import avoids a cycle
        for row in parse_csv(SEED_CSV.read_text(encoding="utf-8"))[0]:
            insert(AccountIn(**row).model_dump())


def list_accounts() -> list[dict]:
    with connect() as conn:
        return [row_to_dict(r) for r in conn.execute("SELECT * FROM accounts ORDER BY id")]


def get(account_id: int) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()
    return row_to_dict(row) if row else None


def insert(data: dict) -> dict:
    values = [int(data[f]) if f in ("sponsor", "onboarded") else data[f] for f in FIELDS]
    with connect() as conn:
        cur = conn.execute(
            f"INSERT INTO accounts ({', '.join(FIELDS)}) VALUES ({', '.join('?' for _ in FIELDS)})", values
        )
        new_id = cur.lastrowid
    return get(new_id)


def update(account_id: int, data: dict) -> dict | None:
    values = [int(data[f]) if f in ("sponsor", "onboarded") else data[f] for f in FIELDS]
    with connect() as conn:
        cur = conn.execute(
            f"UPDATE accounts SET {', '.join(f + ' = ?' for f in FIELDS)}, updated_at = datetime('now') WHERE id = ?",
            [*values, account_id],
        )
        if cur.rowcount == 0:
            return None
    return get(account_id)


def delete(account_id: int) -> bool:
    with connect() as conn:
        return conn.execute("DELETE FROM accounts WHERE id = ?", (account_id,)).rowcount > 0


def delete_all() -> None:
    with connect() as conn:
        conn.execute("DELETE FROM accounts")


# ---- CSV import / export ----

def _to_bool(value: str) -> bool:
    return value.strip().lower() in ("yes", "y", "true", "1")


def parse_csv(text: str) -> tuple[list[dict], list[str]]:
    """Turn CSV text into account dicts. Returns (rows, problems). Rows still need validating."""
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    headers = [h.strip().lower() for h in (reader.fieldnames or [])]
    missing = [f for f in FIELDS if f not in headers]
    if missing:
        raise ValueError(f"Missing column(s): {', '.join(missing)}")

    rows, problems = [], []
    for line_no, raw in enumerate(reader, start=2):
        raw = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}
        try:
            row = {"name": raw["name"]}
            for f in FIELDS[1:-2]:
                row[f] = int(float(raw[f]))
            row["sponsor"] = _to_bool(raw["sponsor"])
            row["onboarded"] = _to_bool(raw["onboarded"])
            rows.append(row)
        except (ValueError, KeyError) as exc:
            problems.append(f"Line {line_no}: {exc}")
    return rows, problems


def to_csv(accounts: list[dict]) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=FIELDS, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    for a in accounts:
        writer.writerow({**a, "sponsor": "yes" if a["sponsor"] else "no", "onboarded": "yes" if a["onboarded"] else "no"})
    return out.getvalue()
