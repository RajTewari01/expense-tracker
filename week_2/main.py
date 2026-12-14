"""Menu only. The logic lives in tracker.py, storage.py and display.py."""
from __future__ import annotations

import sys
from datetime import date
from typing import Callable, Dict, Final, TypeVar

import display
import storage
from tracker import (
    Expense,
    ExpenseTracker,
    parse_amount,
    parse_category,
    parse_date,
    parse_description,
)

MENU: Final[str] = (
    "\n1) Show all"
    "\n2) Totals by category"
    "\n3) Biggest expense"
    "\n4) Totals by month"
    "\n5) Add expense"
    "\n6) Search"
    "\n7) Export report"
    "\n8) Set budget"
    "\n9) Budget check"
    "\n0) Quit"
)

T = TypeVar("T")
Action = Callable[[ExpenseTracker], None]


def ask(label: str, parser: Callable[[str], T], default: str = "") -> T:
    """Prompt until the parser accepts the input."""
    hint = f" [{default}]" if default else ""
    while True:
        raw = input(f"{label}{hint}: ").strip() or default
        try:
            return parser(raw)
        except ValueError as e:
            print(f"  {e}, try again.")


def show_all(tracker: ExpenseTracker) -> None:
    print(display.format_expenses(tracker.expenses, tracker.total_spent()))


def category_totals(tracker: ExpenseTracker) -> None:
    print(display.format_totals(
        "Totals by category", tracker.totals_by_category(), tracker.total_spent()
    ))


def biggest(tracker: ExpenseTracker) -> None:
    print(display.format_biggest(tracker.biggest_expense()))


def month_totals(tracker: ExpenseTracker) -> None:
    print(display.format_totals(
        "Totals by month", tracker.totals_by_month(), tracker.total_spent()
    ))


def add_expense(tracker: ExpenseTracker) -> None:
    expense = Expense(
        ask("Date (YYYY-MM-DD)", parse_date, default=date.today().isoformat()),
        ask("Category", parse_category),
        ask("Description", parse_description),
        ask("Amount", parse_amount),
    )

    try:
        storage.append_expense(expense)
    except OSError as e:
        print(f"Could not save the expense: {e}", file=sys.stderr)
        return

    tracker.add(expense)
    print(f"Added: {expense}")

    over = tracker.budget_overrun(expense.category, expense.month)
    if over:
        print(
            f"Warning: {expense.category} is over its "
            f"{tracker.budgets[expense.category]:.2f} budget for {expense.month} by {over:.2f}"
        )


def search(tracker: ExpenseTracker) -> None:
    keyword = input("Keyword: ").strip()
    if not keyword:
        print("Enter a keyword.")
        return
    matches = tracker.search(keyword)
    print(display.format_search(keyword, matches, tracker.total_of(matches)))


def export_report(tracker: ExpenseTracker) -> None:
    try:
        path = storage.write_report(tracker.category_report())
    except OSError as e:
        print(f"Could not write the report: {e}", file=sys.stderr)
        return
    print(f"Report written to {path}")


def set_budget(tracker: ExpenseTracker) -> None:
    category = ask("Category", parse_category)
    amount = ask("Monthly budget", parse_amount)

    tracker.set_budget(category, amount)
    try:
        storage.save_budgets(tracker.budgets)
    except OSError as e:
        print(f"Could not save the budget: {e}", file=sys.stderr)
        return
    print(f"Budget for {category}: {amount:.2f} per month")


def budget_check(tracker: ExpenseTracker) -> None:
    print(display.format_budget_report(tracker.budget_report(), tracker.budgets))


ACTIONS: Final[Dict[str, Action]] = {
    "1": show_all,
    "2": category_totals,
    "3": biggest,
    "4": month_totals,
    "5": add_expense,
    "6": search,
    "7": export_report,
    "8": set_budget,
    "9": budget_check,
}


def main() -> None:
    try:
        expenses, skipped = storage.load_expenses()
    except (ValueError, OSError) as e:
        print(f"Could not load expenses: {e}", file=sys.stderr)
        return

    tracker = ExpenseTracker(expenses, storage.load_budgets())
    print(f"Loaded {len(tracker)} expenses, skipped {skipped} invalid row(s).")

    while True:
        print(MENU)
        try:
            choice = input("Choose: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break

        if choice == "0":
            print("Bye!")
            break

        action = ACTIONS.get(choice)
        if action is None:
            print("Invalid choice, enter 0-9.")
            continue

        try:
            action(tracker)
        except (EOFError, KeyboardInterrupt):
            print("\nCancelled.")


if __name__ == "__main__":
    main()
