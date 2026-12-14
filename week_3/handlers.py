"""One handler per CLI command. Each takes the tracker and the parsed arguments."""
from __future__ import annotations

import argparse
import sqlite3
import sys
from datetime import date
from pathlib import Path
from typing import Any, Callable, Dict, List, NamedTuple, TypeAlias, TypeVar

import display
import storage
from models import Expense, parse_amount, parse_category, parse_date, parse_description
from tracker import ExpenseTracker

T = TypeVar("T")
Args: TypeAlias = argparse.Namespace
Parser: TypeAlias = Callable[[str], Any]


class UserError(Exception):
    """A problem the user can fix. Shown as a one-line message, never a traceback."""


def describe_error(error: Exception, db_path: object = "the database") -> str:
    """Turn an exception into one readable line."""
    if isinstance(error, sqlite3.Error):
        text = str(error)
        if "not a database" in text:
            return f"{db_path} is not a SQLite database"
        if "unable to open" in text:
            return f"cannot open database {db_path} (does the folder exist?)"
        if "locked" in text:
            return "database is locked, close other programs using it and try again"
        return f"database error: {text}"
    if isinstance(error, OSError) and error.strerror:
        return f"{error.strerror}: {error.filename}" if error.filename else error.strerror
    return str(error)


# ---------- prompting ----------


def ask(label: str, parser: Callable[[str], T], default: str = "") -> T:
    """Prompt until the parser accepts the input."""
    hint = f" [{default}]" if default else ""
    while True:
        raw = input(f"{label}{hint}: ").strip() or default
        try:
            return parser(raw)
        except ValueError as e:
            print(f"  {e}, try again.")


class Field(NamedTuple):
    name: str  # attribute on args, e.g. "amount"
    label: str  # prompt text
    parser: Parser
    default: str = ""


def collect(args: Args, fields: List[Field]) -> Dict[str, Any]:
    """Get a clean value for every field.

    Values given on the command line are validated first, so a typo in a flag is
    reported straight away. Anything left out is then prompted for.
    """
    values = {
        f.name: f.parser(getattr(args, f.name))
        for f in fields
        if getattr(args, f.name) is not None
    }
    for f in fields:
        if f.name not in values:
            values[f.name] = ask(f.label, f.parser, f.default)
    return values


# ---------- handlers ----------


def handle_import(tracker: ExpenseTracker, args: Args) -> None:
    result = tracker.import_csv(args.path)
    for message in result.skipped:
        print(f"Skipped {message}", file=sys.stderr)
    print(display.format_import(Path(args.path).name, result))


def handle_add(tracker: ExpenseTracker, args: Args) -> None:
    values = collect(args, [
        Field("date", "Date (YYYY-MM-DD)", parse_date, date.today().isoformat()),
        Field("category", "Category", parse_category),
        Field("description", "Description", parse_description),
        Field("amount", "Amount", parse_amount),
    ])
    expense = tracker.add(Expense(**values))
    print(f"Added #{expense.id}: {expense}")

    over = tracker.budget_overrun(expense.category, expense.month)
    if over:
        budget = tracker.get_budgets()[expense.category]
        print(
            f"Warning: {expense.category} is over its {budget:.2f} budget "
            f"for {expense.month} by {over:.2f}"
        )


def handle_list(tracker: ExpenseTracker, args: Args) -> None:
    title = f"Expenses for {args.month}" if args.month else ""
    print(display.format_expenses(
        tracker.expenses(args.month), tracker.total_spent(args.month), title
    ))


def handle_summary(tracker: ExpenseTracker, args: Args) -> None:
    if args.by == "month":
        heading, totals = "Totals by month", tracker.totals_by_month(args.month)
    else:
        heading, totals = "Totals by category", tracker.totals_by_category(args.month)
    if args.month:
        heading += f" ({args.month})"
    print(display.format_totals(heading, totals, tracker.total_spent(args.month)))


def handle_biggest(tracker: ExpenseTracker, args: Args) -> None:
    print(display.format_biggest(tracker.biggest_expense(args.month)))


def handle_search(tracker: ExpenseTracker, args: Args) -> None:
    keyword = " ".join(args.keyword).strip()
    if not keyword:
        raise UserError("enter a keyword to search for")
    matches = tracker.search(keyword)
    print(display.format_search(keyword, matches, tracker.total_of(matches)))


def handle_report(tracker: ExpenseTracker, args: Args) -> None:
    path = storage.write_report(tracker.category_report(args.month), args.output)
    print(f"Report written to {path}")


def handle_budget_set(tracker: ExpenseTracker, args: Args) -> None:
    values = collect(args, [
        Field("category", "Category", parse_category),
        Field("amount", "Monthly budget", parse_amount),
    ])
    tracker.set_budget(values["category"], values["amount"])
    print(f"Budget for {values['category']}: {values['amount']:.2f} per month")


def handle_budget_check(tracker: ExpenseTracker, args: Args) -> None:
    print(display.format_budget_report(tracker.budget_report(), tracker.get_budgets()))


def handle_delete(tracker: ExpenseTracker, args: Args) -> None:
    expense = tracker.get(args.id)
    if expense is None:
        raise UserError(f"no expense with id {args.id}")

    if not args.yes:
        reply = input(f"Delete this expense?\n  {expense}\n[y/N]: ").strip().lower()
        if reply not in ("y", "yes"):
            print("Cancelled.")
            return

    tracker.delete(args.id)
    print(f"Deleted #{args.id}.")


def handle_export(tracker: ExpenseTracker, args: Args) -> None:
    expenses = tracker.expenses()
    path = storage.write_csv(expenses, args.output, overwrite=args.force)
    print(f"Exported {len(expenses)} expense(s) to {path}")
