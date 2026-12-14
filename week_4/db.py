"""SQLite layer: connection, schema and every SQL statement.

All values go in as ? parameters. SQL text is never built with f-strings.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Dict, Final, List, NamedTuple, Optional

import storage
from models import BudgetLine, Expense, ExpenseKey, PathLike, Totals

BASE_DIR: Final[Path] = Path(__file__).resolve().parent
DB_PATH: Final[Path] = BASE_DIR / "expenses.db"

SCHEMA: Final[str] = """
CREATE TABLE IF NOT EXISTS expenses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    date        TEXT NOT NULL CHECK (date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    category    TEXT NOT NULL CHECK (length(category) > 0),
    description TEXT NOT NULL CHECK (length(description) > 0),
    amount      REAL NOT NULL CHECK (amount > 0)
);
CREATE INDEX IF NOT EXISTS idx_expenses_date ON expenses (date);
CREATE TABLE IF NOT EXISTS budgets (
    category TEXT PRIMARY KEY,
    amount   REAL NOT NULL CHECK (amount > 0)
);
"""


class ImportResult(NamedTuple):
    inserted: int
    duplicates: int
    skipped: List[str]  # rows rejected by validation


# ---------- connection ----------


def connect(path: PathLike = DB_PATH) -> sqlite3.Connection:
    """Open the database (creating the file and tables if needed)."""
    conn = sqlite3.connect(str(path))
    try:
        conn.row_factory = sqlite3.Row
        # SQLite's own lower() only handles ASCII, so register a Unicode-aware one
        conn.create_function("casefold", 1, lambda s: s.casefold() if s is not None else None)
        conn.executescript(SCHEMA)
    except sqlite3.Error:
        conn.close()
        raise
    return conn


def _to_expense(row: sqlite3.Row) -> Expense:
    return Expense(row["date"], row["category"], row["description"], row["amount"], row["id"])


def _month_pattern(month: Optional[str]) -> str:
    """LIKE pattern for a YYYY-MM month, or '%' for everything."""
    return month + "-%" if month else "%"


# ---------- expenses ----------


def add_expense(conn: sqlite3.Connection, expense: Expense) -> int:
    """Insert one expense and return its new id."""
    with conn:  # commits on success, rolls back on error
        cursor = conn.execute(
            "INSERT INTO expenses (date, category, description, amount) VALUES (?, ?, ?, ?)",
            (expense.date, expense.category, expense.description, expense.amount),
        )
    return int(cursor.lastrowid)


LIST_OLDEST_FIRST: Final[str] = (
    "SELECT id, date, category, description, amount FROM expenses "
    "WHERE date LIKE ? ORDER BY date, id"
)
LIST_NEWEST_FIRST: Final[str] = (
    "SELECT id, date, category, description, amount FROM expenses "
    "WHERE date LIKE ? ORDER BY date DESC, id DESC"
)


def get_all(
    conn: sqlite3.Connection, month: Optional[str] = None, newest_first: bool = False
) -> List[Expense]:
    query = LIST_NEWEST_FIRST if newest_first else LIST_OLDEST_FIRST
    rows = conn.execute(query, (_month_pattern(month),)).fetchall()
    return [_to_expense(row) for row in rows]


def get_expense(conn: sqlite3.Connection, expense_id: int) -> Optional[Expense]:
    row = conn.execute(
        "SELECT id, date, category, description, amount FROM expenses WHERE id = ?",
        (expense_id,),
    ).fetchone()
    return _to_expense(row) if row else None


def delete_expense(conn: sqlite3.Connection, expense_id: int) -> bool:
    with conn:
        cursor = conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    return cursor.rowcount > 0


def search_descriptions(conn: sqlite3.Connection, keyword: str) -> List[Expense]:
    """Expenses whose description contains keyword, ignoring case."""
    rows = conn.execute(
        "SELECT id, date, category, description, amount FROM expenses "
        "WHERE instr(casefold(description), ?) > 0 ORDER BY date, id",
        (keyword.casefold(),),
    ).fetchall()
    return [_to_expense(row) for row in rows]


def count_expenses(conn: sqlite3.Connection, month: Optional[str] = None) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM expenses WHERE date LIKE ?", (_month_pattern(month),)
    ).fetchone()
    return int(row[0])


# ---------- totals ----------


def total_spent(conn: sqlite3.Connection, month: Optional[str] = None) -> float:
    row = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE date LIKE ?",
        (_month_pattern(month),),
    ).fetchone()
    return float(row[0])


def totals_by_category(conn: sqlite3.Connection, month: Optional[str] = None) -> Totals:
    rows = conn.execute(
        "SELECT category, SUM(amount) AS total FROM expenses "
        "WHERE date LIKE ? GROUP BY category ORDER BY category",
        (_month_pattern(month),),
    ).fetchall()
    return {row["category"]: row["total"] for row in rows}


def totals_by_month(conn: sqlite3.Connection, month: Optional[str] = None) -> Totals:
    rows = conn.execute(
        "SELECT substr(date, 1, 7) AS month, SUM(amount) AS total FROM expenses "
        "WHERE date LIKE ? GROUP BY month ORDER BY month",
        (_month_pattern(month),),
    ).fetchall()
    return {row["month"]: row["total"] for row in rows}


def biggest_expense(conn: sqlite3.Connection, month: Optional[str] = None) -> Optional[Expense]:
    row = conn.execute(
        "SELECT id, date, category, description, amount FROM expenses "
        "WHERE date LIKE ? ORDER BY amount DESC, id LIMIT 1",
        (_month_pattern(month),),
    ).fetchone()
    return _to_expense(row) if row else None


def category_month_spend(conn: sqlite3.Connection, category: str, month: str) -> float:
    row = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE category = ? AND date LIKE ?",
        (category, _month_pattern(month)),
    ).fetchone()
    return float(row[0])


# ---------- budgets ----------


def set_budget(conn: sqlite3.Connection, category: str, amount: float) -> None:
    with conn:
        conn.execute(
            "INSERT OR REPLACE INTO budgets (category, amount) VALUES (?, ?)",
            (category, amount),
        )


def get_budgets(conn: sqlite3.Connection) -> Totals:
    rows = conn.execute("SELECT category, amount FROM budgets ORDER BY category").fetchall()
    return {row["category"]: row["amount"] for row in rows}


def budget_lines(conn: sqlite3.Connection) -> List[BudgetLine]:
    """Spending per month for every category that has a budget."""
    rows = conn.execute(
        "SELECT substr(e.date, 1, 7) AS month, e.category AS category, "
        "SUM(e.amount) AS spent, b.amount AS budget "
        "FROM expenses e JOIN budgets b ON b.category = e.category "
        "GROUP BY month, e.category ORDER BY month, e.category"
    ).fetchall()
    return [BudgetLine(r["month"], r["category"], r["spent"], r["budget"]) for r in rows]


# ---------- CSV import ----------


def _count_matching(conn: sqlite3.Connection, key: ExpenseKey) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM expenses "
        "WHERE date = ? AND category = ? AND description = ? AND amount = ?",
        key,
    ).fetchone()
    return int(row[0])


def import_csv(conn: sqlite3.Connection, path: PathLike) -> ImportResult:
    """Load a CSV into the database, cleaning rows with the same rules as before.

    Importing the same file twice adds nothing the second time. Duplicates are counted
    rather than blocked outright: if a file has the same expense twice (two identical
    coffees on one day) and the database already holds one, only the second is added.
    """
    loaded = storage.read_csv(path)

    already_in_db: Dict[ExpenseKey, int] = {}
    inserted = duplicates = 0

    with conn:  # one transaction: either the whole import lands or none of it
        for expense in loaded.expenses:
            key = expense.key
            if key not in already_in_db:
                already_in_db[key] = _count_matching(conn, key)

            if already_in_db[key] > 0:
                already_in_db[key] -= 1
                duplicates += 1
                continue

            conn.execute(
                "INSERT INTO expenses (date, category, description, amount) VALUES (?, ?, ?, ?)",
                key,
            )
            inserted += 1

    return ImportResult(inserted, duplicates, loaded.skipped)
