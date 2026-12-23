"""SQLite storage. Amounts are stored as integer cents so sums are exact."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Literal

from .auth import hash_password
from .seed_data import generate_expenses

SCHEMA = """
CREATE TABLE users (
    id            INTEGER PRIMARY KEY,
    username      TEXT NOT NULL UNIQUE,
    full_name     TEXT NOT NULL,
    password_hash TEXT NOT NULL
);
CREATE TABLE expenses (
    id             INTEGER PRIMARY KEY,
    user_id        INTEGER NOT NULL REFERENCES users(id),
    date           TEXT NOT NULL,              -- ISO 8601, YYYY-MM-DD
    merchant       TEXT NOT NULL,
    category       TEXT NOT NULL,
    description    TEXT NOT NULL,
    amount_cents   INTEGER NOT NULL CHECK (amount_cents > 0),
    currency       TEXT NOT NULL DEFAULT 'EUR',
    payment_method TEXT NOT NULL
);
CREATE INDEX idx_expenses_user_date ON expenses(user_id, date);
"""

GroupBy = Literal["category", "month", "merchant", "payment_method"]
SortBy = Literal["date_desc", "date_asc", "amount_desc", "amount_asc"]

# SQL fragments come only from these fixed maps; every user value is a bound parameter.
_GROUP_SQL = {
    "category": "category",
    "month": "substr(date, 1, 7)",
    "merchant": "merchant",
    "payment_method": "payment_method",
}
_SORT_SQL = {
    "date_desc": "date DESC, id DESC",
    "date_asc": "date ASC, id ASC",
    "amount_desc": "amount_cents DESC, id DESC",
    "amount_asc": "amount_cents ASC, id ASC",
}


@contextmanager
def connect(path: Path, *, read_only: bool = True) -> Iterator[sqlite3.Connection]:
    mode = "ro" if read_only else "rwc"
    conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode={mode}", uri=True, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db(path: Path, username: str, password: str, today: date | None = None) -> bool:
    """Create and seed the database if it has no tables yet. Returns True if it was created."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with connect(path, read_only=False) as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'expenses'").fetchone():
            return False
        for statement in SCHEMA.split(";\n"):
            conn.execute(statement)
        user_id = conn.execute(
            "INSERT INTO users (username, full_name, password_hash) VALUES (?, ?, ?)",
            (username, "Alex Morgan", hash_password(password)),
        ).lastrowid
        conn.executemany(
            "INSERT INTO expenses "
            "(user_id, date, merchant, category, description, amount_cents, payment_method) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            [(user_id, *row) for row in generate_expenses(today or date.today())],
        )
    return True


def get_user(path: Path, username: str) -> sqlite3.Row | None:
    with connect(path) as conn:
        return conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()


def _where(
    user_id: int,
    *,
    category: str | None = None,
    search: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    min_amount: float | None = None,
    max_amount: float | None = None,
) -> tuple[str, list]:
    clauses, params = ["user_id = ?"], [user_id]
    if category:
        clauses.append("category = ? COLLATE NOCASE")
        params.append(category)
    if search:
        # instr, not LIKE, so % and _ in the search text are literal
        clauses.append("instr(lower(merchant || ' ' || description), lower(?)) > 0")
        params.append(search)
    if start_date:
        clauses.append("date >= ?")
        params.append(start_date.isoformat())
    if end_date:
        clauses.append("date <= ?")
        params.append(end_date.isoformat())
    if min_amount is not None:
        clauses.append("amount_cents >= ?")
        params.append(round(min_amount * 100))
    if max_amount is not None:
        clauses.append("amount_cents <= ?")
        params.append(round(max_amount * 100))
    return " AND ".join(clauses), params


def find_expenses(
    path: Path, user_id: int, *, sort_by: SortBy = "date_desc", limit: int = 50, **filters
) -> dict:
    """Matching rows, plus the count and total over all matches (not only the returned page)."""
    where, params = _where(user_id, **filters)
    with connect(path) as conn:
        count, cents = conn.execute(
            f"SELECT COUNT(*), COALESCE(SUM(amount_cents), 0) FROM expenses WHERE {where}", params
        ).fetchone()
        rows = conn.execute(
            "SELECT id, date, merchant, category, description, amount_cents / 100.0 AS amount, "
            f"currency, payment_method FROM expenses WHERE {where} "
            f"ORDER BY {_SORT_SQL[sort_by]} LIMIT ?",
            [*params, limit],
        ).fetchall()
    return {
        "matching_count": count,
        "matching_total": cents / 100,
        "returned_count": len(rows),
        "expenses": [dict(r) for r in rows],
    }


def summarize(path: Path, user_id: int, group_by: GroupBy, **filters) -> dict:
    where, params = _where(user_id, **filters)
    order = "grp ASC" if group_by == "month" else "cents DESC"
    with connect(path) as conn:
        rows = conn.execute(
            f"SELECT {_GROUP_SQL[group_by]} AS grp, COUNT(*) AS n, SUM(amount_cents) AS cents, "
            "MIN(amount_cents) AS low, MAX(amount_cents) AS high "
            f"FROM expenses WHERE {where} GROUP BY grp ORDER BY {order}",
            params,
        ).fetchall()
    return {
        "group_by": group_by,
        "currency": "EUR",
        "total": sum(r["cents"] for r in rows) / 100,
        "count": sum(r["n"] for r in rows),
        "groups": [
            {
                "group": r["grp"],
                "count": r["n"],
                "total": r["cents"] / 100,
                "average": round(r["cents"] / r["n"] / 100, 2),
                "smallest": r["low"] / 100,
                "largest": r["high"] / 100,
            }
            for r in rows
        ],
    }


def describe(path: Path, user_id: int) -> dict:
    with connect(path) as conn:
        first, last, count = conn.execute(
            "SELECT MIN(date), MAX(date), COUNT(*) FROM expenses WHERE user_id = ?", (user_id,)
        ).fetchone()
        categories = conn.execute(
            "SELECT DISTINCT category FROM expenses WHERE user_id = ? ORDER BY category", (user_id,)
        ).fetchall()
    return {
        "first_date": first,
        "last_date": last,
        "expense_count": count,
        "currency": "EUR",
        "categories": [r["category"] for r in categories],
    }
