"""Plain-text formatting for the terminal. Every function returns a string; nothing here prints."""
from __future__ import annotations

from typing import Dict, Final, List, Optional

from tracker import BudgetLine, Expense, clip

TABLE_WIDTH: Final[int] = 57
TOTALS_WIDTH: Final[int] = 24


def format_expenses(expenses: List[Expense], total: float, title: str = "") -> str:
    if not expenses:
        return "\nNo expenses to show."
    lines = [""]
    if title:
        lines.append(title)
    lines += [
        f"{'Date':<12} {'Category':<14} {'Description':<20} {'Amount':>8}",
        "-" * TABLE_WIDTH,
        *(str(e) for e in expenses),
        "-" * TABLE_WIDTH,
        f"{'TOTAL':<47} {total:>8.2f}",
    ]
    return "\n".join(lines)


def format_totals(heading: str, totals: Dict[str, float], total: float) -> str:
    lines = ["", heading, "-" * TOTALS_WIDTH]
    lines += [f"{clip(name, 14):<14} {amount:>8.2f}" for name, amount in sorted(totals.items())]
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


def format_budget_report(lines: List[BudgetLine], budgets: Dict[str, float]) -> str:
    if not budgets:
        return "\nNo budgets set. Use option 8 to add one."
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
