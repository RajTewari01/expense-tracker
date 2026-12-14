"""Plain-text formatting for the terminal. Every function returns a string; nothing here prints."""
from __future__ import annotations

from typing import Final, List, Optional

from db import ImportResult
from models import BudgetLine, Expense, Totals, clip

ID_WIDTH: Final[int] = 4
ROW_WIDTH: Final[int] = 57  # date 12 + category 14 + description 20 + amount 8 + 3 spaces
TABLE_WIDTH: Final[int] = ID_WIDTH + 2 + ROW_WIDTH
TOTALS_WIDTH: Final[int] = 23  # name 14 + amount 8 + 1 space


def format_expenses(expenses: List[Expense], total: float, title: str = "") -> str:
    if not expenses:
        return "\nNo expenses to show."
    lines = [""]
    if title:
        lines.append(title)
    lines += [
        f"{'ID':>{ID_WIDTH}}  {'Date':<12} {'Category':<14} {'Description':<20} {'Amount':>8}",
        "-" * TABLE_WIDTH,
        *(f"{'' if e.id is None else e.id:>{ID_WIDTH}}  {e}" for e in expenses),
        "-" * TABLE_WIDTH,
        f"{'TOTAL':<{TABLE_WIDTH - 9}} {total:>8.2f}",
    ]
    return "\n".join(lines)


def format_totals(heading: str, totals: Totals, total: float) -> str:
    if not totals:
        return f"\n{heading}: no expenses to show."
    lines = ["", heading, "-" * TOTALS_WIDTH]
    lines += [f"{clip(name, 14):<14} {amount:>8.2f}" for name, amount in totals.items()]
    lines += ["-" * TOTALS_WIDTH, f"{'TOTAL':<14} {total:>8.2f}"]
    return "\n".join(lines)


def format_biggest(expense: Optional[Expense]) -> str:
    if expense is None:
        return "\nNo expenses to show."
    return (
        f"\nBiggest expense: {expense.description} ({expense.category}) "
        f"on {expense.date} - {expense.amount:.2f}"
    )


def format_search(keyword: str, matches: List[Expense], total: float) -> str:
    if not matches:
        return f"\nNo expenses match {keyword!r}."
    return format_expenses(matches, total, title=f"{len(matches)} match(es) for {keyword!r}")


def format_budget_report(lines: List[BudgetLine], budgets: Totals) -> str:
    if not budgets:
        return "\nNo budgets set. Add one with: python main.py budget set CATEGORY AMOUNT"
    if not lines:
        return "\nNo spending in budgeted categories yet."
    out = [
        "",
        "Budget check (per month)",
        f"{'Month':<8} {'Category':<14} {'Spent':>8} {'Budget':>8}  Status",
        "-" * 52,
    ]
    for line in lines:
        status = f"!! OVER by {line.over:.2f}" if line.over else "ok"
        out.append(
            f"{line.month:<8} {clip(line.category, 14):<14} "
            f"{line.spent:>8.2f} {line.budget:>8.2f}  {status}"
        )
    return "\n".join(out)


def format_import(filename: str, result: ImportResult) -> str:
    text = f"Imported {result.inserted} new expense(s) from {filename}."
    text += f" Skipped {result.duplicates} duplicate(s) and {len(result.skipped)} invalid row(s)."
    if result.inserted == 0 and result.duplicates > 0:
        text += "\nNothing new to import: this data is already in the database."
    return text
